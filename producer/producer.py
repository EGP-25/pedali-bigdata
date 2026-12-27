#!/usr/bin/env python3
"""Simulateur d'événements Pedali.ma.

Modes :
  --mode file  --n 50000     écrit trips_history.jsonl
  --mode kafka --rate 20     publie dans le topic trips

Deux horloges sont distinguées, comme dans un vrai système :
  - event_time   : instant où le changement d'état a eu lieu sur la borne ;
  - instant d'émission : instant où le message quitte la borne ou le téléphone.

Un événement en retard garde donc un event_time exact et part plus tard. Les
événements sont émis dans l'ordre d'émission grâce à un tas : la fin d'un trajet
de 40 minutes est publiée 40 minutes après son déverrouillage.

Cas réels injectés :
  - ~5 % d'événements en retard (jusqu'à 15 minutes)
  - ~2 % de doublons (même trip_id + même status)
  - flux pendulaires résidentiel <-> centre d'affaires
  - une station qui se vide (S-CAS-008)
  - une boucle touristique à Marrakech (S-MAR-001 -> 002 -> 003 -> 001)
  - un véhicule qui accumule les pannes (V-EB-FAULT)
  - en option (--bad-rate), des messages invalides pour éprouver la quarantaine
"""

from __future__ import annotations

import argparse
import heapq
import itertools
import json
import os
import random
import signal
import time
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

CITY_WEIGHTS = {"Casablanca": 0.42, "Rabat": 0.22, "Marrakech": 0.22, "Tanger": 0.14}
VEHICLES = {
    # type : (poids, préfixe, prix de base, prix par minute au-delà de 10 min)
    "BIKE": (0.34, "BK", 6.0, 0.4),
    "EBIKE": (0.41, "EB", 9.0, 0.7),
    "SCOOTER": (0.25, "SC", 8.0, 0.6),
}

DRAIN_STATION = "S-CAS-008"
LOOP = ("S-MAR-001", "S-MAR-002", "S-MAR-003")
FAULT_VEHICLE = "V-EB-FAULT"

LATE_RATE = 0.05
DUP_RATE = 0.02
MAX_LATE_S = 15 * 60
MIN_TRIP_S, MAX_TRIP_S = 240, 4200
# Durée maximale d'un trajet, réservation et retard compris : période de chauffe.
WARMUP = timedelta(seconds=MAX_TRIP_S + 300 + MAX_LATE_S)

# Demande relative par heure (UTC) : creux nocturne, pointes du matin et du soir.
HOURLY_DEMAND = [
    0.15, 0.10, 0.08, 0.08, 0.12, 0.35, 1.10, 1.70, 1.80, 1.20, 0.90, 1.00,
    1.15, 1.10, 1.00, 1.05, 1.25, 1.75, 1.80, 1.40, 1.00, 0.70, 0.45, 0.25,
]
MAX_DEMAND = max(HOURLY_DEMAND)


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def period_of(dt: datetime) -> str:
    if 6 <= dt.hour < 10:
        return "matin"
    if 17 <= dt.hour < 21:
        return "soir"
    return "journee"


def price_of(vtype: str, duration_s: int) -> float:
    _, _, base, per_minute = VEHICLES[vtype]
    return round(base + max(0, duration_s - 600) / 60.0 * per_minute, 2)


def load_stations(path: Path) -> list[dict]:
    stations = json.loads(path.read_text(encoding="utf-8"))
    if len(stations) != 400:
        raise SystemExit(f"stations.json : 400 stations attendues, {len(stations)} lues")
    return stations


@dataclass(frozen=True)
class Emission:
    """Message prêt à partir : `at` est l'instant d'émission."""

    at: datetime
    event: dict
    late_s: int = 0
    duplicate: bool = False


