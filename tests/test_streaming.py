"""Arrêt du pipeline : rapide même quand les micro-batches s'enchaînent sans pause."""

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "jobs"))

from common.streaming import stop_gracefully  # noqa: E402


class FakeQuery:
    """Requête dont les micro-batches durent batch_s et se suivent sans pause."""

    def __init__(self, batch_s, busy=True):
        self.started, self.batch_s, self.busy = time.monotonic(), batch_s, busy
        self.isActive, self.stopped_at = True, None

    @property
    def status(self):
        return {"isTriggerActive": self.busy}

    @property
    def lastProgress(self):  # noqa: N802
        done = int((time.monotonic() - self.started) / self.batch_s)
        return {"batchId": done} if done else None

    def stop(self):
        self.isActive, self.stopped_at = False, time.monotonic() - self.started


def test_idle_query_stops_at_once():
    query = FakeQuery(batch_s=60, busy=False)
    stop_gracefully([query])
    assert query.stopped_at < 0.5


def test_back_to_back_batches_stop_after_the_current_one():
    queries = [FakeQuery(batch_s=0.5), FakeQuery(batch_s=1.0)]
    stop_gracefully(queries, timeout_s=10)
    for query in queries:
        assert query.batch_s <= query.stopped_at < query.batch_s + 0.45


def test_stuck_queries_share_one_timeout():
    queries = [FakeQuery(batch_s=60) for _ in range(3)]
    stop_gracefully(queries, timeout_s=1)
    assert all(1 <= query.stopped_at < 1.5 for query in queries)
