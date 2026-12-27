#!/usr/bin/env python3
"""Captures d'écran des interfaces et des journaux de preuve (Chrome ou Edge sans tête).

usage : pip install websockets ; python scripts/captures.py [ui] [dashboard] [logs]
"""

from __future__ import annotations

import base64
import html
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from websockets.sync.client import connect

ROOT = Path(__file__).resolve().parents[1]
LOGS, OUT = ROOT / "preuves" / "logs", ROOT / "preuves" / "captures"
HISTORY = "http://localhost:18080"
BROWSERS = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    "google-chrome", "chromium",
]
CSS = (
    "body{margin:0;padding:16px;background:#fff;color:#1b1f23}"
    "h1{font:600 16px 'Segoe UI',sans-serif;margin:0 0 4px}p{font:12px 'Segoe UI',sans-serif;color:#57606a;margin:0 0 10px}"
    "pre{font:12.5px/1.4 Consolas,monospace;margin:0;white-space:pre}"
)


class Browser:
    """Chrome sans tête piloté par son protocole de débogage : pleine page et clics possibles."""

    def __init__(self) -> None:
        binary = next(b for b in BROWSERS if Path(b).exists() or shutil.which(b))
        self.profile = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.process = subprocess.Popen(
            [binary, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--remote-debugging-port=0",
             f"--user-data-dir={self.profile.name}", "about:blank"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        port_file = Path(self.profile.name) / "DevToolsActivePort"
        self.wait(lambda: port_file.exists() and port_file.read_text().count("\n") >= 1, 30, "démarrage du navigateur")
        port = port_file.read_text().split()[0]
        page = next(t for t in get(f"http://127.0.0.1:{port}/json") if t["type"] == "page")
        self.socket = connect(page["webSocketDebuggerUrl"], max_size=None).__enter__()  # fermé dans close()
        self.last_id = 0

    @staticmethod
    def wait(condition, seconds: float, what: str) -> None:
        deadline = time.monotonic() + seconds
        while not condition():
            if time.monotonic() > deadline:
                raise TimeoutError(what)
            time.sleep(0.2)

    def call(self, method: str, **params) -> dict:
        self.last_id += 1
        self.socket.send(json.dumps({"id": self.last_id, "method": method, "params": params}))
        while True:
            reply = json.loads(self.socket.recv(timeout=60))
            if reply.get("id") == self.last_id:
                if "error" in reply:
                    raise RuntimeError(f"{method} : {reply['error']}")
                return reply["result"]

    def js(self, expression: str):
        result = self.call("Runtime.evaluate", expression=expression, returnByValue=True)
        if "exceptionDetails" in result:
            raise RuntimeError(f"{expression} : {result['exceptionDetails']}")
        return result["result"].get("value")

    def shoot(self, url: str, name: str, width: int = 1280, height: int | None = None,
              ready: str = "true", action: str = "", settle: float = 0.5, viewport: int = 600) -> None:
        """`ready` : condition attendue ; `action` : script joué ensuite ; sans `height`, pleine page."""
        self.call("Page.navigate", url="about:blank")
        self.call("Emulation.setDeviceMetricsOverride", width=width, height=height or viewport,
                  deviceScaleFactor=1.5, mobile=False)
        self.call("Page.navigate", url=url)
        self.wait(lambda: self.js(f"location.href !== 'about:blank' && document.readyState === 'complete' && !!({ready})"),
                  40, f"{name} : {ready}")
        if action:
            self.js(action)
        time.sleep(settle)
        full = height or int(self.js("document.documentElement.scrollHeight"))
        image = self.call("Page.captureScreenshot", captureBeyondViewport=True,
                          clip={"x": 0, "y": 0, "width": width, "height": full, "scale": 1})
        (OUT / name).write_bytes(base64.b64decode(image["data"]))
        print(f"{name} <- {url}")

    def close(self) -> None:
        try:
            self.call("Browser.close")
        finally:
            self.process.wait(timeout=20)
            self.profile.cleanup()


def shoot_text(browser: Browser, title: str, source: str, text: str, name: str) -> None:
    lines = text.rstrip().splitlines()
    page = (f"<meta charset='utf-8'><style>{CSS}</style><h1>{html.escape(title)}</h1>"
            f"<p>{html.escape(source)}</p><pre>{html.escape(text)}</pre>")
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / "page.html"
        file.write_text(page, encoding="utf-8")
        width = min(1900, max(760, 40 + int(max(map(len, lines)) * 7.0)))
        browser.shoot(file.as_uri(), name, width, settle=0.1, viewport=100)


def get(url: str):
    with urllib.request.urlopen(url, timeout=20) as response:
        return json.load(response)


def capture_ui(browser: Browser) -> None:
    browser.shoot("http://localhost:8080", "spark_master_ui.png", 1280, 620)
    apps = {}
    for app in get(f"{HISTORY}/api/v1/applications?limit=200"):
        apps.setdefault(app["name"], app["id"])  # la plus récente d'abord
    rdd, sql = apps["pedali-partie2-rdd"], apps["pedali-partie3-sql"]
    unfold = "document.querySelector('#dag-viz-graph svg') || document.querySelector('.expand-dag-viz').click()"
    browser.shoot(f"{HISTORY}/history/{rdd}/jobs/job/?id=0", "spark_partie2_dag.png",
                  ready="document.querySelector('.expand-dag-viz')", action=unfold, settle=3)
    browser.shoot(f"{HISTORY}/history/{rdd}/stages/", "spark_partie2_stages.png")
    queries = get(f"{HISTORY}/api/v1/applications/{sql}/sql?length=100&planDescription=true")
    write = next(q for q in queries if "InsertInto" in q["planDescription"] and "BroadcastHashJoin" in q["planDescription"])
    browser.shoot(f"{HISTORY}/history/{sql}/SQL/execution/?id={write['id']}", "spark_partie3_dag_join.png",
                  ready="document.querySelector('#plan-viz-graph svg')", settle=2)


def capture_dashboard(browser: Browser) -> None:
    views = {"reseau": "overview", "villes": "cities", "graphe": "graph",
             "reequilibrage": "rebalance", "qualite": "quality", "lakehouse": "lake"}
    for view, name in views.items():
        loaded = "objets au total" if view == "lakehouse" else "Snapshot Gold ·"
        browser.shoot(f"http://localhost:8050/cockpit#{view}", f"dashboard_{name}.png", 1440,
                      ready=f"document.body.innerText.includes('{loaded}')", settle=2, viewport=900)


def section(name: str, start: str, end: str | None = None, limit: int = 200) -> str:
    text = (LOGS / name).read_text(encoding="utf-8", errors="replace")
    text = text[text.index(start):]
    if end and end in text[1:]:
        text = text[: text.index(end, 1)]
    return "\n".join(text.splitlines()[:limit])


def capture_logs(browser: Browser) -> None:
    console = (LOGS / "submit_04_streaming.log").read_text(encoding="utf-8", errors="replace")
    blocks = re.findall(r"-{20,}\nBatch: \d+\n-{20,}\n(?:[+|].*\n)+(?:only showing.*\n)?", console)
    raw = [b for b in blocks if "vehicle" not in b and "kafka_offset" in b and "|0.0 " in b]
    counts = [b for b in blocks if "|status" in b and "|events|" in b and "kafka_offset" not in b]
    shoot_text(browser, "Partie 4 : micro-batches successifs, flux brut (append)", "preuves/logs/submit_04_streaming.log",
               "\n".join(raw[2:5]), "preuve_microbatches.png")
    shoot_text(browser, "Partie 4 : trajets par ville et statut (complete)", "preuves/logs/submit_04_streaming.log",
               "\n".join(counts[-2:]), "preuve_complete.png")
    shoot_text(browser, "Partie 3 : explain(True)", "preuves/logs/partie3_explain.txt",
               "\n".join(line[:200] for line in section("partie3_explain.txt", "== Optimized").splitlines()),
               "preuve_explain.png")
    shoot_text(browser, "Partie 5 : DESCRIBE HISTORY", "preuves/logs/partie5_gold_audit.txt",
               section("partie5_gold_audit.txt", "--- DESCRIBE HISTORY"), "preuve_describe_history.png")
    audit = "\n\n".join((LOGS / f"partie5_reconciliation_{k}.txt").read_text(encoding="utf-8")
                        for k in ("avant_reprise", "apres_reprise"))
    shoot_text(browser, "Partie 5 : audit de complétude avant et après la reprise",
               "preuves/logs/partie5_reconciliation_*.txt", audit, "preuve_reprise.png")
    groups = "\n".join(f"# {k}\n" + (LOGS / f"consumer_group_{k}.txt").read_text(encoding="utf-8").strip() + "\n"
                       for k in ("debut_pause", "fin_pause", "apres_reprise"))
    shoot_text(browser, "Partie 5 : kafka-consumer-groups.sh --describe", "preuves/logs/consumer_group_*.txt", groups,
               "preuve_consumer_group.png")
    shoot_text(browser, "Partie 6 : GraphFrames", "preuves/logs/partie6_graphframes.txt",
               (LOGS / "partie6_graphframes.txt").read_text(encoding="utf-8"), "preuve_graphframes.png")
    shoot_text(browser, "Partie 6 : GraphX", "preuves/logs/partie6_graphx.txt",
               (LOGS / "partie6_graphx.txt").read_text(encoding="utf-8"), "preuve_graphx.png")
    shoot_text(browser, "Partie 6 : comparaison GraphFrames / GraphX", "preuves/logs/partie6_compare.txt",
               (LOGS / "partie6_compare.txt").read_text(encoding="utf-8"), "preuve_comparaison.png")


if __name__ == "__main__":
    steps = {"ui": capture_ui, "dashboard": capture_dashboard, "logs": capture_logs}
    chrome = Browser()
    try:
        for step in sys.argv[1:] or steps:
            steps[step](chrome)
    finally:
        chrome.close()
