#!/usr/bin/env python3
"""Partie 5 — pipeline de production Spark–Kafka.

    Kafka --> qualification --+--> Silver Parquet --+--> Gold tumbling (Delta)
                              |                     +--> Gold sliding  (Delta)
                              |                     +--> Gold sessions (Delta)
                              +--> quarantaine JSON

Le dédoublonnage n'est fait qu'une fois, à l'entrée de Silver. Les agrégats Gold
lisent Silver en streaming : ils partagent les mêmes trajets, et Kafka n'est pas
relu par chaque fenêtre.
"""

from __future__ import annotations

import argparse
import signal
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from pyspark.sql import functions as F
from pyspark.sql.types import (
    DateType, DoubleType, IntegerType, LongType, StringType, StructField, StructType, TimestampType,
)

from common.config import (
    CHECKPOINTS, GOLD_KPI, GOLD_RATES, GOLD_SESSIONS, KAFKA_BOOTSTRAP, KAFKA_TOPIC, QUARANTINE,
    QUARANTINE_CHECKPOINT,
    SESSION_GAP_MIN, SILVER_CHECKPOINT, SILVER_CLEAN, WATERMARK,
)
from common.schemas import STATION_SCHEMA
from common.session import build_spark
from common.streaming import ProgressRecorder, raise_on_failure, stop_gracefully
from common.transforms import SILVER_COLUMNS, enrich_and_qualify, parse_kafka, read_stations, trip_band

