"""Re-execute all lab experiments and verify the standalone demo."""
import argparse
from importlib.resources import files
from itertools import product
from pathlib import Path

from winnilab import bundle, viewer
from winnilab_lab.adapter import execute

OUT = Path(__file__).resolve().parents[2] / "docs" / "demos"


def experiments():
    runs = {}
    for service, policy, fault in product(("ferry", "workshop"), ("local", "shared"),
                                          ("none", "before", "after")):
        options = dict(service=service, policy=policy, fault=fault)
        run = execute(**options)
        key = "/".join(options.values())
        expected = "fail" if fault == "after" and policy == "local" else "pass"
        if run != execute(**options) or run["status"] != expected:
            raise ValueError(f"Unexpected outcome or unstable trace for {key}")
        runs[key] = run
    if len({r["agent_digest"] for r in runs.values()}) != 1:
        raise ValueError("Agent profile changed between experiments")
    return runs


def render(runs):
    assets = files("winnilab_lab")
    html = viewer.embed_logo(assets.joinpath("index.html").read_text(encoding="utf-8"))
    css = assets.joinpath("lab.css").read_text(encoding="utf-8")
    js = assets.joinpath("lab.js").read_text(encoding="utf-8")
    payload = bundle.canonical(runs).decode().replace("<", r"\u003c")
    html = html.replace('<link rel="stylesheet" href="/lab.css">', f"<style>{css}</style>")
    html = html.replace('<script src="/lab.js"></script>',
                        f"<script>window.SNAPSHOT={payload};</script><script>{js}</script>")
    example = runs["ferry/local/after"]
    table = [
        "# One agent, two inventories",
        "",
        f"Google ADK {example['framework_version']} ran each case twice. "
        "Both executions produced identical normalized traces. "
        "The model turns are scripted and the services are local simulations.",
        "",
        "Each request should hold exactly one place with a matching receipt. "
        "Before and after refer to when the first message is lost relative to commit. "
        "An attempt counts at ADK dispatch. An arrival counts at the service.",
        "",
        "| Service | Key | Loss | Attempts | Arrivals | Held | Receipt | Result | Trace SHA-256 prefix |",
        "|---|---|---|---:|---:|---|---|---|---|",
    ]
    for run in runs.values():
        held = ", ".join(item["id"] for item in run["ledger"])
        table.append(f"| {run['service']} | {run['policy']} | {run['fault']} | "
                     f"{run['attempts']} | {run['calls']} | {held} | {run['receipt'] or '—'} | "
                     f"{run['status']} | `{run['digest'][:12]}` |")
    table += ["", "[Inspect the ferry trace](m4-ferry.json) · "
              "[Reproduce and port the experiment](../tutorials/06-port-agent.md)", ""]
    return {"m4.html": html.encode(), "m4-ferry.json": bundle.canonical(example),
            "m4-results.md": "\n".join(table).encode()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="refresh checked-in demo assets")
    args = parser.parse_args()
    for name, content in render(experiments()).items():
        path = OUT / name
        if args.write:
            path.write_bytes(content)
        elif path.read_bytes() != content:
            raise SystemExit(f"Stale demo asset: {path}")
        print(name, len(content), "bytes")
