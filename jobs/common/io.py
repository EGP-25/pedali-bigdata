"""Helpers d'écriture des preuves et des métriques."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from common.config import LOGS, METRICS


def ensure_dirs() -> None:
    LOGS.mkdir(parents=True, exist_ok=True)
    METRICS.mkdir(parents=True, exist_ok=True)


def write_text(name: str, content: str) -> Path:
    ensure_dirs()
    path = LOGS / name
    path.write_text(content, encoding="utf-8")
    return path


def write_json(name: str, payload: Any) -> Path:
    ensure_dirs()
    path = METRICS / name
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    return path


def utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def df_to_records(df, limit: int = 200) -> list[dict]:
    return [row.asDict(recursive=True) for row in df.limit(limit).collect()]