_TYPES = {
    "duration_s": IntegerType(), "distance_km": DoubleType(), "battery_pct": IntegerType(),
    "price_mad": DoubleType(), "event_ts": TimestampType(), "start_capacity": IntegerType(),
    "kafka_partition": IntegerType(), "kafka_offset": LongType(), "kafka_ts": TimestampType(),
    "processed_ts": TimestampType(), "event_date": DateType(),
}
SILVER_SCHEMA = StructType([StructField(c, _TYPES.get(c, StringType())) for c in SILVER_COLUMNS])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", type=int, default=0, help="0 = jusqu'à SIGTERM")
    parser.add_argument("--trigger", default="10 seconds")
    parser.add_argument("--max-offsets", type=int, default=20000, help="messages Kafka par micro-batch")
    parser.add_argument("--drain", action="store_true", help="traite tout le retard disponible puis s'arrête")
    args = parser.parse_args()

    spark = build_spark("pedali-partie5-pipeline", streaming=True)
    spark.streams.addListener(ProgressRecorder(spark, "partie5_progress.jsonl", offsets_query="p5_silver"))
    # Référentiel chargé une fois : 400 lignes locales, sans relecture S3 à chaque micro-batch.
    stations = spark.createDataFrame(read_stations(spark).collect(), STATION_SCHEMA)

    def start(df, name: str, checkpoint: str, fmt: str, path: str, partitions: tuple = ()):
        writer = (
            df.writeStream.format(fmt).option("path", path).option("checkpointLocation", checkpoint)
            .outputMode("append").queryName(name)
        )
        if partitions:
            writer = writer.partitionBy(*partitions)
        trigger = {"availableNow": True} if args.drain else {"processingTime": args.trigger}
        return writer.trigger(**trigger).start()

    source = (
        spark.readStream.format("kafka")
        .option("kafka.bootstrap.servers", KAFKA_BOOTSTRAP)
        .option("subscribe", KAFKA_TOPIC)
        .option("startingOffsets", "earliest")
        # Des offsets disparus de Kafka sont une perte : la requête doit échouer, pas l'ignorer.
        .option("failOnDataLoss", "true")
        .option("maxOffsetsPerTrigger", args.max_offsets)
        .load()
    )
    qualified = enrich_and_qualify(parse_kafka(source), stations)

    silver = (
        qualified.filter(F.col("reject_reason").isNull())
        .withWatermark("event_ts", WATERMARK)
        .dropDuplicates(["trip_id", "status"])
        .withColumn("trip_band", trip_band(F.col("duration_s")))
        .withColumn("event_date", F.to_date("event_ts"))
        .withColumn("processed_ts", F.current_timestamp())
        .select(*SILVER_COLUMNS)
        .coalesce(1)  # un fichier par ville et par date à chaque micro-batch
    )
    rejected = qualified.filter(F.col("reject_reason").isNotNull()).select(
        "raw_json", "reject_reason", "kafka_partition", "kafka_offset", "kafka_ts"
    )
    ingestion = [
        start(silver, "p5_silver", SILVER_CHECKPOINT, "parquet", SILVER_CLEAN, ("city", "event_date")),
        start(rejected.coalesce(1), "p5_quarantine", QUARANTINE_CHECKPOINT, "json", QUARANTINE),
    ]

    stopping = False

    def request_stop(*_) -> None:
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGTERM, request_stop)

    # Gold lit le journal de fichiers de Silver : il faut un premier commit.
    if args.drain:
        for query in ingestion:
            query.awaitTermination()
    else:
        while ingestion[0].lastProgress is None and not stopping:
            raise_on_failure(ingestion)
            time.sleep(1)

    events = spark.readStream.schema(SILVER_SCHEMA).parquet(SILVER_CLEAN).withWatermark("event_ts", WATERMARK)

    def rate(status: str):
        return F.round(F.avg((F.col("status") == status).cast("int")), 4)

    bounds = [F.col("window.start").alias("window_start"), F.col("window.end").alias("window_end"), "city"]
    tumbling = (
        events.filter("status = 'ENDED'")
        .groupBy(F.window("event_ts", "10 minutes"), "city")
        .agg(
            F.count("*").alias("trips_ended"),
            F.round(F.sum("price_mad"), 2).alias("revenue_mad"),
            F.round(F.avg("duration_s"), 1).alias("avg_duration_s"),
        )
        .select(*bounds, "trips_ended", "revenue_mad", "avg_duration_s")
    )
    sliding = (
        events.groupBy(F.window("event_ts", "10 minutes", "5 minutes"), "city")
        .agg(
            F.count("*").alias("events"),
            rate("FAULT_REPORTED").alias("fault_rate"),
            rate("CANCELLED").alias("cancel_rate"),
        )
        .select(*bounds, "events", "fault_rate", "cancel_rate")
    )
    # session_window ajoute l'inactivité à la fin de session : on la retire de la durée.
    session_s = F.col("w.end").cast("long") - F.col("w.start").cast("long") - SESSION_GAP_MIN * 60
    sessions = (
        events.groupBy(F.session_window("event_ts", f"{SESSION_GAP_MIN} minutes").alias("w"), "user_id")
        .agg(F.size(F.collect_set("trip_id")).alias("trips"), F.count("*").alias("events"))
        .select(
            "user_id", F.col("w.start").alias("session_start"), session_s.alias("duration_s"), "trips", "events"
        )
    )
    gold = [
        start(tumbling.coalesce(1), "p5_gold_tumbling", f"{CHECKPOINTS}/p5_gold_kpi", "delta", GOLD_KPI),
        start(sliding.coalesce(1), "p5_gold_sliding", f"{CHECKPOINTS}/p5_gold_rates", "delta", GOLD_RATES),
        start(sessions.coalesce(1), "p5_gold_sessions", f"{CHECKPOINTS}/p5_gold_sessions", "delta", GOLD_SESSIONS),
    ]
    print("pipeline démarré : silver, quarantaine, gold tumbling / sliding / session", flush=True)

    if args.drain:
        for query in gold:
            query.awaitTermination()
    else:
        deadline = time.monotonic() + args.seconds if args.seconds else float("inf")
        while time.monotonic() < deadline and not stopping:
            raise_on_failure(ingestion + gold)
            time.sleep(1)
        stop_gracefully(ingestion + gold)
    raise_on_failure(ingestion + gold)
    print("pipeline arrêté proprement", flush=True)
    spark.stop()


if __name__ == "__main__":
    main()