class TripFactory:
    """Construit des trajets cohérents, avec les scénarios du cahier des charges."""

    def __init__(self, stations: list[dict], rng: random.Random, run_id: str = ""):
        self.rng = rng
        # Le préfixe de session évite qu'un redémarrage réutilise un trip_id :
        # sinon le dédoublonnage aval supprimerait de vrais trajets.
        self.prefix = f"T-{run_id}-" if run_id else "T-"
        self.seq = 0
        self.loop_cursor = 0
        self.by_id = {s["station_id"]: s for s in stations}
        self.by_city: dict[str, list[dict]] = {}
        self.by_zone: dict[tuple[str, str], list[dict]] = {}
        for s in stations:
            self.by_city.setdefault(s["city"], []).append(s)
            self.by_zone.setdefault((s["city"], s["zone_type"]), []).append(s)

    def _zone(self, city: str, zone: str) -> list[dict]:
        return self.by_zone.get((city, zone)) or self.by_city[city]

    def _pick_od(self, city: str, when: datetime) -> tuple[dict, dict]:
        rng, stations = self.rng, self.by_city[city]
        if city == "Casablanca" and rng.random() < 0.10:
            others = [s for s in stations if s["station_id"] != DRAIN_STATION]
            return self.by_id[DRAIN_STATION], rng.choice(others)

        period = period_of(when)
        if period != "journee" and rng.random() < 0.62:
            home = rng.choice(self._zone(city, "residentiel"))
            work = rng.choice(self._zone(city, "centre_affaires"))
            return (home, work) if period == "matin" else (work, home)
        if city == "Marrakech" and rng.random() < 0.18:
            tourism = self._zone(city, "tourisme")
            return rng.choice(tourism), rng.choice(tourism)

        src = rng.choice(stations)
        # ~6 % de boucles locales (départ = arrivée), traitées à part en partie 6
        if rng.random() < 0.06:
            return src, src
        return src, rng.choice([s for s in stations if s is not src])

    def trip(self, when: datetime) -> list[dict]:
        """Événements d'un trajet réservé à `when`, avec leurs instants réels."""
        rng = self.rng
        self.seq += 1
        city = rng.choices(list(CITY_WEIGHTS), weights=list(CITY_WEIGHTS.values()))[0]
        vtype = rng.choices(list(VEHICLES), weights=[v[0] for v in VEHICLES.values()])[0]

        if rng.random() < 0.035:
            city, vtype = "Marrakech", "BIKE"
            hop = self.loop_cursor % 3
            self.loop_cursor += 1
            start, end = self.by_id[LOOP[hop]], self.by_id[LOOP[(hop + 1) % 3]]
        else:
            start, end = self._pick_od(city, when)

        vehicle = f"V-{VEHICLES[vtype][1]}-{rng.randint(1, 1800):04d}"
        broken = rng.random() < 0.012
        if broken:
            vehicle, vtype = FAULT_VEHICLE, "EBIKE"
        battery = None if vtype == "BIKE" else rng.randint(18, 98)

        base = {
            "trip_id": f"{self.prefix}{self.seq:08d}",
            "user_id": f"U-{rng.randint(10000, 28000)}",
            "vehicle_id": vehicle,
            "vehicle_type": vtype,
            "start_station": start["station_id"],
            "end_station": None,
            "city": start["city"],
        }

        def event(status: str, at: datetime, level: int | None, **ended) -> dict:
            return {
                **base,
                "end_station": ended.get("end_station"),
                "status": status,
                "duration_s": ended.get("duration_s"),
                "distance_km": ended.get("distance_km"),
                "battery_pct": level,
                "price_mad": ended.get("price_mad"),
                "event_time": iso(at),
            }

        events = [event("RESERVED", when, battery)]
        if not broken and rng.random() < 0.08:
            cancelled = when + timedelta(seconds=rng.randint(20, 180))
            return [*events, event("CANCELLED", cancelled, battery)]

        unlocked = when + timedelta(seconds=rng.randint(15, 90))
        events.append(event("UNLOCKED", unlocked, battery))
        if broken or rng.random() < 0.045:
            fault_at = unlocked + timedelta(seconds=rng.randint(40, 400))
            level = None if battery is None else max(5, battery - 10)
            return [*events, event("FAULT_REPORTED", fault_at, level)]

        duration = rng.randint(MIN_TRIP_S, MAX_TRIP_S)
        level = None if battery is None else max(4, battery - rng.randint(4, 28))
        events.append(
            event(
                "ENDED",
                unlocked + timedelta(seconds=duration),
                level,
                end_station=end["station_id"],
                duration_s=duration,
                distance_km=round(max(0.4, duration / 3600 * rng.uniform(9.0, 18.0)), 2),
                price_mad=price_of(vtype, duration),
            )
        )
        return events


