#!/usr/bin/env python3
"""Compare degrés et PageRank GraphFrames / GraphX sur le même graphe."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from pyspark.sql import functions as F
from pyspark.sql.window import Window

from common.config import GOLD_GRAPH, PAGERANK_TOL
from common.io import df_to_records, write_json, write_text
from common.session import build_spark


def main() -> None:
    spark = build_spark("pedali-partie6-compare")
    read = lambda name: spark.read.parquet(f"{GOLD_GRAPH}/result_type={name}")  # noqa: E731
    both = (
        read("degrees").select("id", "name", "city", F.col("degree").alias("gf_degree"),
                               F.col("inDegree").alias("gf_in"), F.col("outDegree").alias("gf_out"))
        .join(read("pagerank").select("id", F.col("pagerank").alias("gf_pr")), "id")
        .join(read("graphx_metrics").select(
            "id", F.col("degree").alias("gx_degree"), F.col("in_degree").alias("gx_in"),
            F.col("out_degree").alias("gx_out"), F.col("pagerank").alias("gx_pr"),
            F.col("weighted_pagerank").alias("gx_weighted_pr")), "id")
        .withColumn("gf_rank", F.rank().over(Window.orderBy(F.desc("gf_pr"))))
        .withColumn("gx_rank", F.rank().over(Window.orderBy(F.desc("gx_pr"))))
        .withColumn("weighted_rank", F.rank().over(Window.orderBy(F.desc("gx_weighted_pr"))))
        .cache()
    )
    differs = (F.col("gf_degree") != F.col("gx_degree")) | (F.col("gf_in") != F.col("gx_in")) | (
        F.col("gf_out") != F.col("gx_out"))
    summary = both.agg(
        F.count("*").alias("stations"),
        F.sum(differs.cast("int")).alias("degree_mismatches"),
        F.avg(F.abs(F.col("gf_pr") - F.col("gx_pr"))).alias("avg_abs_pr_delta"),
        F.max(F.abs(F.col("gf_pr") - F.col("gx_pr"))).alias("max_abs_pr_delta"),
        F.corr("gf_rank", "gx_rank").alias("rank_corr_gf_gx"),
        F.corr("gx_rank", "weighted_rank").alias("rank_corr_structural_weighted"),
    ).first().asDict()
    top = df_to_records(both.orderBy("gf_rank"), 10)
    movers = df_to_records(both.withColumn("gain", F.col("gx_rank") - F.col("weighted_rank")).orderBy(F.desc("gain")), 5)
    write_json("partie6_compare.json", {"tolerance": PAGERANK_TOL, "summary": summary, "top": top, "movers": movers})
    lines = [
        "=== Comparaison GraphFrames / GraphX ===",
        f"critère d'arrêt commun     : {PAGERANK_TOL}",
        *(f"{k:<27}: {v if isinstance(v, int) else format(v, '.6f')}" for k, v in summary.items()),
        "",
        "Station      degré GF/GX   PageRank GF   PageRank GX   pondéré (rang)",
        *(f"{r['id']}  {r['gf_degree']:>5}/{r['gx_degree']:<5} {r['gf_pr']:>12.4f} {r['gx_pr']:>13.4f} "
          f"{r['gx_weighted_pr']:>9.4f} ({r['weighted_rank']})" for r in top),
        "",
        "Stations sous-estimées par le PageRank non pondéré",
        *(f"{r['id']}  {r['name']:<22} rang {r['gx_rank']} -> {r['weighted_rank']}" for r in movers),
    ]
    text = "\n".join(lines)
    print(text, flush=True)
    write_text("partie6_compare.txt", text)
    spark.stop()
    if summary["degree_mismatches"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
