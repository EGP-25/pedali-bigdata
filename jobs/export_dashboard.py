#!/usr/bin/env python3
"""Publie l'instantané JSON lu par le tableau de bord d'exploitation."""

from __future__ import annotations

import json
import os
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import boto3
from pyspark.sql import functions as F

from common.config import (
    BUCKET, DASHBOARD_KEY, GOLD_GRAPH, GOLD_KPI, GOLD_RATES, GOLD_SESSIONS, METRICS, SILVER_CLEAN,
)
from common.io import df_to_records, utc_stamp, write_json
from common.session import build_spark
from common.transforms import read_stations


def pipeline_health() -> dict:
    """Débit et durée des micro-batches Silver, plus le dernier audit de complétude."""
    health = {}
    progress_file = METRICS / "partie5_progress.jsonl"
    if progress_file.exists():
        rows = [json.loads(line) for line in progress_file.read_text(encoding="utf-8").splitlines()]
        silver = [r for r in rows if r["name"] == "p5_silver" and r["numInputRows"]]
        if silver:
            durations = [r["durationMs"]["triggerExecution"] / 1000 for r in silver]
            health = {
                "batches": len(silver),
                "median_batch_s": round(statistics.median(durations), 2),
                "max_throughput": round(max(r["processedRowsPerSecond"] for r in silver), 1),
                "history": [
                    {"batch": r["batchId"], "rows": r["numInputRows"], "seconds": round(d, 2)}
                    for r, d in zip(silver, durations, strict=True)
                ][-40:],
            }
    audits = sorted(METRICS.glob("partie5_reconciliation_*.json"), key=lambda p: p.stat().st_mtime)
    if audits:
        health["audit"] = json.loads(audits[-1].read_text(encoding="utf-8"))
    return health


def main() -> None:
    spark = build_spark("pedali-export-dashboard")
    silver = spark.read.parquet(SILVER_CLEAN).cache()
    ended = F.col("status") == "ENDED"

    def measures(*keys):
        return (
            silver.filter(ended).groupBy(*keys)
            .agg(F.count("*").alias("trips"), F.round(F.sum("price_mad"), 2).alias("revenue_mad"),
                 F.round(F.avg("duration_s"), 1).alias("avg_duration_s"))
            .orderBy(*keys)
        )

    graph = lambda name: spark.read.parquet(f"{GOLD_GRAPH}/result_type={name}")  # noqa: E731
    delta = spark.read.format("delta")
    faults = (
        silver.groupBy("vehicle_id")
        .agg(F.sum((F.col("status") == "FAULT_REPORTED").cast("int")).alias("faults"),
             F.countDistinct("trip_id").alias("trips"))
        .filter("faults >= 3").orderBy(F.desc("faults"))
    )
    snapshot = {
        "generated_at": utc_stamp(),
        "kpis": silver.agg(
            F.count("*").alias("events"),
            F.sum(ended.cast("int")).alias("ended"),
            F.round(F.sum("price_mad"), 2).alias("revenue_mad"),
            F.round(F.avg("duration_s"), 1).alias("avg_duration_s"),
            F.sum((F.col("status") == "FAULT_REPORTED").cast("int")).alias("faults"),
            F.sum((F.col("status") == "CANCELLED").cast("int")).alias("cancels"),
        ).first().asDict(),
        "cities": df_to_records(measures("city")),
        "by_vehicle": df_to_records(measures("city", "vehicle_type")),
        "faulty_vehicles": df_to_records(faults, 10),
        "gold_windows": df_to_records(delta.load(GOLD_KPI).orderBy(F.desc("window_start"), "city"), 96),
        "rates": df_to_records(delta.load(GOLD_RATES).orderBy(F.desc("window_start"), "city"), 96),
        "sessions": delta.load(GOLD_SESSIONS).agg(
            F.count("*").alias("sessions"), F.round(F.avg("duration_s"), 1).alias("avg_duration_s"),
            F.sum((F.col("trips") > 1).cast("int")).alias("chained"), F.max("trips").alias("max_trips"),
        ).first().asDict(),
        "stations": df_to_records(read_stations(spark), 400),
        "pagerank": df_to_records(graph("pagerank").orderBy(F.desc("pagerank")), 400),
        "corridors": df_to_records(graph("corridors").orderBy(F.desc("trip_count")), 40),
        "rebalancing": df_to_records(graph("rebalancing").orderBy(F.desc("urgency"), "rank"), 200),
        "pipeline": pipeline_health(),
    }
    body = json.dumps(snapshot, ensure_ascii=False, default=str).encode("utf-8")
    # Identifiants lus dans AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY.
    boto3.client("s3", endpoint_url=os.environ["MINIO_ENDPOINT"], region_name="us-east-1").put_object(
        Bucket=BUCKET, Key=DASHBOARD_KEY, Body=body, ContentType="application/json"
    )
    write_json("dashboard_snapshot.json", snapshot)
    print(f"snapshot publié : {len(body)} octets, {snapshot['kpis']}", flush=True)
    spark.stop()


if __name__ == "__main__":
    main()
