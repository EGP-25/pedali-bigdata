#!/usr/bin/env bash
# Soumet un job au cluster : submit.sh <job.py> [args...]  ou  submit.sh --graphx
set -euo pipefail
[ $# -gt 0 ] || { echo "usage: submit.sh <job.py> [args...] | --graphx" >&2; exit 2; }
APP=("/opt/pedali/jobs/$1")
[ "$1" = "--graphx" ] && APP=(--class ma.pedali.GraphXAnalysis /opt/pedali/jobs/scala/target/pedali-graphx-1.0.0.jar)
shift
exec /opt/spark/bin/spark-submit \
  --master "${SPARK_MASTER_URL:-spark://spark-master:7077}" \
  --deploy-mode client \
  --conf spark.driver.host=spark-master \
  --conf spark.driver.bindAddress=0.0.0.0 \
  --conf spark.driver.memory=1g \
  --conf spark.executor.memory=1g \
  "${APP[@]}" "$@"
