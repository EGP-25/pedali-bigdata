"""Chemins du lake, topics et seuils métier : source unique de configuration."""

from __future__ import annotations

import os
from pathlib import Path

BUCKET = os.environ.get("LAKE_BUCKET", "lake")
LAKE = f"s3a://{BUCKET}"

BRONZE_STATIONS = f"{LAKE}/bronze/stations/stations.json"
BRONZE_HISTORY = f"{LAKE}/bronze/history/trips_history.jsonl"
BRONZE_RAW = f"{LAKE}/bronze/trips_raw"
SILVER_HISTORY = f"{LAKE}/silver/trips_history"
SILVER_CLEAN = f"{LAKE}/silver/trips_clean"
QUARANTINE = f"{LAKE}/silver/trips_quarantine"
GOLD_KPI = f"{LAKE}/gold/kpi_city_10min"
GOLD_RATES = f"{LAKE}/gold/kpi_rates_sliding"
GOLD_SESSIONS = f"{LAKE}/gold/user_sessions"
GOLD_GRAPH = f"{LAKE}/gold/graph_analysis"
GRAPH_EXCHANGE = f"{LAKE}/gold/graph_exchange"
CHECKPOINTS = f"{LAKE}/checkpoints"
SILVER_CHECKPOINT = f"{CHECKPOINTS}/p5_silver_clean"
QUARANTINE_CHECKPOINT = f"{CHECKPOINTS}/p5_quarantine"
DASHBOARD_KEY = "gold/dashboard/snapshot.json"

KAFKA_BOOTSTRAP = os.environ.get("KAFKA_BOOTSTRAP", "kafka:29092")
KAFKA_TOPIC = os.environ.get("KAFKA_TOPIC", "trips")
# Spark ne valide pas ses offsets dans Kafka : ce groupe les reflète pour le suivi du retard.
MONITOR_GROUP = "pedali-silver-monitor"
SPARK_MASTER = os.environ.get("SPARK_MASTER_URL", "spark://spark-master:7077")

PEDALI_HOME = Path(os.environ.get("PEDALI_HOME", "/opt/pedali"))
PREUVES = PEDALI_HOME / "preuves"
LOGS = PREUVES / "logs"
METRICS = PREUVES / "metrics"

WATERMARK = "10 minutes"
SESSION_GAP_MIN = 5
MAX_CLOCK_SKEW = "5 minutes"

DRAIN_STATION = "S-CAS-008"
LOOP_STATIONS = ["S-MAR-001", "S-MAR-002", "S-MAR-003"]

# Seuils de rééquilibrage, documentés dans le rapport
NET_RATIO = 0.35        # |solde net| / capacité à partir duquel une station est en déséquilibre
CORRIDOR_MIN_TRIPS = 10  # trajets sur l'horizon étudié
PAGERANK_HUB = 1.4      # PageRank rapporté à la moyenne de la ville
TRUCK_CAPACITY = 12     # véhicules par mission

# Même critère d'arrêt pour GraphFrames et GraphX : temps et scores comparables.
PAGERANK_TOL = 0.001
PAGERANK_RESET = 0.15