class Simulator:
    """Flux infini d'émissions, trié par instant d'émission."""

    # Nombre moyen de messages par trajet, doublons compris (mesuré par les tests).
    EVENTS_PER_TRIP = 2.97

    def __init__(self, factory: TripFactory, start: datetime, rate: float, seasonal: bool):
        self.factory = factory
        self.rng = factory.rng
        self.seasonal = seasonal
        peak = MAX_DEMAND if seasonal else 1.0
        self.trips_per_s = rate / self.EVENTS_PER_TRIP * peak
        self.clock = start
        self.heap: list[tuple[datetime, int, Emission]] = []
        self.order = itertools.count()

    def _push(self, emission: Emission) -> None:
        heapq.heappush(self.heap, (emission.at, next(self.order), emission))

    def _next_trip(self) -> None:
        # Processus de Poisson ; l'amincissement reproduit la demande horaire.
        while True:
            self.clock += timedelta(seconds=self.rng.expovariate(self.trips_per_s))
            if not self.seasonal:
                break
            if self.rng.random() < HOURLY_DEMAND[self.clock.hour] / MAX_DEMAND:
                break
        for event in self.factory.trip(self.clock):
            happened = datetime.strptime(event["event_time"], "%Y-%m-%dT%H:%M:%SZ")
            happened = happened.replace(tzinfo=timezone.utc)
            late = self.rng.randint(60, MAX_LATE_S) if self.rng.random() < LATE_RATE else 0
            sent_at = happened + timedelta(seconds=late)
            self._push(Emission(sent_at, event, late))
            if self.rng.random() < DUP_RATE:
                resend = sent_at + timedelta(seconds=self.rng.randint(1, 30))
                self._push(Emission(resend, dict(event), late, duplicate=True))

    def __iter__(self) -> Iterator[Emission]:
        while True:
            # Le prochain message n'est sûr que si aucun trajet futur ne le précède.
            while not self.heap or self.heap[0][0] >= self.clock.replace(microsecond=0):
                self._next_trip()
            yield heapq.heappop(self.heap)[2]


