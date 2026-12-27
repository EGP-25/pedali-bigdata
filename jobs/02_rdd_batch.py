#!/usr/bin/env python3
"""Partie 2 — traitement batch SparkCore (RDD)."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common.config import BRONZE_HISTORY
from common.io import write_json, write_text
from common.session import build_spark


def parse_line(line: str) -> dict | None:
    try:
        return json.loads(line)
    except json.JSONDecodeError:
        return None


def timed(action):
    start = time.perf_counter()
    result = action()
    return result, round(time.perf_counter() - start, 3)


def main() -> None:
    spark = build_spark("pedali-partie2-rdd")
    sc = spark.sparkContext

    events = sc.textFile(BRONZE_HISTORY).map(parse_line).filter(lambda e: e is not None)
    ended = events.filter(lambda e: e["status"] == "ENDED")

    # CA par ville : le job 0 de Spark UI, deux stages séparés par le shuffle.
    revenue = ended.map(lambda e: (e["city"], e["price_mad"])).reduceByKey(lambda a, b: a + b)
    lineage = revenue.toDebugString().decode("utf-8")
    revenue_rows, revenue_s = timed(lambda: sorted(revenue.collect()))

    # Durée moyenne : (somme, nombre) accumulés en un seul passage.
    duration = (
        ended.map(lambda e: ((e["city"], e["vehicle_type"]), (e["duration_s"], 1)))
        .reduceByKey(lambda a, b: (a[0] + b[0], a[1] + b[1]))
        .mapValues(lambda acc: round(acc[0] / acc[1], 1))
    )
    duration_rows, duration_s = timed(lambda: sorted(duration.collect()))

    starts = ended.map(lambda e: (e["start_station"], 1)).reduceByKey(lambda a, b: a + b)
    top_starts, top_s = timed(lambda: starts.takeOrdered(5, key=lambda kv: (-kv[1], kv[0])))
    n_ended, count_s = timed(ended.count)

    # Les ~2 % de doublons gonflent le CA brut : même calcul après dédoublonnage.
    unique = ended.map(lambda e: (e["trip_id"], (e["city"], e["price_mad"]))).reduceByKey(lambda a, _: a)
    clean = unique.values().mapValues(lambda p: (p, 1)).reduceByKey(lambda a, b: (a[0] + b[0], a[1] + b[1]))
    clean_rows, clean_s = timed(lambda: dict(clean.collect()))
    n_clean = sum(n for _, n in clean_rows.values())

    timings = {"revenue": revenue_s, "duration": duration_s, "top5": top_s, "count": count_s, "dedup_revenue": clean_s}
    lines = [
        "=== Pedali · Partie 2 · SparkCore RDD ===",
        f"trajets ENDED : {n_ended} événements, {n_clean} trajets distincts ({n_ended - n_clean} doublons)",
        f"temps (s)     : {timings}",
        "",
        "Chiffre d'affaires par ville (MAD)      brut   dédoublonné",
        *(f"  {c:<14} {v:>28,.2f} {clean_rows[c][0]:>13,.2f}" for c, v in revenue_rows),
        "",
        "Durée moyenne (s) par ville et type de véhicule",
        *(f"  {c:<14} {t:<8} {avg:8.1f}" for (c, t), avg in duration_rows),
        "",
        "Top 5 stations de départ",
        *(f"  {s}  {n}" for s, n in top_starts),
        "",
        "Lineage revenue.toDebugString()",
        lineage,
        "",
        "Transformations (lazy) : textFile, map, filter, reduceByKey, mapValues, values",
        "Actions                : collect, count, takeOrdered",
        "toDebugString n'est ni l'une ni l'autre : il décrit le lineage sans lancer de job.",
    ]
    text = "\n".join(lines)
    print(text, flush=True)
    write_text("partie2_rdd.txt", text)
    write_text("partie2_lineage.txt", lineage)
    write_json(
        "partie2_rdd.json",
        {
            "ended_events": n_ended,
            "ended_trips": n_clean,
            "timings_s": timings,
            "revenue_by_city": [
                {"city": c, "raw_mad": round(v, 2), "clean_mad": round(clean_rows[c][0], 2), "trips": clean_rows[c][1]}
                for c, v in revenue_rows
            ],
            "avg_duration": [{"city": c, "vehicle_type": t, "avg_duration_s": a} for (c, t), a in duration_rows],
            "top_start_stations": [{"station_id": s, "trips": n} for s, n in top_starts],
        },
    )
    spark.stop()


if __name__ == "__main__":
    main()
