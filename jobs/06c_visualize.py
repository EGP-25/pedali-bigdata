#!/usr/bin/env python3
"""Réseau d'une ville : taille des sommets ~ PageRank, épaisseur des arêtes ~ trajets."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
from pyspark.sql import functions as F

from common.config import GOLD_GRAPH, GRAPH_EXCHANGE, NET_RATIO, PREUVES
from common.session import build_spark

ROLE_COLORS = {"source": "#c8553d", "puits": "#2f6690", "equilibre": "#b8b8aa"}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--city", default="Marrakech")
    parser.add_argument("--min-trips", type=int, default=3)
    args = parser.parse_args()

    spark = build_spark("pedali-partie6-viz")
    in_city = F.col("city") == args.city
    nodes = (
        spark.read.parquet(f"{GRAPH_EXCHANGE}/vertices").filter(in_city).select("id", "name", "lat", "lon", "capacity")
        .join(spark.read.parquet(f"{GOLD_GRAPH}/result_type=pagerank").select("id", "pagerank"), "id")
        .join(spark.read.parquet(f"{GOLD_GRAPH}/result_type=balance").groupBy("id")
              .agg(F.sum("net_balance").alias("net")), "id")
        .collect()
    )
    edges = (
        spark.read.parquet(f"{GRAPH_EXCHANGE}/edges_global")
        .filter(in_city & (F.col("trip_count") >= args.min_trips)).collect()
    )
    spark.stop()

    graph = nx.DiGraph()
    for n in nodes:
        ratio = n["net"] / n["capacity"]
        role = "source" if ratio <= -NET_RATIO else "puits" if ratio >= NET_RATIO else "equilibre"
        graph.add_node(n["id"], name=n["name"], pr=n["pagerank"], role=role)
    graph.add_weighted_edges_from((e["src"], e["dst"], e["trip_count"]) for e in edges)

    pos = {n["id"]: (n["lon"], n["lat"]) for n in nodes}
    top_pr = max(d["pr"] for _, d in graph.nodes(data=True))
    heaviest = max(d["weight"] for *_, d in graph.edges(data=True))
    fig, ax = plt.subplots(figsize=(12, 8.5), facecolor="white")
    nx.draw_networkx_edges(
        graph, pos, ax=ax, width=[0.4 + 6 * d["weight"] / heaviest for *_, d in graph.edges(data=True)],
        edge_color="#5c677d", alpha=0.45, arrowsize=9, connectionstyle="arc3,rad=0.08", node_size=200,
    )
    nx.draw_networkx_nodes(
        graph, pos, ax=ax, node_size=[520 * d["pr"] / top_pr for _, d in graph.nodes(data=True)],
        node_color=[ROLE_COLORS[d["role"]] for _, d in graph.nodes(data=True)], edgecolors="white", linewidths=0.8,
    )
    hubs = set(sorted(graph, key=lambda n: -graph.nodes[n]["pr"])[:5])
    busiest = {n for s, t, d in graph.edges(data=True) if d["weight"] > heaviest / 2 for n in (s, t)}
    for node in hubs | busiest:
        ax.annotate(graph.nodes[node]["name"], pos[node], xytext=(0, 13), textcoords="offset points", ha="center",
                    fontsize=9, weight="bold", bbox={"fc": "white", "ec": "none", "alpha": 0.8, "pad": 1})
    labels = {"source": "se vide", "puits": "sature", "equilibre": "équilibrée"}
    for role, color in ROLE_COLORS.items():
        ax.scatter([], [], c=color, s=80, label=labels[role])
    ax.legend(loc="lower left", frameon=False, title="Solde cumulé")
    ax.set_title(f"Réseau {args.city} : taille = PageRank, épaisseur = trajets (arêtes ≥ {args.min_trips} trajets)")
    ax.axis("off")
    out = PREUVES / "captures" / f"reseau_{args.city.lower()}.png"
    fig.tight_layout()
    fig.savefig(out, dpi=130)
    print(f"visualisation écrite : {out}")


if __name__ == "__main__":
    main()
