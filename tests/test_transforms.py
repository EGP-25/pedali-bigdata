"""Règles de qualité et découpages métier, exécutés par un vrai Spark local."""

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "jobs"))
pytest.importorskip("pyspark")

from pyspark.sql import Row, SparkSession  # noqa: E402
from pyspark.sql import functions as F  # noqa: E402

from common.schemas import STATION_SCHEMA  # noqa: E402
from common.transforms import enrich_and_qualify, parse_kafka, period, trip_band  # noqa: E402

NOW = datetime(2026, 12, 1, 12, 0)
VALID = {
    "trip_id": "T-1", "user_id": "U-1", "vehicle_id": "V-1", "vehicle_type": "BIKE", "start_station": "S-CAS-001",
    "end_station": "S-CAS-002", "city": "Casablanca", "status": "ENDED", "duration_s": 900, "distance_km": 3.0,
    "battery_pct": None, "price_mad": 8.0, "event_time": "2026-12-01T11:58:00Z",
}


@pytest.fixture(scope="module")
def spark():
    session = (
        SparkSession.builder.master("local[1]").appName("pedali-tests")
        .config("spark.sql.shuffle.partitions", "1").config("spark.ui.enabled", "false")
        .config("spark.eventLog.enabled", "false").config("spark.sql.session.timeZone", "UTC").getOrCreate()
    )
    yield session
    session.stop()


def test_quality_rules(spark):
    cases = {
        json.dumps(VALID): None,
        json.dumps(VALID)[:80]: "json_invalide",
        json.dumps({**VALID, "event_time": "hier"}): "horodatage_invalide",
        json.dumps({**VALID, "event_time": "2026-12-01T13:00:00Z"}): "horodatage_futur",
        json.dumps({**VALID, "status": "UNKNOWN"}): "statut_inconnu",
        json.dumps({**VALID, "vehicle_type": "CAR"}): "vehicule_inconnu",
        json.dumps({**VALID, "start_station": "S-XXX-999"}): "station_inconnue",
        json.dumps({**VALID, "price_mad": None}): "mesures_manquantes",
        json.dumps({**VALID, "status": "RESERVED", "price_mad": None}): None,
    }
    raw = spark.createDataFrame(
        [Row(value=bytearray(v, "utf-8"), partition=0, offset=i) for i, v in enumerate(cases)]
    ).withColumn("timestamp", F.lit(NOW.isoformat()).cast("timestamp"))
    station = ("S-CAS-001", "Gare", "Casablanca", "Centre", "gare", 20, 33.5, -7.6)
    stations = spark.createDataFrame([station], STATION_SCHEMA)
    rows = enrich_and_qualify(parse_kafka(raw), stations).orderBy("kafka_offset").collect()
    assert [r["reject_reason"] for r in rows] == list(cases.values())


def test_trip_band_boundaries(spark):
    df = spark.createDataFrame([(599,), (600,), (1800,), (1801,), (None,)], "d int")
    bands = [r[0] for r in df.select(trip_band(F.col("d"))).collect()]
    assert bands == ["court", "moyen", "moyen", "long", None]


def test_period_boundaries(spark):
    base = datetime(2026, 12, 1)
    hours = [5, 6, 9, 10, 16, 17, 20, 21]
    df = spark.createDataFrame([((base + timedelta(hours=h)).isoformat(),) for h in hours], "t string")
    periods = [r[0] for r in df.select(period(F.to_timestamp("t"))).collect()]
    assert periods == ["journee", "matin", "matin", "journee", "journee", "soir", "soir", "journee"]
