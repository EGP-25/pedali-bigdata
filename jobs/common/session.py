"""Fabrique de SparkSession. La configuration du cluster vit dans spark-defaults.conf."""

from __future__ import annotations

import os

from pyspark.sql import SparkSession

from common.config import SPARK_MASTER


def build_spark(app_name: str, streaming: bool = False) -> SparkSession:
    builder = SparkSession.builder.appName(app_name).master(os.environ.get("SPARK_MASTER_URL", SPARK_MASTER))
    if streaming:
        builder = (
            # Un état par partition et par requête : 4 partitions suffisent pour 4 cœurs.
            builder.config("spark.sql.shuffle.partitions", "4")
            # L'audit de complétude rejoue l'historique des watermarks du checkpoint.
            .config("spark.sql.streaming.minBatchesToRetain", "1000")
            .config("spark.sql.adaptive.enabled", "false")
            # Un micro-batch vide avance le watermark de Gold au-delà de celui de Silver : Gold
            # fermerait une fenêtre pour laquelle Silver accepte encore des trajets.
            .config("spark.sql.streaming.noDataMicroBatches.enabled", "false")
        )
    spark = builder.getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    return spark
