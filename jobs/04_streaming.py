#!/usr/bin/env python3
"""Partie 4 — Structured Streaming depuis Kafka.

Cinq requêtes en parallèle :
  - p4_console_raw     flux brut en console (append)
  - p4_bronze          flux brut JSON dans la couche Bronze, checkpoint dédié
  - p4_counts_complete trajets par ville et statut (complete)
  - p4_watermark       fenêtres de 10 min avec watermark de 10 min (update)
  - p4_late_events     événements arrivés avec plus de 10 min de retard (append)
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from pyspark.sql import functions as F

from common.config import BRONZE_RAW, CHECKPOINTS, KAFKA_BOOTSTRAP, KAFKA_TOPIC, WATERMARK
from common.io import write_text
from common.session import build_spark
from common.streaming import ProgressRecorder, raise_on_failure, stop_gracefully
from common.transforms import parse_kafka


def check_bronze(spark) -> None:
    """Bronze doit contenir chaque offset du topic, une seule fois."""
    keys = ["kafka_partition", "kafka_offset"]
    bronze = spark.read.schema("kafka_partition INT, kafka_offset LONG").json(BRONZE_RAW).cache()
    topic = (
        spark.read.format("kafka").option("kafka.bootstrap.servers", KAFKA_BOOTSTRAP).option("subscribe", KAFKA_TOPIC)
        .load().select(F.col("partition").alias(keys[0]), F.col("offset").alias(keys[1])).cache()
    )
    counts = {
        "messages du topic": topic.count(),
        "lignes Bronze": bronze.count(),
        "absents de Bronze": topic.join(bronze, keys, "left_anti").count(),
        "en double dans Bronze": bronze.count() - bronze.distinct().count(),
    }
    text = "=== Pedali · Partie 4 · complétude de Bronze ===\n" + "\n".join(f"{k:<22}: {v}" for k, v in counts.items())
    print(text, flush=True)
    write_text("partie4_bronze.txt", text)
    if counts["absents de Bronze"] or counts["en double dans Bronze"]:
        raise RuntimeError("Bronze incomplet ou dupliqué")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", type=int, default=90, help="0 = jusqu'à interruption")
    parser.add_argument("--bronze-catchup", action="store_true",
                        help="complète Bronze jusqu'à la fin du topic, contrôle, puis s'arrête")
    args = parser.parse_args()

    spark = build_spark("pedali-partie4-streaming", streaming=True)
    spark.streams.addListener(ProgressRecorder(spark, "partie4_progress.jsonl"))

    def kafka(starting: str):
        return (
            spark.readStream.format("kafka")
            .option("kafka.bootstrap.servers", KAFKA_BOOTSTRAP)
            .option("subscribe", KAFKA_TOPIC)
            .option("startingOffsets", starting)
            .load()
        )

    def start_bronze(**trigger):
        # La couche Bronze part du début du topic : elle garde tout, même l'invalide.
        return (
            parse_kafka(kafka("earliest"))
            .select("raw_json", "kafka_partition", "kafka_offset", "kafka_ts", F.to_date("kafka_ts").alias("ingest_date"))
            .writeStream.format("json")
            .option("path", BRONZE_RAW)
            .option("checkpointLocation", f"{CHECKPOINTS}/p4_bronze_raw")
            .partitionBy("ingest_date")
            .outputMode("append")
            .queryName("p4_bronze")
            .trigger(**trigger)
            .start()
        )

    if args.bronze_catchup:
        start_bronze(availableNow=True).awaitTermination()
        check_bronze(spark)
        spark.stop()
        return

    live = parse_kafka(kafka("latest")).withColumn(
        "retard_min", F.round((F.col("kafka_ts").cast("double") - F.col("event_ts").cast("double")) / 60, 1)
    )
    shown = ["trip_id", "city", "status", "event_time", "kafka_ts", "retard_min", "kafka_partition", "kafka_offset"]

    def console(df, name: str, mode: str, seconds: int, rows: int = 20):
        return (
            df.writeStream.format("console").option("truncate", False).option("numRows", rows)
            .outputMode(mode).queryName(name).trigger(processingTime=f"{seconds} seconds").start()
        )

    bronze = start_bronze(processingTime="10 seconds")
    windows = (
        live.withWatermark("event_ts", WATERMARK)
        .groupBy(F.window("event_ts", "10 minutes"), "city")
        .agg(F.count("*").alias("events"))
    )
    queries = [
        bronze,
        console(live.select(*shown), "p4_console_raw", "append", 10, 12),
        console(live.groupBy("city", "status").agg(F.count("*").alias("events")).orderBy("city", "status"),
                "p4_counts_complete", "complete", 15, 25),
        console(windows, "p4_watermark", "update", 15),
        console(live.filter("retard_min > 10").select(*shown), "p4_late_events", "append", 15),
    ]
    note = (
        "Partie 4 démarrée : micro-batches de 10 s et 15 s.\n"
        f"- bronze : {BRONZE_RAW}\n"
        f"- watermark : {WATERMARK} sur event_time\n"
    )
    print(note, flush=True)

    deadline = time.monotonic() + args.seconds if args.seconds else float("inf")
    while time.monotonic() < deadline:
        raise_on_failure(queries)
        time.sleep(1)

    dropped = sum(op.get("numRowsDroppedByWatermark", 0) for p in queries[3].recentProgress for op in p["stateOperators"])
    summary = f"événements écartés par le watermark dans p4_watermark : {dropped}"
    stop_gracefully(queries)
    print(summary, flush=True)
    write_text("partie4_streaming.txt", note + summary)
    spark.stop()


if __name__ == "__main__":
    main()
