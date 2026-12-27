#!/usr/bin/env python3
"""Génère mesures.tex : chaque chiffre du rapport vient de preuves/metrics."""

from __future__ import annotations

import json
import re
import statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent
METRICS = HERE.parent / "preuves" / "metrics"


def load(name: str):
    return json.loads((METRICS / name).read_text(encoding="utf-8"))


def num(value: float, digits: int = 0) -> str:
    text = f"{value:,.{digits}f}"
    return text.replace(",", r"\,").replace(".", "{,}")


macros: dict[str, str] = {}


def put(name: str, value, digits: int = 0) -> None:
    macros[name] = value if isinstance(value, str) else num(value, digits)


cluster, rdd, sql = load("partie1_cluster.json"), load("partie2_rdd.json"), load("partie3_sql.json")
put("Coeurs", cluster["default_parallelism"])
put("RddEvents", rdd["ended_events"])
put("RddTrips", rdd["ended_trips"])
put("RddDup", rdd["ended_events"] - rdd["ended_trips"])
raw, clean = (sum(r[k] for r in rdd["revenue_by_city"]) for k in ("raw_mad", "clean_mad"))
put("CaEcart", raw - clean)
put("CaEcartPct", (raw / clean - 1) * 100, 1)
rows = [
    rf"{r['city']} & {num(r['raw_mad'], 2)} & {num(r['clean_mad'], 2)} & {num(r['trips'])} & "
    + " & ".join(num(d["avg_duration_s"]) for d in rdd["avg_duration"] if d["city"] == r["city"]) + r" \\"
    for r in rdd["revenue_by_city"]
]
put("TableCa", "\n".join(rows))
put("TopDeparts", ", ".join(rf"\texttt{{{s['station_id']}}} ({s['trips']})" for s in rdd["top_start_stations"]))
for key, macro in {"ca_rdd": "TRdd", "ca_dataframe": "TDf", "ca_sql": "TSql", "ca_parquet": "TParquet",
                   "band_udf": "TUdf", "band_native": "TNative", "udf_5M": "TUdfBig", "native_5M": "TNativeBig"}.items():
    put(macro, sql["timings"][key]["median_s"], 2)
put("UdfRatio", sql["timings"]["udf_5M"]["median_s"] / sql["timings"]["native_5M"]["median_s"], 1)
for band, macro in {"court": "BandCourt", "moyen": "BandMoyen", "long": "BandLong"}.items():
    put(macro, sql["bands"][band])

for label, prefix in (("avant_reprise", "Av"), ("apres_reprise", "Ap")):
    audit = load(f"partie5_reconciliation_{label}.json")
    put(prefix + "Batch", audit["last_batch"])
    put(prefix + "Lus", audit["consumed"])
    for fate, macro in {"silver": "Silver", "doublon": "Doublon", "retard": "Retard", "quarantaine": "Quarantaine",
                        "inexplique": "Perte"}.items():
        put(prefix + macro, audit["fate"].get(fate, 0))
    put(prefix + "Fenetres", audit["gold"]["windows"])
    put(prefix + "GoldTrips", audit["gold"]["trips"])
    put(prefix + "OffsetsKafka", " / ".join(num(audit["offsets"][p]) for p in "012"))
    assert all(audit["checks"].values()), f"audit {label} non conforme"
late = audit["late_examples"][0]
put("LateTrip", late["trip_id"])
put("LateEvent", late["event_ts"][11:19])
put("LateKafka", late["kafka_ts"][11:19])
put("LateWm", late["watermark"][11:19])
put("LateMin", late["retard_min"], 1)
put("LatP", audit["latency_s"]["p50"], 1)
put("LatPP", audit["latency_s"]["p95"], 1)

progress = [json.loads(x) for x in (METRICS / "partie5_progress.jsonl").read_text(encoding="utf-8").splitlines()]
silver = [r for r in progress if r["name"] == "p5_silver" and r["numInputRows"]]
put("BatchMed", statistics.median(r["durationMs"]["triggerExecution"] for r in silver) / 1000, 1)
put("DebitMax", max(r["processedRowsPerSecond"] for r in silver))

