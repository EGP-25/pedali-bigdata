#!/usr/bin/env python3
"""Génère le référentiel stations.json (400 stations, 4 villes)."""

from __future__ import annotations

import json
import random
from pathlib import Path

SEED = 42
OUT = Path(__file__).resolve().parent / "stations.json"

CITIES = {
    "Casablanca": {
        "code": "CAS",
        "n": 160,
        "center": (33.5731, -7.5898),
        "quartiers": [
            "Maarif", "Gauthier", "Racine", "Ain Diab", "Sidi Maarouf",
            "Bourgogne", "Oasis", "Hay Hassani", "Anfa", "Derb Sultan",
            "Belvédère", "Californie", "Oulfa", "Sidi Bernoussi", "Habous",
        ],
    },
    "Rabat": {
        "code": "RAB",
        "n": 90,
        "center": (34.0209, -6.8416),
        "quartiers": [
            "Agdal", "Hassan", "Hay Riad", "Océan", "Souissi",
            "Yacoub El Mansour", "Aviation", "Médina", "Les Orangers", "Akkari",
        ],
    },
    "Marrakech": {
        "code": "MAR",
        "n": 90,
        "center": (31.6295, -7.9811),
        "quartiers": [
            "Médina", "Guéliz", "Hivernage", "Palmeraie", "Sidi Youssef",
            "M'hamid", "Daoudiate", "Majorelle", "Targa", "Amelkis",
        ],
    },
    "Tanger": {
        "code": "TAN",
        "n": 60,
        "center": (35.7595, -5.8340),
        "quartiers": [
            "Malabata", "Centre-ville", "Médina", "Iberia", "Californie",
            "Boubana", "Mesnana", "Cap Spartel", "Dradeb", "Marshan",
        ],
    },
}

ZONE_TYPES = [
    "gare",
    "universite",
    "plage",
    "centre_affaires",
    "residentiel",
    "tourisme",
    "hopital",
    "stade",
]

# Stations nommées, utilisées par les scénarios injectés et les plus courts chemins.
NAMED = {
    ("Casablanca", 1): ("Casa-Voyageurs", "gare", "Belvédère", 36),
    ("Casablanca", 8): ("Casa-Marina Drain", "plage", "Ain Diab", 28),
    ("Rabat", 1): ("Rabat-Ville", "gare", "Hassan", 32),
    ("Marrakech", 1): ("Jemaa el-Fna", "tourisme", "Médina", 30),
    ("Marrakech", 2): ("Koutoubia", "tourisme", "Médina", 24),
    ("Marrakech", 3): ("Jardin Majorelle", "tourisme", "Majorelle", 22),
    ("Marrakech", 10): ("Marrakech-Gare", "gare", "Guéliz", 34),
    ("Tanger", 1): ("Tanger-Ville", "gare", "Centre-ville", 30),
}


def jitter(rng: random.Random, center: tuple[float, float], scale: float = 0.045) -> tuple[float, float]:
    lat = center[0] + rng.uniform(-scale, scale)
    lon = center[1] + rng.uniform(-scale, scale)
    return round(lat, 6), round(lon, 6)


def zone_for(rng: random.Random, quartier: str) -> str:
    q = quartier.lower()
    if "gare" in q or quartier in {"Hassan", "Belvédère", "Guéliz", "Centre-ville"}:
        weights = [0.18, 0.10, 0.06, 0.22, 0.16, 0.12, 0.08, 0.08]
    elif quartier in {"Ain Diab", "Océan", "Malabata", "Cap Spartel"}:
        weights = [0.04, 0.06, 0.34, 0.08, 0.14, 0.22, 0.04, 0.08]
    elif quartier in {"Maarif", "Agdal", "Hay Riad", "Sidi Maarouf"}:
        weights = [0.06, 0.10, 0.04, 0.32, 0.22, 0.08, 0.10, 0.08]
    elif quartier in {"Médina", "Majorelle", "Habous"}:
        weights = [0.04, 0.06, 0.04, 0.10, 0.16, 0.42, 0.08, 0.10]
    else:
        weights = [0.08, 0.16, 0.06, 0.12, 0.34, 0.10, 0.08, 0.06]
    return rng.choices(ZONE_TYPES, weights=weights, k=1)[0]


def build() -> list[dict]:
    rng = random.Random(SEED)
    stations: list[dict] = []
    for city, meta in CITIES.items():
        for i in range(1, meta["n"] + 1):
            named = NAMED.get((city, i))
            if named:
                name, zone, quartier, capacity = named
            else:
                quartier = rng.choice(meta["quartiers"])
                zone = zone_for(rng, quartier)
                name = f"{quartier} {i:03d}"
                capacity = rng.choice([12, 16, 18, 20, 24, 28, 32])
            lat, lon = jitter(rng, meta["center"])
            stations.append(
                {
                    "station_id": f"S-{meta['code']}-{i:03d}",
                    "name": name,
                    "city": city,
                    "quartier": quartier,
                    "zone_type": zone,
                    "capacity": capacity,
                    "lat": lat,
                    "lon": lon,
                }
            )
    if len(stations) != 400:
        raise RuntimeError(f"référentiel incomplet: {len(stations)}")
    return stations


def main() -> None:
    stations = build()
    OUT.write_text(json.dumps(stations, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(stations)} stations écrites dans {OUT}")


if __name__ == "__main__":
    main()
