"""Contrat du simulateur : schéma, taux injectés, ordre et unicité des trajets."""

import itertools
import json
import random
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "producer"))

import producer as p  # noqa: E402

STATIONS = p.load_stations(ROOT / "data" / "stations.json")
START = datetime(2026, 12, 1, tzinfo=timezone.utc)
N = 30_000


def simulate(run_id="", seed=1, rate=20.0, n=N, seasonal=False):
    factory = p.TripFactory(STATIONS, random.Random(seed), run_id)
    return list(itertools.islice(p.Simulator(factory, START, rate, seasonal), n))


@pytest.fixture(scope="module")
def flow():
    # Débit faible : l'échantillon couvre plusieurs heures, bien au-delà de la
    # chauffe, donc les trajets longs et les retards y sont représentés.
    return simulate(rate=1.0)


def event_time(item):
    return datetime.strptime(item.event["event_time"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def test_emissions_are_ordered(flow):
    assert all(a.at <= b.at for a, b in itertools.pairwise(flow))


def test_lateness_is_emission_minus_event_time(flow):
    for item in flow:
        if not item.duplicate:
            assert abs((item.at - event_time(item)).total_seconds() - item.late_s) < 1.001
    assert max(i.late_s for i in flow) <= 15 * 60


def test_injected_rates(flow):
    assert sum(i.late_s > 0 for i in flow) / N == pytest.approx(0.05, abs=0.01)
    assert sum(i.duplicate for i in flow) / N == pytest.approx(0.02, abs=0.005)


def test_duplicates_share_trip_and_status(flow):
    keys = Counter((i.event["trip_id"], i.event["status"]) for i in flow if not i.duplicate)
    assert max(keys.values()) == 1


def test_only_ended_events_carry_trip_measures(flow):
    for item in flow:
        e = item.event
        for field in ("end_station", "duration_s", "distance_km", "price_mad"):
            assert (e[field] is not None) == (e["status"] == "ENDED")
        assert (e["battery_pct"] is None) == (e["vehicle_type"] == "BIKE")


def test_restart_never_reuses_a_trip_id():
    ids = [{i.event["trip_id"] for i in simulate(run_id=r, n=2000)} for r in ("a1", "a2")]
    assert not ids[0] & ids[1]


def test_file_mode_is_reproducible():
    assert simulate(seed=42, n=2000, seasonal=True) == simulate(seed=42, n=2000, seasonal=True)


def test_requested_rate_is_respected():
    items = simulate(rate=2.0, n=40_000)
    kept = [i for i in items if i.at > START + p.WARMUP]
    seconds = (kept[-1].at - kept[0].at).total_seconds()
    assert len(kept) / seconds == pytest.approx(2.0, rel=0.05)


def test_scenarios_are_present(flow):
    starts, faults, loops = Counter(), Counter(), Counter()
    for e in (i.event for i in flow):
        if e["status"] == "RESERVED" and e["city"] == "Casablanca":
            starts[e["start_station"]] += 1
        if e["status"] == "FAULT_REPORTED":
            faults[e["vehicle_id"]] += 1
        if e["status"] == "ENDED":
            loops[(e["start_station"], e["end_station"])] += 1
    assert starts.most_common(1)[0][0] == p.DRAIN_STATION
    assert faults.most_common(1)[0][0] == p.FAULT_VEHICLE
    a, b, c = p.LOOP
    assert {k for k, _ in loops.most_common(3)} == {(a, b), (b, c), (c, a)}


def test_commuter_flows_reverse_between_morning_and_evening():
    zone = {s["station_id"]: s["zone_type"] for s in STATIONS}
    factory = p.TripFactory(STATIONS, random.Random(3))
    flows = Counter()
    for hour in (8, 18):
        for _ in range(3000):
            for e in factory.trip(START + timedelta(hours=hour)):
                if e["status"] == "ENDED":
                    flows[(hour, zone[e["start_station"]], zone[e["end_station"]])] += 1
    home, work = "residentiel", "centre_affaires"
    assert flows[(8, home, work)] > 10 * flows[(8, work, home)]
    assert flows[(18, work, home)] > 10 * flows[(18, home, work)]


def test_corrupted_messages_are_really_invalid():
    rng, event = random.Random(5), p.TripFactory(STATIONS, random.Random(5)).trip(START)[0]
    known = {s["station_id"] for s in STATIONS}
    for _ in range(50):
        try:
            body = json.loads(p.corrupt(event, rng))
        except ValueError:
            continue
        assert body["status"] == "UNKNOWN" or body["start_station"] not in known
