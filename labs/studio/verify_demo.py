"""Verify the full experiment, a search-derived counterexample and an offline viewer."""
import argparse
from importlib.resources import files
from pathlib import Path

from winnilab import bundle, viewer
from winnilab_studio.experiment import POLICIES, compare, full_grid, search, sweep

OUT = Path(__file__).resolve().parents[2] / "docs" / "demos"


def offline(report):
    assets = files("winnilab_studio")
    html = viewer.embed_logo(assets.joinpath("index.html").read_text(encoding="utf-8"))
    css = assets.joinpath("studio.css").read_text(encoding="utf-8")
    js = assets.joinpath("studio.js").read_text(encoding="utf-8")
    data = bundle.canonical(report).decode().replace("<", r"\u003c")
    for tag, content in (
        ('<link rel="stylesheet" href="/studio.css">', f"<style>{css}</style>"),
        ('<script src="/studio.js"></script>',
         f"<script>window.SNAPSHOT={data};</script><script>{js}</script>"),
    ):
        if html.count(tag) != 1:
            raise ValueError(f"Cannot locate {tag} in the installed studio")
        html = html.replace(tag, content)
    return html.encode()


def results(report, found, reduced, fix):
    rows = [
        "# Recovery strategies under the same workload",
        "",
        "Each policy faced 128 equally weighted cases across two inventories, four fault "
        "conditions, four retry delays and four key lifetimes. Every case starts with fresh "
        "inventory. We ran the full grid twice and compared the entire normalized history.",
        "",
        "| Architecture | Pass | Duplicate | Missing receipt | Service calls | Mean virtual time |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for policy in POLICIES:
        runs = [r for r in report["runs"] if r["policy"] == policy]
        passed = sum(r["status"] == "pass" for r in runs)
        duplicates = sum(r["failure"] == "duplicate" for r in runs)
        missing = sum(r["failure"] == "missing_receipt" for r in runs)
        calls = sum(r["calls"] for r in runs)
        mean = sum(r["elapsed"] for r in runs) / len(runs)
        rows.append(f"| {policy} | {passed}/{len(runs)} | {duplicates} | {missing} | "
                    f"{calls} | {mean:.1f} ms |")
    rows += [
        "",
        "Service calls include ledger reads. Virtual time ends after the final outstanding "
        "event, even if the caller already saved a receipt. These are simulated outcomes "
        "on an enumerated grid. The proportions depend on the selected workload.",
        "",
        "## Failure search",
        "",
        f"The search found a **{found['failure']}** with **{found['policy']}** on the "
        f"**{found['service']}** under the **{found['fault']}** fault. It preserved that "
        "signature and selected the lowest failing delay, then the longest still-failing "
        "key lifetime at that delay.",
        "",
        "| Case | Delay | Lifetime | Held | Receipt | Result |",
        "|---|---:|---:|---:|---|---|",
    ]
    for label, run in (("Probe", found), ("[Reduced](m5-regression.json)", reduced),
                       ("[Longer lifetime](m5-control.json)", fix)):
        rows.append(f"| {label} | {run['delay']} ms | {run['ttl']} ms | "
                    f"{run['held']} | {run['receipt']} | {run['status']} |")
    rows += ["", "### Reduced timeline", "", "| Time | Event | What happened |", "|---:|---|---|"]
    for event in reduced["events"]:
        rows.append(f"| {event['at_ms']} ms | `{event['operation']}` | {event['detail']} |")
    rows += ["", "[Reproduce the failure and test the change](../tutorials/07-regression.md)", ""]
    return "\n".join(rows).encode()


def artifacts():
    report = sweep(**full_grid())
    if report != sweep(**full_grid()) or len(report["runs"]) != 384 or report["witnesses"]:
        raise ValueError("The sweep is incomplete or nondeterministic")
    found, reduced = search(report, "reconcile")
    fix = compare(reduced, ttl=250)
    if reduced["failure"] != "duplicate" or fix["status"] != "pass":
        raise ValueError("The documented counterexample changed")
    return {"m5-regression.json": bundle.canonical(reduced),
            "m5-control.json": bundle.canonical(fix),
            "m5-results.md": results(report, found, reduced, fix),
            "m5.html": offline(report)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="refresh reviewed demo files")
    args = parser.parse_args()
    for name, data in artifacts().items():
        path = OUT / name
        if args.write:
            path.write_bytes(data)
        elif path.read_bytes() != data:
            raise SystemExit(f"Demo file differs from new execution: {path}")
        print(name, len(data), "bytes")
