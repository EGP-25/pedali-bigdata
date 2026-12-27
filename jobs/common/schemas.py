"""Schémas explicites — aucune inférence."""

from pyspark.sql.types import (
    DoubleType,
    IntegerType,
    StringType,
    StructField,
    StructType,
)

TRIP_SCHEMA = StructType(
    [
        StructField("trip_id", StringType(), False),
        StructField("user_id", StringType(), True),
        StructField("vehicle_id", StringType(), True),
        StructField("vehicle_type", StringType(), True),
        StructField("start_station", StringType(), True),
        StructField("end_station", StringType(), True),
        StructField("city", StringType(), True),
        StructField("status", StringType(), True),
        StructField("duration_s", IntegerType(), True),
        StructField("distance_km", DoubleType(), True),
        StructField("battery_pct", IntegerType(), True),
        StructField("price_mad", DoubleType(), True),
        StructField("event_time", StringType(), True),
    ]
)

STATION_SCHEMA = StructType(
    [
        StructField("station_id", StringType(), False),
        StructField("name", StringType(), True),
        StructField("city", StringType(), True),
        StructField("quartier", StringType(), True),
        StructField("zone_type", StringType(), True),
        StructField("capacity", IntegerType(), True),
        StructField("lat", DoubleType(), True),
        StructField("lon", DoubleType(), True),
    ]
)
