"""API du tableau de bord d'exploitation Pedali.ma."""

from __future__ import annotations

import json
import os
import time
from collections import Counter
from pathlib import Path
from threading import Lock

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

BUCKET = os.environ.get("MINIO_BUCKET", "lake")
SNAPSHOT_KEY = "gold/dashboard/snapshot.json"
LAYERS = ("bronze", "silver", "gold", "checkpoints")
DIST = Path(__file__).resolve().parent / "dist"
LISTING_TTL_S = 15

s3 = boto3.client(
    "s3",
    endpoint_url=f"http://{os.environ.get('MINIO_ENDPOINT', 'minio:9000')}",
    aws_access_key_id=os.environ["MINIO_ACCESS_KEY"],
    aws_secret_access_key=os.environ["MINIO_SECRET_KEY"],
    region_name="us-east-1",
    config=Config(connect_timeout=3, read_timeout=10, retries={"max_attempts": 2}),
)
app = FastAPI(title="Pedali Ops", version="3.0.0")
_listing: tuple[float, list[dict]] = (0.0, [])
_lock = Lock()


def list_lake() -> list[dict]:
    """Inventaire du bucket, gardé quelques secondes : plusieurs milliers d'objets à parcourir."""
    global _listing
    with _lock:
        if time.monotonic() - _listing[0] > LISTING_TTL_S or not _listing[1]:
            pages = s3.get_paginator("list_objects_v2").paginate(Bucket=BUCKET)
            _listing = (time.monotonic(), [obj for page in pages for obj in page.get("Contents", [])])
        return _listing[1]


@app.get("/api/health")
def health():
    try:
        s3.head_bucket(Bucket=BUCKET)
    except (ClientError, BotoCoreError) as exc:
        raise HTTPException(503, "stockage objet injoignable") from exc
    return {"status": "ok", "bucket": BUCKET}


@app.get("/api/snapshot")
def snapshot():
    try:
        return json.loads(s3.get_object(Bucket=BUCKET, Key=SNAPSHOT_KEY)["Body"].read())
    except s3.exceptions.NoSuchKey as exc:
        raise HTTPException(404, "aucun instantané : lancer export_dashboard.py") from exc
    except (ClientError, BotoCoreError) as exc:
        raise HTTPException(503, "stockage objet injoignable") from exc


@app.get("/api/lake")
def lake():
    try:
        objects = list_lake()
    except (ClientError, BotoCoreError) as exc:
        raise HTTPException(503, "stockage objet injoignable") from exc
    counts, sizes = Counter(), Counter()
    tables: dict[str, dict] = {}
    for obj in objects:
        parts = obj["Key"].split("/")
        counts[parts[0]] += 1
        sizes[parts[0]] += obj["Size"]
        if len(parts) > 2:
            table = tables.setdefault("/".join(parts[:2]), {"objects": 0, "bytes": 0})
            table["objects"] += 1
            table["bytes"] += obj["Size"]
    return {
        "objects": len(objects),
        "layers": {name: {"objects": counts[name], "bytes": sizes[name]} for name in LAYERS},
        "tables": [{"path": path, **stats} for path, stats in sorted(tables.items())],
    }


app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")


@app.get("/")
@app.get("/cockpit")
@app.get("/cockpit/")
@app.get("/demo")
@app.get("/demo/")
@app.get("/connexion")
@app.get("/connexion/")
def index():
    return FileResponse(DIST / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/favicon.svg")
def favicon():
    return FileResponse(DIST / "favicon.svg", media_type="image/svg+xml")
