#!/usr/bin/env python3
"""Partie 1 — connexion au cluster standalone et identité de la session."""

from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common.io import write_json, write_text
from common.session import build_spark

WORKERS = 2


def main() -> None:
    spark = build_spark("pedali-partie1-cluster")
    sc = spark.sparkContext
    # defaultParallelism suit les cœurs enregistrés : le lire trop tôt donne le minimum (2).
    deadline = time.monotonic() + 60
    executors = 0
    while executors < WORKERS and time.monotonic() < deadline:
        time.sleep(0.5)
        executors = sc._jsc.sc().getExecutorMemoryStatus().size() - 1  # sans le driver
    if executors < WORKERS:
        raise RuntimeError(f"{executors} executor(s) sur {WORKERS} : vérifier les Workers")
    info = {
        "spark_version": spark.version,
        "master": sc.master,
        "app_name": sc.appName,
        "app_id": sc.applicationId,
        "executors": executors,
        "default_parallelism": sc.defaultParallelism,
        "driver_host": sc.getConf().get("spark.driver.host", ""),
        "ui": sc.uiWebUrl,
    }
    lines = [
        "=== Pedali · Partie 1 · Cluster Spark ===",
        f"version              : {info['spark_version']}",
        f"master               : {info['master']}",
        f"appName              : {info['app_name']}",
        f"applicationId        : {info['app_id']}",
        f"executors            : {info['executors']}",
        f"defaultParallelism   : {info['default_parallelism']}",
        f"Spark UI             : {info['ui']}",
        "",
        "Rôles dans ce déploiement :",
        "- Driver        : processus qui construit le DAG et pilote l'application (spark-submit).",
        "- Executors     : JVM sur les Workers, exécutent les tâches et stockent les partitions.",
        "- Cluster Mgr   : Spark Standalone Master (spark://spark-master:7077).",
        "- SparkContext  : point d'entrée bas niveau, crée les RDD et négocie les ressources.",
    ]
    text = "\n".join(lines)
    print(text, flush=True)
    write_text("partie1_cluster.txt", text)
    write_json("partie1_cluster.json", info)
    spark.stop()


if __name__ == "__main__":
    main()
