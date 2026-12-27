"""Règles métier partagées par le batch, le streaming et l'audit.

Une règle n'est écrite qu'une fois : l'audit de complétude classe les messages
avec exactement le même code que le pipeline.
"""

from __future__ import annotations

from pyspark.sql import Column, DataFrame, SparkSession
from pyspark.sql import functions as F

from common.config import BRONZE_STATIONS, MAX_CLOCK_SKEW
from common.schemas import STATION_SCHEMA, TRIP_SCHEMA

STATUSES = ["RESERVED", "UNLOCKED", "ENDED", "CANCELLED", "FAULT_REPORTED"]
VEHICLE_TYPES = ["BIKE", "EBIKE", "SCOOTER"]


def trip_band(col: Column) -> Column:
    """court < 10 min, moyen de 10 à 30 min, long > 30 min."""
    return F.when(col < 600, "court").when(col <= 1800, "moyen").when(col > 1800, "long")


def period(ts: Column) -> Column:
    hour = F.hour(ts)
    return (
        F.when((hour >= 6) & (hour < 10), "matin").when((hour >= 17) & (hour < 21), "soir").otherwise("journee")
    )


def read_stations(spark: SparkSession) -> DataFrame:
    return spark.read.schema(STATION_SCHEMA).option("multiLine", True).json(BRONZE_STATIONS)


def start_station_dim(stations: DataFrame) -> DataFrame:
    """Dimension « station de départ » jointe aux trajets."""
    return stations.select(
        F.col("station_id").alias("start_station"),
        F.col("name").alias("start_name"),
        F.col("quartier").alias("start_quartier"),
        F.col("zone_type").alias("start_zone"),
        F.col("capacity").alias("start_capacity"),
    )


def parse_kafka(raw: DataFrame) -> DataFrame:
    """Colonne value de Kafka -> colonnes typées, avec la traçabilité du message."""
    return (
        raw.select(
            F.col("value").cast("string").alias("raw_json"),
            F.col("partition").alias("kafka_partition"),
            F.col("offset").alias("kafka_offset"),
            F.col("timestamp").alias("kafka_ts"),
        )
        .withColumn("e", F.from_json("raw_json", TRIP_SCHEMA))
        .select("raw_json", "kafka_partition", "kafka_offset", "kafka_ts", "e.*")
        .withColumn("event_ts", F.to_timestamp("event_time"))
    )


def enrich_and_qualify(parsed: DataFrame, stations: DataFrame) -> DataFrame:
    """Jointure stream-static puis motif de rejet ; reject_reason est null si l'événement est valide.

    Un event_time dans le futur est rejeté avant le watermark : une seule borne
    mal réglée suffirait sinon à faire écarter tous les événements suivants.
    """
    measures = [F.col(c).isNotNull() for c in ("end_station", "duration_s", "distance_km", "price_mad")]
    complete = measures[0] & measures[1] & measures[2] & measures[3]
    reason = (
        F.when(F.col("trip_id").isNull(), "json_invalide")
        .when(F.col("event_ts").isNull(), "horodatage_invalide")
        .when(F.col("event_ts") > F.col("kafka_ts") + F.expr(f"INTERVAL {MAX_CLOCK_SKEW}"), "horodatage_futur")
        .when(~F.coalesce(F.col("status").isin(STATUSES), F.lit(False)), "statut_inconnu")
        .when(~F.coalesce(F.col("vehicle_type").isin(VEHICLE_TYPES), F.lit(False)), "vehicule_inconnu")
        .when(F.col("start_zone").isNull(), "station_inconnue")
        .when((F.col("status") == "ENDED") & ~complete, "mesures_manquantes")
    )
    return parsed.join(F.broadcast(start_station_dim(stations)), "start_station", "left").withColumn(
        "reject_reason", reason
    )


SILVER_COLUMNS = [
    "trip_id", "user_id", "vehicle_id", "vehicle_type", "start_station", "end_station", "status",
    "duration_s", "distance_km", "battery_pct", "price_mad", "event_ts",
    "start_name", "start_quartier", "start_zone", "start_capacity", "trip_band",
    "kafka_partition", "kafka_offset", "kafka_ts", "processed_ts", "city", "event_date",
]
