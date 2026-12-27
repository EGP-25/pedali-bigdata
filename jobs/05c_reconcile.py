#!/usr/bin/env python3
"""Partie 5 — audit de complétude : chaque message Kafka doit être justifié.

Compter les doublons de Silver ne prouve pas l'absence de perte. Ce job relit
Kafka en batch jusqu'au dernier offset validé et vérifie l'égalité :

    messages lus = lignes Silver + doublons + retards + quarantaine

Un événement absent de Silver n'est classé « retard » que si son event_time est
sous le watermark de son micro-batch, relu dans le checkpoint. Tout autre cas
est une perte inexpliquée et met le job en échec.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from pyspark.sql import functions as F
from pyspark.sql.types import IntegerType, LongType, StructField, StructType

from common.config import (
    GOLD_KPI, KAFKA_BOOTSTRAP, KAFKA_TOPIC, QUARANTINE, QUARANTINE_CHECKPOINT, SILVER_CHECKPOINT, SILVER_CLEAN,
)
from common.io import write_json, write_text
from common.session import build_spark
from common.streaming import committed_batches
from common.transforms import enrich_and_qualify, parse_kafka, read_stations

STEADY_BATCHES = 5

RANGES = StructType(
    [
        StructField("kafka_partition", IntegerType()),
        StructField("batch_id", IntegerType()),
        StructField("from_offset", LongType()),
        StructField("to_offset", LongType()),
        StructField("late_watermark_ms", LongType()),
    ]
)


def offset_ranges(batches: list[dict]) -> list[tuple]:
    """Plage d'offsets de chaque batch, avec le watermark qui filtre ses retards.

    Spark 3.5 filtre les retards du batch N avec le watermark du batch N-1.
    """
    rows, previous, late_watermark = [], {}, 0
    for batch in batches:
        position = batch["offsets"][KAFKA_TOPIC]
        for partition, end in position.items():
            begin = previous.get(partition, 0)
            if end > begin:
                rows.append((int(partition), batch["batch_id"], begin, end, late_watermark))
        previous, late_watermark = position, batch["watermark_ms"]
    return rows


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--label", default="final", help="suffixe des fichiers de preuve")
    args = parser.parse_args()

    spark = build_spark("pedali-partie5-reconciliation")
    spark.conf.set("spark.sql.shuffle.partitions", "4")
    batches = committed_batches(spark, SILVER_CHECKPOINT)
    if batches[0]["batch_id"] != 0:
        raise RuntimeError("checkpoint purgé : l'historique des watermarks est incomplet")
    last = batches[-1]
    ending = json.dumps(last["offsets"])

    raw = (
        spark.read.format("kafka")
        .option("kafka.bootstrap.servers", KAFKA_BOOTSTRAP)
        .option("subscribe", KAFKA_TOPIC)
        .option("startingOffsets", "earliest")
        .option("endingOffsets", ending)
        .load()
    )
    ranges = F.broadcast(spark.createDataFrame(offset_ranges(batches), RANGES))
    parsed = enrich_and_qualify(parse_kafka(raw), read_stations(spark))
    messages = (
        parsed.join(
            ranges,
            (parsed.kafka_partition == ranges.kafka_partition)
            & (parsed.kafka_offset >= ranges.from_offset)
            & (parsed.kafka_offset < ranges.to_offset),
        )
        .drop(ranges.kafka_partition)
        .withColumn("too_late", F.col("event_ts").cast("long") * 1000 <= F.col("late_watermark_ms"))
        .select("trip_id", "status", "city", "event_ts", "kafka_ts", "kafka_partition", "kafka_offset",
                "batch_id", "late_watermark_ms", "too_late", "reject_reason")
        .cache()
    )

    silver = spark.read.parquet(SILVER_CLEAN).cache()
    silver_keys = silver.select("kafka_partition", "kafka_offset", F.lit(1).alias("in_silver"))
    silver_trips = silver.select("trip_id", "status").distinct().withColumn("key_in_silver", F.lit(1))

    fate = (
        F.when(F.col("reject_reason").isNotNull(), "quarantaine")
        .when(F.col("in_silver") == 1, "silver")
        .when(F.col("too_late"), "retard")
        .when(F.col("key_in_silver") == 1, "doublon")
        .otherwise("inexplique")
    )
    judged = (
        messages.join(silver_keys, ["kafka_partition", "kafka_offset"], "left")
        .join(silver_trips, ["trip_id", "status"], "left")
        .withColumn("sort", fate)
        .cache()
    )
    counts = {r["sort"]: r["count"] for r in judged.groupBy("sort").count().collect()}
    consumed = sum(last["offsets"][KAFKA_TOPIC].values())
    n_silver = silver.count()
    # La quarantaine a son propre checkpoint : après un crash, elle peut être en avance ou en
    # retard sur Silver. On compare donc les deux jusqu'à l'offset que les deux ont validé.
    quarantine_end = committed_batches(spark, QUARANTINE_CHECKPOINT)[-1]["offsets"][KAFKA_TOPIC]
    common = F.lit(False)
    for partition, end in last["offsets"][KAFKA_TOPIC].items():
        limit = min(end, quarantine_end.get(partition, 0))
        common |= (F.col("kafka_partition") == int(partition)) & (F.col("kafka_offset") < limit)
    position = ["kafka_partition", "kafka_offset"]
    rejects = judged.filter((F.col("sort") == "quarantaine") & common).select(*position, "reject_reason")
    quarantined, quarantine_gap = {}, 0
    if counts.get("quarantaine"):
        table = spark.read.json(QUARANTINE).filter(common).select(*position, "reject_reason").cache()
        quarantined = {r["reject_reason"]: r["count"] for r in table.groupBy("reject_reason").count().collect()}
        quarantine_gap = table.exceptAll(rejects).count() + rejects.exceptAll(table).count()
    duplicate_keys = silver.groupBy("trip_id", "status").count().filter("count > 1").count()

    # Gold : chaque fenêtre émise doit retrouver exactement les trajets de Silver.
    gold = spark.read.format("delta").load(GOLD_KPI)
    closed = gold.agg(F.max("window_end")).first()[0]
    expected = (
        silver.filter("status = 'ENDED'")
        .groupBy(F.window("event_ts", "10 minutes").alias("w"), "city")
        .agg(F.count("*").alias("n"), F.round(F.sum("price_mad"), 2).alias("mad"))
        .select(F.col("w.start").alias("window_start"), F.col("w.end").alias("window_end"), "city", "n", "mad")
        .filter(F.col("window_end") <= F.lit(closed))
    )
    compared = expected.join(gold, ["window_start", "window_end", "city"], "full")
    same = F.col("n").eqNullSafe(F.col("trips_ended")) & (F.abs(F.col("mad") - F.col("revenue_mad")) < 0.011)
    gold_stats = compared.agg(
        F.count("*").alias("windows"),
        F.coalesce(F.sum((~F.coalesce(same, F.lit(False))).cast("int")), F.lit(0)).alias("mismatches"),
        F.coalesce(F.sum("trips_ended"), F.lit(0)).alias("trips"),
    ).first().asDict()

    # Latence d'ingestion : écriture dans Kafka -> début du micro-batch Silver.
    # Régime établi : les derniers micro-batches seulement, car le rattrapage d'un arrêt
    # mesure la durée de l'arrêt et non la vitesse du pipeline.
    recent = [r[0] for r in silver.select("processed_ts").distinct().orderBy(F.desc("processed_ts"))
              .limit(STEADY_BATCHES).collect()]
    latency = silver.filter(F.col("processed_ts").isin(recent)).select(
        (F.col("processed_ts").cast("double") - F.col("kafka_ts").cast("double")).alias("s"))
    p50, p95, p99 = latency.approxQuantile("s", [0.5, 0.95, 0.99], 0.001)

    examples = [
        r.asDict()
        for r in judged.filter("sort = 'retard'")
        .select("trip_id", "status", "event_ts", "kafka_ts", "batch_id",
                F.timestamp_millis("late_watermark_ms").alias("watermark"),
                F.round((F.col("kafka_ts").cast("double") - F.col("event_ts").cast("double")) / 60, 1).alias("retard_min"),
                "kafka_partition", "kafka_offset")
        .orderBy(F.col("retard_min").desc()).limit(5).collect()
    ]

    checks = {
        "tous_les_messages_classes": sum(counts.values()) == consumed,
        "aucune_perte_inexpliquee": counts.get("inexplique", 0) == 0,
        "silver_retrouve_dans_kafka": counts.get("silver", 0) == n_silver,
        "aucun_doublon_silver": duplicate_keys == 0,
        "quarantaine_complete": quarantine_gap == 0,
        "gold_egal_silver": gold_stats["mismatches"] == 0,
    }
    report = {
        "label": args.label, "last_batch": last["batch_id"], "offsets": last["offsets"][KAFKA_TOPIC],
        "consumed": consumed, "fate": counts, "silver_rows": n_silver, "quarantine_reasons": quarantined,
        "gold": gold_stats, "latency_s": {"p50": round(p50, 1), "p95": round(p95, 1), "p99": round(p99, 1)},
        "late_examples": examples, "checks": checks,
    }
    lines = [
        f"=== Pedali · audit de complétude ({args.label}) ===",
        f"dernier batch validé : {last['batch_id']}  offsets {last['offsets'][KAFKA_TOPIC]}",
        f"messages Kafka lus   : {consumed}",
        *(f"  {k:<12} {counts.get(k, 0):>8}" for k in ("silver", "doublon", "retard", "quarantaine", "inexplique")),
        f"quarantaine          : {quarantined}",
        f"Gold tumbling        : {gold_stats}",
        f"latence ({STEADY_BATCHES} derniers batches) : p50={p50:.1f}s p95={p95:.1f}s p99={p99:.1f}s",
        "",
        "Exemples d'événements écartés par le watermark",
        *(f"  {e['trip_id']} {e['status']:<9} event={e['event_ts']} kafka={e['kafka_ts']:%H:%M:%S} "
          f"retard={e['retard_min']} min  watermark={e['watermark']} batch={e['batch_id']}" for e in examples),
        "",
        *(f"  [{'OK' if ok else 'ÉCHEC'}] {name}" for name, ok in checks.items()),
    ]
    text = "\n".join(lines)
    print(text, flush=True)
    write_text(f"partie5_reconciliation_{args.label}.txt", text)
    write_json(f"partie5_reconciliation_{args.label}.json", report)
    spark.stop()
    if not all(checks.values()):
        sys.exit(1)


if __name__ == "__main__":
    main()