graph, cmp_ = load("partie6_graphframes.json"), load("partie6_compare.json")
gx = load("partie6_graphx.json")
put("GSommets", graph["vertices"]); put("GAretes", graph["edges"]); put("GBoucles", graph["self_loops"])
put("GComposantes", graph["components"]); put("GAllerRetour", graph["round_trips"])
put("GTriangles", graph["triangles"]); put("GMissions", len(graph["missions"])); put("GCorridors", graph["corridors"])
loop = {(r["src"][-3:], r["dst"][-3:]): r["trip_count"] for r in graph["loop"]}
put("GLoop", " / ".join(str(loop[p]) for p in (("001", "002"), ("002", "003"), ("003", "001"))))
put("TableDrain", "\n".join(
    rf"{r['period']} & {r['in_trips']} & {r['out_trips']} & ${r['net_balance']}$ & ${num(r['net_ratio'], 2)}$ \\"
    for r in graph["drain"]))
pend = {(r["period"], r["z_start"]): r["count"] for r in graph["pendular"]}
put("PMatinAller", pend[("matin", "residentiel")]); put("PMatinRetour", pend.get(("matin", "centre_affaires"), 0))
put("PSoirRetour", pend[("soir", "centre_affaires")]); put("PSoirAller", pend.get(("soir", "residentiel"), 0))
best = sorted(graph["missions"], key=lambda m: -m["urgency"])
put("TableMissions", "\n".join(
    rf"{m['city']} & {m['period']} & \texttt{{{m['from_id']}}} & \texttt{{{m['to_id']}}} & {m['vehicles']} & "
    rf"{num(m['distance_km'], 1)} & {num(m['urgency'], 2)} \\" for m in best[:2] + [m for m in best if m["to_id"] != best[0]["to_id"]][:4]))
put("TGfPr", graph["timings_s"]["pagerank"], 1); put("TGxPr", gx["pagerank_s"], 1); put("TGxWpr", gx["weighted_pagerank_s"], 1)
put("TGfTotal", graph["timings_s"]["total"]); put("TGxTotal", gx["total_s"])
s = cmp_["summary"]
put("CmpDegres", s["degree_mismatches"]); put("CmpMoy", s["avg_abs_pr_delta"], 5); put("CmpMax", s["max_abs_pr_delta"], 5)
put("CmpRang", s["rank_corr_gf_gx"], 4); put("CmpPondere", s["rank_corr_structural_weighted"], 2)
put("TableCmp", "\n".join(
    rf"\texttt{{{r['id']}}} & {r['gf_degree']} / {r['gx_degree']} & {num(r['gf_pr'], 4)} & {num(r['gx_pr'], 4)} & "
    rf"{num(r['gx_weighted_pr'], 3)} ({r['weighted_rank']}) \\" for r in cmp_["top"][:5]))
m = cmp_["movers"][0]
put("Mover", rf"\texttt{{{m['id']}}} ({m['name']})"); put("MoverDe", m["gx_rank"]); put("MoverA", m["weighted_rank"])

# Contenu du lake, lu dans la sortie de mc ls --recursive
units, lake = {"B": 1, "KiB": 1024, "MiB": 1024 ** 2}, {}
for line in (METRICS.parent / "logs" / "mc_ls_recursive.txt").read_text(encoding="utf-8").splitlines():
    found = re.match(r"\[.*?\]\s+([\d.]+)(\w+) STANDARD (.+)", line)
    size, unit, path = found.groups()
    folder = path.split("/")[0] if path.startswith("checkpoints/") else "/".join(path.split("/")[:2])
    count, total = lake.get(folder, (0, 0.0))
    lake[folder] = (count + 1, total + float(size) * units[unit])
assert {"bronze/trips_raw", "silver/trips_clean", "gold/kpi_city_10min", "gold/graph_analysis"} <= set(lake)
cells = [rf"\texttt{{{k.replace('_', chr(92) + '_')}/}} & {num(n)} & {num(b / 1024 ** 2, 2)}" for k, (n, b) in sorted(lake.items())]
half = (len(cells) + 1) // 2
put("TableLake", "\n".join(f"{a} & {b} \\\\" for a, b in zip(cells, cells[half:] + [" & & "])))

out = "".join(f"\\newcommand{{\\m{k}}}{{{v}}}\n" for k, v in macros.items())
(HERE / "mesures.tex").write_text("% Généré par mesures.py : ne pas modifier\n" + out, encoding="utf-8")
print(f"{len(macros)} mesures écrites")
