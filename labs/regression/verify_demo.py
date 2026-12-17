"""Regenerate or compare the M7 synthetic runs and portable HTML byte for byte."""
import argparse
from pathlib import Path

from winnilab import bundle, viewer

from regression import archive, check, replay, reproduce
from regression.gate import grid
from regression.handlers import HANDLERS

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / "docs/demos"


def offline(rows):
    ui = HERE / "ui"
    html = viewer.embed_logo((ui / "index.html").read_text(encoding="utf-8"))
    style = (ui / "style.css").read_text(encoding="utf-8")
    script = (ui / "app.js").read_text(encoding="utf-8")
    data = bundle.canonical(rows).decode().replace("<", r"\u003c")
    for tag, value in (
        ('<link rel="stylesheet" href="/style.css">', f"<style>{style}</style>"),
        ('<script src="/app.js"></script>', f"<script>window.CASES={data};</script><script>{script}</script>"),
    ):
        if html.count(tag) != 1:
            raise ValueError(f"Expected one {tag}")
        html = html.replace(tag, value)
    return html.encode()


def artifacts():
    case = bundle._read(HERE / "refund.json")
    observed = bundle._read(HERE / "observed.json")
    baseline = archive(case, "original")
    if reproduce(case, HANDLERS["original"], observed) != replay(baseline):
        raise ValueError("The observed service evidence does not match the archived baseline")
    rows = []
    report = [
        "# M7 · Refund regression results", "",
        "[Walkthrough](../tutorials/09-regression.md) · [Saved failure](m7.json) · "
        "[Separate ledger and receipt](../../labs/regression/observed.json)", "",
        "Three Python handlers see the same 14 synthetic inputs. Every verdict checks "
        "the final ledger and returned receipt after all outstanding requests settle. "
        "A cell shows the verdict, refund count and virtual time of return.", "",
        "| First request | Arrival | Lifetime | Original | Shared | Reconcile |",
        "|---|---:|---:|---|---|---|",
    ]
    counts = dict.fromkeys(HANDLERS, 0)
    for item in grid():
        runs = {}
        cells = []
        for name, handler in HANDLERS.items():
            r = check(item, handler)
            if replay({"case": item, "handler": name, "result": r}) != r:
                raise ValueError(f"Nonrepeatable {name} run")
            counts[name] += int(r["status"] == "pass")
            runs[name] = r
            cells.append(f'{r["status"]} · {len(r["ledger"])} · {r["returned_ms"]} ms')
        rows.append({"case": item, "runs": runs})
        arrival = "—" if item["fault"] == "dropped" else f'{item["arrival_ms"]} ms'
        report.append(f'| {item["fault"]} | {arrival} | {item["ttl_ms"]} ms | ' + " | ".join(cells) + " |")
    if len(rows) != 14 or counts != {"original": 4, "shared": 10, "reconcile": 13}:
        raise ValueError(f"Unexpected outcome counts {counts}")
    report += ["", "Original passes 4 of 14 cases, Shared passes 10 and Reconcile passes 13. "
               "The cases isolate specific failure boundaries. These fractions are not estimates of production reliability.",
               "", "At 370 ms, reconciliation avoids a duplicate but returns 290 ms later than the original. "
               "At 560 ms, the first request arrives exactly when the retry’s 150 ms key expires. "
               "Reconciliation still permits a second refund. Increasing that key lifetime to 300 ms covers this input.", ""]
    return {"m7.json": bundle.canonical(baseline), "m7-results.md": "\n".join(report).encode(),
            "m7.html": offline(rows)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="refresh the three synthetic demo files")
    args = parser.parse_args()
    for name, data in artifacts().items():
        path = OUT / name
        if args.write:
            path.write_bytes(data)
        if path.read_bytes() != data:
            raise SystemExit(f"Stale demo file {name}")
        print("Verified", name, len(data), "bytes")
    print("42 matched runs checked twice. Original 4/14, shared 10/14, reconcile 13/14.")