def corrupt(event: dict, rng: random.Random) -> bytes:
    """Message invalide réaliste : JSON tronqué, statut ou station inconnus."""
    kind = rng.choice(["truncated", "status", "station"])
    if kind == "status":
        event = {**event, "status": "UNKNOWN"}
    elif kind == "station":
        event = {**event, "start_station": "S-XXX-999"}
    body = json.dumps(event, ensure_ascii=False).encode("utf-8")
    return body[: len(body) // 2] if kind == "truncated" else body


def write_file(stations: list[dict], n: int, out: Path, seed: int) -> None:
    """Historique batch de 7 jours, déterministe pour une graine donnée."""
    out.parent.mkdir(parents=True, exist_ok=True)
    days = 7
    start = datetime(2026, 11, 9, tzinfo=timezone.utc)
    mean_demand = sum(HOURLY_DEMAND) / 24
    rate = n / (days * 86400) / mean_demand
    factory = TripFactory(stations, random.Random(seed))
    stream = iter(Simulator(factory, start, rate, seasonal=True))
    stats: Counter = Counter()
    with out.open("w", encoding="utf-8", newline="\n") as fh:
        for item in itertools.islice(stream, n):
            fh.write(json.dumps(item.event, ensure_ascii=False) + "\n")
            stats["late"] += item.late_s > 0
            stats["duplicate"] += item.duplicate
    print(f"{n} événements écrits dans {out} ; {dict(stats)}")


def publish_kafka(stations: list[dict], args: argparse.Namespace) -> None:
    from kafka import KafkaProducer

    now = datetime.now(timezone.utc)
    run_id = f"{int(now.timestamp()):x}"
    rng = random.Random(args.seed if args.seed is not None else run_id)
    producer = KafkaProducer(
        bootstrap_servers=args.bootstrap.split(","),
        key_serializer=lambda v: v.encode("utf-8"),
        acks="all",
        linger_ms=20,
        # Un broker saturé peut perdre son leader plusieurs secondes : on insiste deux minutes
        # avant d'abandonner un message (10 essais à 100 ms ne couvraient qu'une seconde).
        retries=240,
        retry_backoff_ms=500,
        request_timeout_ms=120_000,
        # Une seule requête en vol : l'ordre par clé survit aux nouvelles tentatives.
        max_in_flight_requests_per_connection=1,
    )

    running = True

    def stop(*_) -> None:
        nonlocal running
        running = False

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    stats: Counter = Counter()

    def failed(exc: BaseException) -> None:
        stats["failed"] += 1
        print(f"échec de publication : {exc}", flush=True)

    first_kept = now - timedelta(minutes=args.prime_minutes)
    simulator = Simulator(TripFactory(stations, rng, run_id), first_kept - WARMUP, args.rate, False)
    print(
        f"producteur run={run_id} -> {args.bootstrap} topic={args.topic} "
        f"rate={args.rate}/s amorçage={args.prime_minutes} min",
        flush=True,
    )

    report_at = time.monotonic() + 30
    for item in simulator:
        if item.at < first_kept:
            continue  # chauffe : trajets déjà en cours au démarrage
        while running and (wait := (item.at - datetime.now(timezone.utc)).total_seconds()) > 0:
            time.sleep(min(wait, 0.5))
        if not running:
            break
        invalid = rng.random() < args.bad_rate
        value = corrupt(item.event, rng) if invalid else json.dumps(item.event, ensure_ascii=False).encode("utf-8")
        producer.send(args.topic, key=item.event["trip_id"], value=value).add_errback(failed)
        stats["sent"] += 1
        stats["late"] += item.late_s > 0
        stats["duplicate"] += item.duplicate
        stats["invalid"] += invalid
        if args.max_events and stats["sent"] >= args.max_events:
            break
        if time.monotonic() >= report_at:
            print(f"bilan {dict(stats)}", flush=True)
            report_at += 30

    producer.flush(timeout=30)
    producer.close(timeout=30)
    print(f"arrêt propre ; bilan {dict(stats)}", flush=True)


def parse_args() -> argparse.Namespace:
    root = Path(__file__).resolve().parent.parent
    p = argparse.ArgumentParser(description="Simulateur d'événements Pedali.ma")
    p.add_argument("--mode", choices=["file", "kafka"], required=True)
    p.add_argument("--n", type=int, default=50000, help="nombre d'événements en mode file")
    p.add_argument("--rate", type=float, default=20.0, help="événements / seconde en mode kafka")
    p.add_argument("--out", default=str(root / "data" / "trips_history.jsonl"))
    p.add_argument("--stations", default=os.environ.get("STATIONS_PATH", str(root / "data" / "stations.json")))
    p.add_argument("--bootstrap", default=os.environ.get("KAFKA_BOOTSTRAP", "localhost:9092"))
    p.add_argument("--topic", default=os.environ.get("KAFKA_TOPIC", "trips"))
    p.add_argument("--seed", type=int, default=None, help="défaut : 42 en mode file, aléatoire en mode kafka")
    p.add_argument("--prime-minutes", type=int, default=0, help="passé récent rejoué au démarrage")
    p.add_argument("--bad-rate", type=float, default=0.0, help="part de messages invalides (test de quarantaine)")
    p.add_argument("--max-events", type=int, default=0, help="0 = illimité")
    args = p.parse_args()
    if args.rate <= 0 or args.n <= 0:
        p.error("--rate et --n doivent être positifs")
    return args


def main() -> None:
    args = parse_args()
    stations = load_stations(Path(args.stations))
    if args.mode == "file":
        write_file(stations, args.n, Path(args.out), 42 if args.seed is None else args.seed)
    else:
        publish_kafka(stations, args)


if __name__ == "__main__":
    main()
