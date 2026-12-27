#!/usr/bin/env bash
# Preuve de reprise (partie 5), à lancer depuis l'hôte. Le producteur doit tourner.
#   1. pipeline en marche, puis driver tué par kill -9 en plein travail ;
#   2. audit, puis 2 minutes d'événements sans Spark ;
#   3. redémarrage, arrêt propre, puis audit : chaque message doit être justifié.
# Les étapes attendent des micro-batches Gold, pas une durée : le résultat ne
# dépend pas de la vitesse de la machine.
set -euo pipefail
export MSYS_NO_PATHCONV=1
cd "$(dirname "$0")/.."
LOGS=preuves/logs
PROGRESS=preuves/metrics/partie5_progress.jsonl
PAUSE_S="${PAUSE_S:-120}"
GOLD_BATCHES="${GOLD_BATCHES:-4}"
touch "$PROGRESS"

submit() { docker exec pedali-spark-master bash /opt/pedali/scripts/submit.sh "$@"; }
in_master() { docker exec pedali-spark-master "$@"; }
groups() {
  docker exec pedali-kafka /opt/kafka/bin/kafka-consumer-groups.sh \
    --bootstrap-server kafka:29092 --timeout 60000 --describe --group pedali-silver-monitor 2>/dev/null |
    grep -E 'LAG|trips'  # échoue si l'outil n'a renvoyé aucun offset
}
gold_batches() { grep -c '"name": "p5_gold_tumbling"' "$PROGRESS" || true; }

# Démarre le pipeline et rend la main après GOLD_BATCHES micro-batches Gold.
start_pipeline() {
  local target=$(( $(gold_batches) + GOLD_BATCHES )) deadline=$(( SECONDS + 1200 ))
  submit 05_pipeline.py > "$1" 2>&1 &
  driver=$!
  while [ "$(gold_batches)" -lt "$target" ]; do
    kill -0 "$driver" 2>/dev/null || { echo "pipeline arrêté prématurément, voir $1" >&2; exit 1; }
    [ "$SECONDS" -lt "$deadline" ] || { echo "délai dépassé, voir $1" >&2; exit 1; }
    sleep 1
  done
}

echo "[1/5] pipeline démarré, puis kill -9 du driver"
start_pipeline "$LOGS/partie5_run1.log"
in_master pkill -9 -f 'SparkSubmit.*05_pipeline.py'
wait "$driver" || true

echo "[2/5] audit après le crash"
submit 05c_reconcile.py --label avant_reprise 2>"$LOGS/partie5_audit1.err"

echo "[3/5] producteur seul pendant ${PAUSE_S} s"
groups | tee "$LOGS/consumer_group_debut_pause.txt"
sleep "$PAUSE_S"
groups | tee "$LOGS/consumer_group_fin_pause.txt"

echo "[4/5] redémarrage, puis arrêt propre (SIGTERM)"
start_pipeline "$LOGS/partie5_run2.log"
in_master pkill -TERM -f 'python3 /opt/pedali/jobs/05_pipeline.py'
wait "$driver"
groups | tee "$LOGS/consumer_group_apres_reprise.txt"

echo "[5/5] audit après la reprise"
submit 05c_reconcile.py --label apres_reprise 2>"$LOGS/partie5_audit2.err"
