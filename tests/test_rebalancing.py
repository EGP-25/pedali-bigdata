"""Missions de rééquilibrage : sens du camion, quantités et choix du puits."""

import sys
from collections import Counter
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "jobs"))

from common.config import TRUCK_CAPACITY  # noqa: E402
from common.rebalancing import haversine_km, plan_missions  # noqa: E402


def station(id_, net, capacity=20, lat=33.5, lon=-7.6, pr_ratio=1.0, period="matin"):
    return {
        "id": id_, "name": id_, "city": "Casablanca", "period": period, "capacity": capacity, "lat": lat, "lon": lon,
        "net_balance": net, "net_ratio": net / capacity, "pr_ratio": pr_ratio,
    }


def test_truck_goes_from_full_station_to_empty_station():
    [mission] = plan_missions([station("VIDE", -10), station("PLEINE", 10)], {})
    assert (mission["from_id"], mission["to_id"], mission["vehicles"]) == ("PLEINE", "VIDE", 10)


def test_surplus_is_never_promised_twice():
    missions = plan_missions([station("A", -10), station("B", -10), station("PLEINE", 12)], {})
    given = Counter()
    for m in missions:
        given[m["from_id"]] += m["vehicles"]
        assert m["vehicles"] <= TRUCK_CAPACITY
    assert given["PLEINE"] == 12


def test_delivery_never_exceeds_station_capacity():
    missions = plan_missions([station("VIDE", -400, capacity=8), station("P1", 20), station("P2", 20)], {})
    assert sum(m["vehicles"] for m in missions) == 8


def test_nearest_donor_is_used_first():
    rows = [station("VIDE", -8), station("LOIN", 10, lat=34.0), station("PRES", 10, lat=33.51)]
    assert plan_missions(rows, {})[0]["from_id"] == "PRES"


def test_hub_is_served_before_a_slightly_emptier_station():
    rows = [station("A", -10), station("HUB", -9, pr_ratio=1.6), station("PLEINE", 9)]
    assert plan_missions(rows, {})[0]["to_id"] == "HUB"


def test_balanced_stations_and_other_periods_are_ignored():
    assert plan_missions([station("A", -10), station("B", 2)], {}) == []
    assert plan_missions([station("A", -10), station("B", 10, period="soir")], {}) == []


def test_haversine_matches_casablanca_rabat():
    casa, rabat = {"lat": 33.5731, "lon": -7.5898}, {"lat": 34.0209, "lon": -6.8416}
    assert haversine_km(casa, rabat) == pytest.approx(85, abs=3)
