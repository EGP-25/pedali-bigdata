#!/usr/bin/env bash
# Rejoue les six parties dans l'ordre. Prérequis : cluster démarré et producteur actif.
# La sortie de chaque job est gardée dans preuves/logs/submit_<job>.log.
set -euo pipefail
export MSYS_NO_PATHCONV=1
cd "$(dirname "$0")/.."
LOGS=preuves/logs

in_master() { docker exec pedali-spark-master bash "/opt/pedali/scripts/$1" "${@:2}"; }
submit() { echo ">>> $*"; in_master submit.sh "$@" 2>&1 | tee "$LOGS/submit_${1%.py}.log"; }

submit 01_cluster.py
submit 02_rdd_batch.py
submit 03_sql_dataframes.py
submit 04_streaming.py --seconds 100
bash scripts/preuve_reprise.sh
submit 05b_gold_audit.py
docker exec pedali-spark-master bash /opt/pedali/scripts/submit.sh 04_streaming.py --bronze-catchup 2>&1 | tee "$LOGS/submit_04_bronze.log"
submit 06_graphframes.py
in_master compile_graphx.sh
in_master submit.sh --graphx 2>"$LOGS/submit_graphx.err" | tee "$LOGS/partie6_graphx.txt"
submit 06b_compare_graphs.py
submit 06c_visualize.py --city Marrakech
submit export_dashboard.py
bash scripts/preuve_lake.sh
