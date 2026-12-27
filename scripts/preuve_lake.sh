#!/usr/bin/env bash
# Preuves de la partie 5 : contenu du lake (mc ls --recursive local/lake/) et offsets du checkpoint
# Silver autour de la reprise : dernier batch avant kill -9, batch suivant, dernier batch.
set -euo pipefail
export MSYS_NO_PATHCONV=1
cd "$(dirname "$0")/.."
docker exec pedali-minio sh -c '
  mc alias set local http://127.0.0.1:9000 "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" >/dev/null
  mc ls --recursive local/lake/' > preuves/logs/mc_ls_recursive.txt
wc -l preuves/logs/mc_ls_recursive.txt

last() { grep -m1 '"last_batch"' "preuves/metrics/partie5_reconciliation_$1.json" | tr -dc 0-9; }
before=$(last avant_reprise); after=$(last apres_reprise)
for batch in "$before" $((before + 1)) "$after"; do
  echo "# checkpoints/p5_silver_clean/offsets/$batch"
  docker exec pedali-minio mc cat "local/lake/checkpoints/p5_silver_clean/offsets/$batch" | tail -n 1
  echo
done | tee preuves/logs/checkpoint_offsets.txt
