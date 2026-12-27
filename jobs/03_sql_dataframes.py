#!/usr/bin/env python3
"""Partie 3 — Spark SQL, DataFrames, UDF, Parquet, Catalyst."""

from __future__ import annotations

import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from pyspark.sql import functions as F
from pyspark.sql.types import StringType

from common.config import BRONZE_HISTORY, SILVER_HISTORY
from common.io import write_json, write_text
from common.schemas import TRIP_SCHEMA
from common.session import build_spark
from common.transforms import read_stations, start_station_dim, trip_band

ROUNDS = 5
UDF_ROWS = 5_000_000


@F.udf(StringType())
def trip_band_udf(duration_s):
    if duration_s is None:
        return None
    if duration_s < 600:
        return "court"
    return "moyen" if duration_s <= 1800 else "long"


def benchmark(variants: dict) -> dict:
    """Médiane sur ROUNDS tours alternés, après un tour de chauffe non compté.

    Mesurer une variante une seule fois, en premier, lui ferait porter le
    démarrage des JVM et des workers Python. Chaque action reconstruit sa requête :
    recollecter le même DataFrame réutiliserait les shuffles déjà calculés.
    """
    samples = {name: [] for name in variants}
    for round_id in range(ROUNDS + 1):
        for name, action in variants.items():
            start = time.perf_counter()
            action()
            if round_id:
                samples[name].append(time.perf_counter() - start)
    return {
        name: {"median_s": round(statistics.median(v), 3), "min_s": round(min(v), 3), "max_s": round(max(v), 3)}
        for name, v in samples.items()
    }


def main() -> None:
    spark = build_spark("pedali-partie3-sql")
    trips = spark.read.schema(TRIP_SCHEMA).json(BRONZE_HISTORY).withColumn("event_ts", F.to_timestamp("event_time"))
    stations = read_stations(spark)
    ended = trips.filter(F.col("status") == "ENDED")
    clean = ended.dropDuplicates(["trip_id", "status"])

    def revenue(df):
        return (
            df.groupBy("city")
            .agg(F.round(F.sum("price_mad"), 2).alias("revenue_mad"), F.count("*").alias("trips"))
            .orderBy("city")
        )

    ended.createOrReplaceTempView("trips_ended")

    def revenue_sql():
        return spark.sql(
            """
            SELECT city, ROUND(SUM(price_mad), 2) AS revenue_mad, COUNT(*) AS trips
            FROM trips_ended GROUP BY city ORDER BY city
            """
        )

    joined = ended.join(start_station_dim(stations), "start_station", "left")
    print("=== explain(True) jointure trajets x stations ===", flush=True)
    joined.explain(True)
    write_text("partie3_explain.txt", joined._jdf.queryExecution().toString())

    (
        clean.join(start_station_dim(stations), "start_station", "left")
        .withColumn("trip_band", trip_band(F.col("duration_s")))
        .withColumn("event_date", F.to_date("event_ts"))
        .drop("event_time")
        .coalesce(2)
        .write.mode("overwrite")
        .partitionBy("city")
        .parquet(SILVER_HISTORY)
    )
    silver = spark.read.parquet(SILVER_HISTORY)
    by_zone = (
        silver.groupBy("city", "start_zone")
        .agg(F.count("*").alias("trips"), F.round(F.sum("price_mad"), 2).alias("revenue_mad"))
        .orderBy("city", "start_zone")
    )

    raw_rows = [r.asDict() for r in revenue(ended).collect()]
    sql_rows = [r.asDict() for r in revenue_sql().collect()]
    clean_rows = [r.asDict() for r in revenue(silver).collect()]
    zone_rows = [r.asDict() for r in by_zone.collect()]
    if raw_rows != sql_rows:
        raise RuntimeError("l'API DataFrame et Spark SQL divergent")

    def bands(column):
        return lambda: sorted(ended.groupBy(column.alias("band")).count().collect())

    rdd = spark.sparkContext.textFile(BRONZE_HISTORY).map(json.loads).filter(lambda e: e["status"] == "ENDED")
    timings = benchmark(
        {
            "ca_rdd": lambda: rdd.map(lambda e: (e["city"], e["price_mad"])).reduceByKey(lambda a, b: a + b).collect(),
            "ca_dataframe": lambda: revenue(ended).collect(),
            "ca_sql": lambda: revenue_sql().collect(),
            "ca_parquet": lambda: revenue(silver).collect(),
            "band_udf": bands(trip_band_udf("duration_s")),
            "band_native": bands(trip_band(F.col("duration_s"))),
        }
    )
    # Sur 14 750 lignes, la lecture du JSON masque le coût de l'UDF : on l'isole sur un grand volume.
    durations = spark.range(UDF_ROWS, numPartitions=4).select((F.col("id") % 4200).cast("int").alias("duration_s"))

    def count_long(column):
        return lambda: durations.filter(column == "long").count()

    timings |= benchmark(
        {
            "udf_5M": count_long(trip_band_udf("duration_s")),
            "native_5M": count_long(trip_band(F.col("duration_s"))),
        }
    )
    udf_counts, native_counts = bands(trip_band_udf("duration_s"))(), bands(trip_band(F.col("duration_s")))()
    if udf_counts != native_counts:
        raise RuntimeError("la version UDF et la version native divergent")

    partitions = sorted(r[0] for r in silver.select("city").distinct().collect())
    lines = [
        "=== Pedali · Partie 3 · Spark SQL / DataFrames ===",
        "CA par ville : brut (DataFrame = SQL), puis Silver dédoublonné",
        *(
            f"  {r['city']:<12} {r['revenue_mad']:>12,.2f} MAD {r['trips']:>6} | "
            f"{c['revenue_mad']:>12,.2f} MAD {c['trips']:>6} trajets"
            for r, c in zip(raw_rows, clean_rows, strict=True)
        ),
        "",
        "Trajets et CA par ville x type de zone (Silver)",
        *(f"  {r['city']:<12} {r['start_zone']:<16} {r['trips']:>6} {r['revenue_mad']:>12,.2f}" for r in zone_rows),
        "",
        f"trip_band : {[(r['band'], r['count']) for r in native_counts]}",
        "",
        f"Temps d'exécution : médiane de {ROUNDS} tours alternés, après chauffe",
        *(f"  {k:<14} {v['median_s']:>7.3f} s   [{v['min_s']} ; {v['max_s']}]" for k, v in timings.items()),
        "",
        f"Silver history : {silver.count()} lignes, partitions city={partitions}",
    ]
    text = "\n".join(lines)
    print(text, flush=True)
    write_text("partie3_sql.txt", text)
    write_json(
        "partie3_sql.json",
        {"revenue_raw": raw_rows, "revenue_clean": clean_rows, "by_zone": zone_rows, "timings": timings,
         "bands": {r["band"]: r["count"] for r in native_counts}},
    )
    spark.stop()


if __name__ == "__main__":
    main()
