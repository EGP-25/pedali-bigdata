"""Affectation des missions de rééquilibrage (Python pur, testable sans Spark).

Le camion part d'une station « puits » (trop pleine) et livre une station
« source » (qui se vide). Les quantités sont suivies : un véhicule excédentaire
n'est promis qu'une fois.
"""

from __future__ import annotations

from collections import defaultdict
from math import asin, cos, radians, sin, sqrt

from common.config import CORRIDOR_MIN_TRIPS, NET_RATIO, PAGERANK_HUB, TRUCK_CAPACITY


def haversine_km(a: dict, b: dict) -> float:
    lat1, lon1, lat2, lon2 = map(radians, (a["lat"], a["lon"], b["lat"], b["lon"]))
    h = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371.0 * asin(sqrt(h))


def urgency(station: dict) -> float:
    """|solde/capacité|, majoré de 25 % si la station est un hub du réseau."""
    hub = station["pr_ratio"] >= PAGERANK_HUB
    return abs(station["net_ratio"]) * (1.25 if hub else 1.0)


def plan_missions(balances: list[dict], corridors: dict[tuple[str, str], int]) -> list[dict]:
    """Affectation gloutonne : la station la plus urgente d'abord, le puits le plus proche ensuite."""
    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in balances:
        groups[(row["city"], row["period"])].append(row)

    missions: list[dict] = []
    for (city, period), rows in sorted(groups.items()):
        empty = sorted((r for r in rows if r["net_ratio"] <= -NET_RATIO), key=lambda r: (-urgency(r), r["id"]))
        full = [r for r in rows if r["net_ratio"] >= NET_RATIO]
        # On ne livre ni ne retire jamais plus que la capacité d'une station.
        surplus = {r["id"]: min(int(r["net_balance"]), r["capacity"]) for r in full}
        rank = 0
        for target in empty:
            need = min(int(-target["net_balance"]), target["capacity"])
            for donor in sorted(full, key=lambda r: (haversine_km(r, target), r["id"])):
                if need <= 0:
                    break
                quantity = min(need, surplus[donor["id"]], TRUCK_CAPACITY)
                if quantity <= 0:
                    continue
                surplus[donor["id"]] -= quantity
                need -= quantity
                rank += 1
                # Le corridor usager target -> donor explique le déséquilibre que le camion compense.
                trips = corridors.get((target["id"], donor["id"]), 0)
                notes = [f"{target['id']} se vide (solde {target['net_balance']}, ratio {target['net_ratio']:.2f})"]
                notes.append(f"{donor['id']} sature (solde +{donor['net_balance']}, ratio {donor['net_ratio']:.2f})")
                if target["pr_ratio"] >= PAGERANK_HUB:
                    notes.append(f"hub (PageRank {target['pr_ratio']:.2f}x la moyenne)")
                if trips >= CORRIDOR_MIN_TRIPS:
                    notes.append(f"corridor fréquenté ({trips} trajets)")
                missions.append(
                    {
                        "city": city,
                        "period": period,
                        "rank": rank,
                        "from_id": donor["id"],
                        "from_name": donor["name"],
                        "to_id": target["id"],
                        "to_name": target["name"],
                        "vehicles": quantity,
                        "distance_km": round(haversine_km(donor, target), 2),
                        "urgency": round(urgency(target), 3),
                        "corridor_trips": trips,
                        "motif": " ; ".join(notes),
                    }
                )
    return missions
