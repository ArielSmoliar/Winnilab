"""Prepare the saved baseline and two real day-eight forks for each world."""
from base64 import b64encode
from json import dumps
from pathlib import Path

from bring.world import PERSONAS, fork, run

ASSETS = Path(__file__).resolve().parent
ROOT = ASSETS.parents[2]
DEMO = ROOT / "docs/demos/m122.html"


def view(report):
    return {key: report[key] for key in ("metrics", "digest", "events")}


def prefix(report):
    return [e for e in report["events"] if e["day"] <= 8]


def build_data():
    worlds = {}
    for persona in ("maya", "leo", "nia"):
        for seed in (42, 73):
            for days in (30, 90):
                parent = run(persona=persona, seed=seed, days=days, policy="cached")
                family = {"cached": view(parent), "fresh": {}, "fork": {}}
                for policy in ("verify", "ask"):
                    report = fork(parent, 8, policy)
                    assert prefix(parent) == prefix(report)
                    family["fork"][policy] = view(report)
                    fresh = run(persona=persona, seed=seed, days=days, policy=policy)
                    family["fresh"][policy] = view(fresh)
                worlds[f"{persona}-{seed}-{days}"] = family
    return {"profiles": PERSONAS, "worlds": worlds}


def build(data):
    logo = (ROOT / "src/winnilab/viewer/winni.png").read_bytes()
    payload = dumps(data, sort_keys=True, separators=(",", ":")).replace("<", "\\u003c")
    html = (ASSETS / "index.html").read_text()
    return (html.replace("@LOGO@", "data:image/png;base64," + b64encode(logo).decode())
            .replace("@STYLE@", (ASSETS / "style.css").read_text())
            .replace("@JS@", (ASSETS / "app.js").read_text())
            .replace("@DATA@", payload))
