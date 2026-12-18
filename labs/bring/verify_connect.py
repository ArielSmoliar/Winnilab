"""Rebuild the offline demo from real SDK runs and verify its exported configurations."""
import argparse
import json
from pathlib import Path

from bring.connect import run
from winnilab.viewer import embed_logo

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / "docs/demos"
ASSETS = HERE / "connect_demo"
DELAYS = (50, 100, 101, 150, 250)
CASES = ("normal", "before_commit", "lost_reply", "delayed_reply", "stale_read")


def configurations(base):
    yield "normal", dict(base, fault=None)
    for kind in CASES[1:]:
        operation = "lookup" if kind == "stale_read" else "reserve"
        for attempt in (1, 2):
            for delay in DELAYS if kind == "delayed_reply" else (150,):
                fault = dict(kind=kind, operation=operation, attempt=attempt)
                if kind == "delayed_reply":
                    fault["delay_ms"] = delay
                yield f"{kind}/{attempt}/{delay}", dict(base, fault=fault)


def collect():
    template = json.loads((HERE / "connect.json").read_text())
    grid = {}
    for sdk in ("adk", "openai", "anthropic"):
        runs = grid[sdk] = {}
        base = dict(template, agent=f"agents11.{sdk}_app:run")
        for case, config in configurations(base):
            fault = config["fault"] or {}
            pair = runs[case] = {}
            for policy in ("naive", "safe"):
                params = dict(config, kwargs={"policy": policy})
                trace = run(params)
                pair[policy] = dict(config=params, report=trace)
                missed = fault.get("attempt") == 2
                duplicate = not missed and policy == "naive" and (
                    fault.get("kind") in ("lost_reply", "stale_read")
                    or (fault.get("kind") == "delayed_reply" and fault["delay_ms"] > 100))
                expected = "inconclusive" if missed else "fail" if duplicate else "pass"
                fired = bool(fault) and not missed
                if (trace["verdict"] != expected or trace["fired"] != fired
                        or len(trace["ledger"]) != 1 + duplicate
                        or trace["result"]["receipt"] != ("R-2" if duplicate else "R-1")
                        or sum(e["kind"] == "fault" for e in trace["events"]) != int(fired)):
                    raise ValueError((sdk, case, policy, trace))
        if runs["lost_reply/1/150"]["naive"]["config"] != base:
            raise ValueError("Starter config changed")
    return grid


def build(data):
    html = embed_logo((ASSETS / "index.html").read_text())
    packed = json.dumps(data, separators=(",", ":"), sort_keys=True).replace("<", r"\u003c")
    for name, content in (("STYLE", (ASSETS / "style.css").read_text()),
                          ("SCRIPT", (ASSETS / "demo.js").read_text()), ("DATA", packed)):
        html = html.replace("{{" + name + "}}", content)
    sample = data["adk"]["lost_reply/1/150"]["naive"]["report"]
    return {"m11.html": html, "m11.json": json.dumps(sample, indent=2, sort_keys=True) + "\n"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    data = collect()
    for filename, body in build(data).items():
        path = OUT / filename
        if args.write:
            path.write_bytes(body.encode())
        elif path.read_bytes() != body.encode():
            raise SystemExit(f"Saved demo differs from recomputed {filename}")
    print("Verified 3 SDKs × 17 configurations × 2 application policies = 102 executions")
