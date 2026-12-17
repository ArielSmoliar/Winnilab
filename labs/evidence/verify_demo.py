"""Regenerate or compare the M8 evidence and portable HTML byte for byte."""
import argparse
from pathlib import Path

from winnilab import bundle, viewer

from regression import replay
from evidence_lab import build, verify, extract, read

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
        ('<script src="/app.js"></script>', f"<script>window.SAMPLE={data};</script><script>{script}</script>"),
    ):
        if html.count(tag) != 1:
            raise ValueError(f"Expected one {tag}")
        html = html.replace(tag, value)
    return html.encode()


def artifacts():
    caller = read(HERE / "examples/caller.json")
    ledger = read(HERE / "examples/ledger.json")
    settings = {"ttl_ms": 150, "deadline_ms": 400}
    saved = verify(build(caller, ledger, settings))
    boundary = extract(saved, "reconcile")
    if (boundary["case"]["arrival_ms"] != 560 or replay(boundary)["status"] != "fail"
            or replay(extract(saved, "reconcile", 559))["status"] != "pass"):
        raise ValueError("Expiry boundary changed")

    lines = [
        "# M8 · Which fixes cover this refund window?", "",
        "[Tutorial 10](../tutorials/10-evidence.md) · [Handoff](m8.json) · "
        "[Replay at 560 ms](m8-boundary.json)", "",
        "The fictional caller and service records allow 241 original arrival times, "
        "350 through 590 ms. Original and Shared both fail all 241 at the default "
        "settings. Here is how Reconcile changes when we vary one assumption.", "",
        "| Deadline | Key lifetime | Pass | Fail | Failing arrivals | Latest return |",
        "|---:|---:|---:|---:|---:|---:|",
    ]
    for deadline, ttl, failures in [(400, 150, 31), (430, 150, 1), (431, 150, 0),
                                    (450, 150, 0), (400, 180, 1), (400, 181, 0)]:
        data = build(caller, ledger, {"deadline_ms": deadline, "ttl_ms": ttl})
        row = data["report"]["strategies"]["reconcile"]
        if row["failed"] != failures or row["passed"] != 241 - failures:
            raise ValueError(f"Unexpected result at {deadline} ms with lifetime {ttl} ms")
        bands = ", ".join(f"{lo}–{hi} ms" if lo != hi else f"{lo} ms"
                          for lo, hi in row["failure_ranges"]) or "—"
        lines.append(f'| {deadline} ms | {ttl} ms | {row["passed"]} | {failures} | '
                     f'{bands} | {row["max_return_ms"]} ms |')
    lines += ["", "A key stops protecting the refund at the instant it expires. "
              "With a retry posting at 410 ms, the key must remain valid **through** 590 ms. "
              "Extending retention to 181 ms covers this interval without adding caller delay. "
              "It requires control over the service’s key lifetime.", "",
              "Counts describe possible timings under fixed assumptions. No distribution of "
              "arrivals or production failure rate is inferred. The records do not identify "
              "the actual arrival time.", ""]
    return {"m8.json": bundle.canonical(saved), "m8-boundary.json": bundle.canonical(boundary),
            "m8-results.md": "\n".join(lines).encode(),
            "m8.html": offline(dict(caller=caller, ledger=ledger, settings=settings))}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="refresh synthetic demo files")
    args = parser.parse_args()
    for name, data in artifacts().items():
        path = OUT / name
        if args.write:
            path.write_bytes(data)
        if path.read_bytes() != data:
            raise SystemExit(f"Stale demo file {name}")
        print("Verified", name, len(data), "bytes")
