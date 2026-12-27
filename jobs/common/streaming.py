"""Exploitation des requêtes streaming : suivi, arrêt propre, lecture des checkpoints."""

from __future__ import annotations

import json
import time

from pyspark.sql import SparkSession
from pyspark.sql.streaming import StreamingQueryListener

from common.config import KAFKA_BOOTSTRAP, METRICS, MONITOR_GROUP
from common.io import ensure_dirs


class ProgressRecorder(StreamingQueryListener):
    """Journalise chaque micro-batch et reflète les offsets Silver dans un consumer group.

    Spark reste seul maître de la reprise (checkpoint). Le groupe ne sert qu'à
    lire le retard avec kafka-consumer-groups.sh --describe.
    """

    def __init__(self, spark: SparkSession, file_name: str, offsets_query: str | None = None):
        super().__init__()
        ensure_dirs()
        self.path = METRICS / file_name
        self.offsets_query = offsets_query
        self.jvm = spark._jvm
        self.admin = None

    def onQueryStarted(self, event) -> None:
        pass

    def onQueryIdle(self, event) -> None:
        pass

    def onQueryTerminated(self, event) -> None:
        pass

    def onQueryProgress(self, event) -> None:
        progress = json.loads(event.progress.json)
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(progress, ensure_ascii=False) + "\n")
        if progress["name"] == self.offsets_query:
            try:
                self._mirror_offsets(progress["sources"][0]["endOffset"])
            except Exception as exc:  # le suivi ne doit jamais arrêter le pipeline
                print(f"suivi des offsets indisponible : {exc}", flush=True)

    def _mirror_offsets(self, end_offset: dict) -> None:
        kafka = self.jvm.org.apache.kafka
        if self.admin is None:
            props = self.jvm.java.util.Properties()
            props.setProperty("bootstrap.servers", KAFKA_BOOTSTRAP)
            self.admin = kafka.clients.admin.AdminClient.create(props)
        offsets = self.jvm.java.util.HashMap()
        for topic, partitions in end_offset.items():
            for partition, offset in partitions.items():
                position = self.jvm.java.lang.Long.valueOf(offset)
                offsets.put(
                    kafka.common.TopicPartition(topic, int(partition)),
                    kafka.clients.consumer.OffsetAndMetadata(position),
                )
        self.admin.alterConsumerGroupOffsets(MONITOR_GROUP, offsets)


def stop_gracefully(queries: list, timeout_s: int = 120) -> None:
    """Arrête chaque requête dès que son micro-batch en cours est validé.

    Sur une machine chargée, les micro-batches s'enchaînent sans pause : attendre une
    requête inactive peut durer indéfiniment. Un nouveau batchId dans lastProgress suffit,
    car il est publié après le commit ; le batch suivant, à peine commencé, sera rejoué.
    """

    def last_batch(query) -> int | None:
        progress = query.lastProgress
        return progress["batchId"] if progress else None

    pending = [(query, last_batch(query)) for query in queries]
    deadline = time.monotonic() + timeout_s
    while pending:
        waiting = []
        for query, seen in pending:
            busy = query.isActive and query.status["isTriggerActive"] and last_batch(query) == seen
            if busy and time.monotonic() < deadline:
                waiting.append((query, seen))
            else:
                query.stop()
        pending = waiting
        if pending:
            time.sleep(0.1)


def raise_on_failure(queries: list) -> None:
    for query in queries:
        if query.exception() is not None:
            raise RuntimeError(f"requête {query.name} en échec") from query.exception()


def committed_batches(spark: SparkSession, checkpoint: str) -> list[dict]:
    """Batches validés d'un checkpoint : identifiant, watermark et offsets Kafka de fin."""
    sc = spark.sparkContext

    def by_batch(folder: str) -> dict[int, str]:
        files = sc.wholeTextFiles(f"{checkpoint}/{folder}/[0-9]*", 4).collect()
        return {int(path.rsplit("/", 1)[1]): body for path, body in files}

    offsets, commits = by_batch("offsets"), by_batch("commits")
    batches = []
    for batch_id in sorted(set(offsets) & set(commits)):
        _, metadata, position = offsets[batch_id].strip().split("\n")[:3]
        batches.append(
            {
                "batch_id": batch_id,
                "watermark_ms": json.loads(metadata)["batchWatermarkMs"],
                "offsets": json.loads(position),
            }
        )
    return batches
