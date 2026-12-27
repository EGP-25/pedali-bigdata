#!/usr/bin/env python3
"""Relit les tables Delta Gold en batch et affiche DESCRIBE HISTORY."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from pyspark.sql import functions as F

from common.config import GOLD_KPI, GOLD_RATES, GOLD_SESSIONS
from common.io import write_text
from common.session import build_spark


def main() -> None:
    spark = build_spark("pedali-partie5-gold-audit")
    blocks = ["=== Pedali · tables Delta Gold ==="]
    for path, order in ((GOLD_KPI, "window_start"), (GOLD_RATES, "window_start"), (GOLD_SESSIONS, "trips")):
        table = spark.read.format("delta").load(path)
        blocks.append(f"\n--- {path} : {table.count()} lignes")
        blocks.append(table.orderBy(F.col(order).desc())._jdf.showString(12, 0, False))
    history = spark.sql(f"DESCRIBE HISTORY delta.`{GOLD_KPI}`").select(
        "version", "timestamp", "operation",
        F.col("operationParameters.epochId").alias("epoch"),
        F.col("operationMetrics.numOutputRows").alias("rows"),
        "isolationLevel", "engineInfo",
    )
    blocks.append(f"--- DESCRIBE HISTORY {GOLD_KPI}")
    blocks.append(history._jdf.showString(30, 0, False))
    text = "\n".join(blocks)
    print(text, flush=True)
    write_text("partie5_gold_audit.txt", text)
    spark.stop()


if __name__ == "__main__":
    main()
