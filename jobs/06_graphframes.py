#!/usr/bin/env python3
"""Partie 6 — analyse de graphes GraphFrames (PySpark)."""

from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from graphframes import GraphFrame
from pyspark.sql import functions as F

from common.config import (
    CHECKPOINTS, CORRIDOR_MIN_TRIPS, DRAIN_STATION, GOLD_GRAPH, GRAPH_EXCHANGE, LOOP_STATIONS,
    NET_RATIO, PAGERANK_RESET, PAGERANK_TOL, SILVER_HISTORY,
)
from common.io import df_to_records, write_json, write_text
from common.rebalancing import plan_missions
from common.session import build_spark
from common.transforms import period, read_stations


def weighted_edges(trips, *keys):
    """Arêtes TRIP agrégées depuis les trajets : les moyennes restent exactes."""
    return trips.groupBy("src", "dst", "city", *keys).agg(
        F.count("*").alias("trip_count"),
        F.round(F.avg("duration_s"), 1).alias("avg_duration_s"),
        F.round(F.avg("distance_km"), 2).alias("avg_distance_km"),
    ).withColumn("relationship", F.lit("TRIP"))


def main() -> None:
    spark = build_spark("pedali-partie6-graphframes")
    # Graphe de 400 sommets : moins de partitions, moins de tâches vides à chaque itération.
    spark.conf.set("spark.sql.shuffle.partitions", "4")
    spark.conf.set("spark.sql.adaptive.enabled", "false")
    spark.sparkContext.setCheckpointDir(f"{CHECKPOINTS}/graphframes")
    timings: dict[str, float] = {}
    t0 = time.perf_counter()

    def timed(name, action):
        start = time.perf_counter()
        result = action()
        timings[name] = round(time.perf_counter() - start, 2)
        print(f"{name} : {timings[name]} s", flush=True)
        return result

    def materialize(df, name):
        """Écrit puis relit : coupe le lineage et fournit l'échange Parquet à GraphX."""
        path = f"{GRAPH_EXCHANGE}/{name}"
        df.coalesce(2).write.mode("overwrite").parquet(path)
        return spark.read.parquet(path).cache()

    # --- 1. Sommets, arêtes, orphelines et boucles
    vertices = materialize(read_stations(spark).withColumnRenamed("station_id", "id"), "vertices")
    ended = (
        spark.read.parquet(SILVER_HISTORY)
        .select(F.col("start_station").alias("src"), F.col("end_station").alias("dst"), "city",
                "duration_s", "distance_km", period(F.col("event_ts")).alias("period"))
        .cache()
    )
    ids = [r["id"] for r in vertices.select("id").collect()]
    known = F.col("src").isin(ids) & F.coalesce(F.col("dst").isin(ids), F.lit(False))
    n_orphans = ended.filter(~known).count()
    n_self_loops = ended.filter("src = dst").count()
    trips = ended.filter(known & (F.col("src") != F.col("dst")))

    edges_period = materialize(weighted_edges(trips, "period"), "edges")
    edges = materialize(weighted_edges(trips), "edges_global")
    g = GraphFrame(vertices, edges)

    # --- 2. Contrôles
    dangling = edges.join(vertices, edges.dst == vertices.id, "left_anti").count()
    dangling += edges.join(vertices, edges.src == vertices.id, "left_anti").count()
    if dangling:
        raise RuntimeError(f"{dangling} arêtes orphelines dans le graphe")
    counts_city = df_to_records(
        vertices.groupBy("city").agg(F.count("*").alias("vertices"))
        .join(edges.groupBy("city").agg(F.count("*").alias("edges"), F.sum("trip_count").alias("trips")), "city")
        .orderBy("city")
    )

    # --- 3. Motifs, corridors, degrés pondérés et soldes
    round_trips = (
        g.find("(a)-[e1]->(b); (b)-[e2]->(a)").filter("a.id < b.id")
        .select(F.col("a.city").alias("city"), F.col("a.id").alias("station_a"), F.col("b.id").alias("station_b"),
                F.col("e1.trip_count").alias("trips_ab"), F.col("e2.trip_count").alias("trips_ba"))
        # Un aller-retour vaut par son sens le plus faible, sinon un flux à sens unique arrive en tête.
        .withColumn("strength", F.least("trips_ab", "trips_ba"))
        .cache()
    )
    # Sur un graphe aussi dense, un triangle d'arêtes à 1 trajet n'est que du hasard.
    triangles = (
        GraphFrame(vertices, edges.filter("trip_count >= 3"))
        .find("(a)-[e1]->(b); (b)-[e2]->(c); (c)-[e3]->(a)")
        .filter("a.id < b.id AND a.id < c.id AND b.id <> c.id")
        .select(F.col("a.city").alias("city"), F.col("a.id").alias("a"), F.col("b.id").alias("b"),
                F.col("c.id").alias("c"), F.col("e1.trip_count").alias("ab"), F.col("e2.trip_count").alias("bc"),
                F.col("e3.trip_count").alias("ca"))
        .withColumn("strength", F.least("ab", "bc", "ca"))
        .cache()
    )
    n_round_trips = timed("motif_aller_retour", round_trips.count)
    n_triangles = timed("motif_triangle", triangles.count)
    corridors = edges.filter(F.col("trip_count") >= CORRIDOR_MIN_TRIPS).cache()

    def flow(edge_df, side, name, *keys):
        return edge_df.groupBy(F.col(side).alias("id"), *keys).agg(F.sum("trip_count").alias(name))

    balance = (
        vertices.crossJoin(spark.createDataFrame([("matin",), ("journee",), ("soir",)], ["period"]))
        .join(flow(edges_period, "dst", "in_trips", "period"), ["id", "period"], "left")
        .join(flow(edges_period, "src", "out_trips", "period"), ["id", "period"], "left")
        .fillna(0, ["in_trips", "out_trips"])
        .withColumn("net_balance", F.col("in_trips") - F.col("out_trips"))
        .withColumn("net_ratio", F.round(F.col("net_balance") / F.col("capacity"), 3))
        .withColumn("role", F.when(F.col("net_ratio") <= -NET_RATIO, "source")
                    .when(F.col("net_ratio") >= NET_RATIO, "puits").otherwise("equilibre"))
        .cache()
    )
    degrees = (
        vertices.select("id", "name", "city")
        .join(g.degrees, "id", "left").join(g.inDegrees, "id", "left").join(g.outDegrees, "id", "left")
        .join(flow(edges, "dst", "weighted_in"), "id", "left").join(flow(edges, "src", "weighted_out"), "id", "left")
        .fillna(0)
    )

    # --- PageRank et composantes
    # pageRank() et connectedComponents() calculent dès l'appel : l'appel entier est chronométré.
    def compute(build):
        df = build().cache()
        df.count()
        return df

    ranked = timed("pagerank", lambda: compute(lambda: g.pageRank(
        resetProbability=PAGERANK_RESET, tol=PAGERANK_TOL
    ).vertices.select("id", "name", "city", "zone_type", "pagerank")))
    pagerank = ranked.join(ranked.groupBy("city").agg(F.avg("pagerank").alias("avg")), "city").withColumn(
        "pr_ratio", F.round(F.col("pagerank") / F.col("avg"), 3)
    ).drop("avg").cache()
    components = timed("composantes", lambda: compute(
        lambda: g.connectedComponents(algorithm="graphx").select("id", "city", "component")))
    n_components = components.select("component").distinct().count()

    # --- 6. Rééquilibrage : le camion va du puits vers la station qui se vide
    corridor_map = {(r["src"], r["dst"]): r["trip_count"] for r in corridors.collect()}
    unbalanced = balance.filter("role <> 'equilibre'").join(pagerank.select("id", "pr_ratio"), "id")
    missions = plan_missions([r.asDict() for r in unbalanced.collect()], corridor_map)
    if not missions:
        raise RuntimeError("aucune mission : vérifier les seuils de rééquilibrage")
    missions_df = spark.createDataFrame(missions)

    zones = vertices.select("id", "zone_type")
    pendular = df_to_records(
        trips.join(zones.toDF("src", "z_start"), "src").join(zones.toDF("dst", "z_end"), "dst")
        .filter("z_start IN ('residentiel','centre_affaires') AND z_end IN ('residentiel','centre_affaires') "
                "AND z_start <> z_end")
        .groupBy("period", "z_start", "z_end").count().orderBy("period", "z_start")
    )

    # --- 7. Restitution : graph_analysis/<type>/city=<ville>
    results = {
        "balance": balance, "pagerank": pagerank, "degrees": degrees, "corridors": corridors,
        "round_trips": round_trips, "triangles": triangles, "components": components, "rebalancing": missions_df,
    }

    def write_all():
        for name, df in results.items():
            path = f"{GOLD_GRAPH}/result_type={name}"
            df.coalesce(1).write.mode("overwrite").partitionBy("city").parquet(path)

    timed("ecriture_gold", write_all)
    timings["total"] = round(time.perf_counter() - t0, 2)

    drain = df_to_records(balance.filter(F.col("id") == DRAIN_STATION).orderBy("period")
                          .select("period", "in_trips", "out_trips", "net_balance", "net_ratio", "role"))
    loop = df_to_records(edges.filter(F.col("src").isin(LOOP_STATIONS) & F.col("dst").isin(LOOP_STATIONS))
                         .orderBy(F.desc("trip_count")).select("src", "dst", "trip_count"))
    top_triangles = df_to_records(triangles.orderBy(F.desc("strength")), 6)
    top_round = df_to_records(round_trips.orderBy(F.desc("strength"), "station_a"), 6)
    top_pr = df_to_records(pagerank.orderBy(F.desc("pagerank")), 10)
    roles = {f"{r['period']}/{r['role']}": r["count"] for r in balance.groupBy("period", "role").count().collect()}

    pend = {(r["period"], r["z_start"]): r["count"] for r in pendular}
    best = top_triangles[0]
    scenarios = {
        "station_qui_se_vide": all(r["role"] == "source" for r in drain),
        "boucle_touristique": [best["a"], best["b"], best["c"]] == LOOP_STATIONS,
        "flux_pendulaires": pend.get(("matin", "residentiel"), 0) > 5 * pend.get(("matin", "centre_affaires"), 0)
        and pend.get(("soir", "centre_affaires"), 0) > 5 * pend.get(("soir", "residentiel"), 0),
    }
    write_json(
        "partie6_graphframes.json",
        {"vertices": len(ids), "edges": edges.count(), "orphan_trips": n_orphans, "self_loops": n_self_loops,
         "components": n_components, "counts_city": counts_city, "timings_s": timings, "drain": drain, "loop": loop,
         "round_trips": n_round_trips, "triangles": n_triangles, "corridors": corridors.count(), "roles": roles,
         "pendular": pendular, "missions": missions, "scenarios": scenarios},
    )
    lines = [
        "=== Pedali · Partie 6 · GraphFrames ===",
        f"sommets / arêtes   : {len(ids)} / {edges.count()}   composantes : {n_components}",
        f"trajets orphelins  : {n_orphans}   boucles départ = arrivée (à part) : {n_self_loops}",
        f"temps (s)          : {timings}",
        "",
        "Schéma des sommets : " + ", ".join(f"{f.name}:{f.dataType.simpleString()}" for f in vertices.schema),
        "Schéma des arêtes  : " + ", ".join(f"{f.name}:{f.dataType.simpleString()}" for f in edges_period.schema),
        "",
        *(f"  {r['city']:<12} V={r['vertices']:<4} E={r['edges']:<6} trajets={r['trips']}" for r in counts_city),
        "",
        "Top PageRank",
        *(f"  {r['id']}  {r['name']:<22} {r['city']:<12} {r['pagerank']:.4f}  x{r['pr_ratio']:.2f}" for r in top_pr),
        "",
        f"Aller-retour (a)->(b);(b)->(a) : {n_round_trips} paires, les plus équilibrées",
        *(f"  {r['station_a']} <-> {r['station_b']}  {r['trips_ab']}/{r['trips_ba']}" for r in top_round),
        f"Boucles (a)->(b)->(c)->(a) : {n_triangles} avec 3 trajets ou plus par arête",
        *(f"  {r['a']} -> {r['b']} -> {r['c']}  {r['ab']}/{r['bc']}/{r['ca']}" for r in top_triangles),
        "",
        f"Station {DRAIN_STATION}",
        *(f"  {r['period']:<8} arrivées={r['in_trips']} départs={r['out_trips']} solde={r['net_balance']} "
          f"ratio={r['net_ratio']} {r['role']}" for r in drain),
        "",
        "Flux pendulaires",
        *(f"  {r['period']:<8} {r['z_start']} -> {r['z_end']} : {r['count']}" for r in pendular),
        "",
        f"Missions camion : {len(missions)} (puits -> station qui se vide), les plus urgentes",
        *(f"  {m['city']:<11} {m['period']:<8} {m['from_id']} -> {m['to_id']}  {m['vehicles']} véh.  "
          f"{m['distance_km']} km  urgence={m['urgency']}"
          for m in sorted(missions, key=lambda m: -m["urgency"])[:10]),
        "",
        *(f"  [{'OK' if ok else 'ÉCHEC'}] scénario {name}" for name, ok in scenarios.items()),
    ]
    text = "\n".join(lines)
    print(text, flush=True)
    write_text("partie6_graphframes.txt", text)
    spark.stop()
    if not all(scenarios.values()):
        sys.exit(1)


if __name__ == "__main__":
    main()
