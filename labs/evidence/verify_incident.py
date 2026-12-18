"""Regenerate minimized reports and prove the observed duplicate is replayable."""
import argparse
from pathlib import Path

import regression
from regression.handlers import HANDLERS
from winnilab import bundle
from evidence_lab import extract, verify
from evidence_lab.incident import read, reconstruct
from evidence_lab.incident_cli import to_evidence

HERE = Path(__file__).resolve().parent
INPUT = HERE / "examples/incident"
OUTPUT = HERE.parents[1] / "docs/demos"


def artifacts():
    trace = read(INPUT / "trace.json")
    ledger = read(INPUT / "ledger.json")
    original, retry = ledger["commits"]
    single = dict(ledger, commits=[retry])
    cases = dict(duplicate=ledger, missing=None,
                 conflicting=dict(ledger, commits=[dict(original, amount_cents=2400), retry]),
                 partial=dict(single, complete=False), single=single)
    reports = {name: reconstruct(trace, record) for name, record in cases.items()}
    for key, report in reports.items():
        assert report["verdict"] == (key if key in ("single", "duplicate") else "inconclusive")
    handoff = verify(to_evidence(reports["duplicate"]))
    failing = extract(handoff, "reconcile")
    assert regression.replay(failing)["status"] == "fail"
    fixes = []
    for deadline in (399, 400, 401):
        result = regression.check(failing["case"] | {"deadline_ms": deadline}, HANDLERS["reconcile"])
        credits = result["ledger"]
        fixes.append(dict(deadline_ms=deadline, passed=result["status"] == "pass",
                          credits=len(credits), total_cents=sum(c["amount_cents"] for c in credits)))
    assert [f["passed"] for f in fixes] == [False, False, True]
    return {"m13.json": reports, "m13-handoff.json": handoff,
            "m13-incident.json": reports["duplicate"], "m13-fixes.json": fixes}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    write = parser.parse_args().write
    for name, data in artifacts().items():
        path = OUTPUT / name
        payload = bundle.canonical(data)
        if write:
            path.write_bytes(payload)
        elif path.read_bytes() != payload:
            raise SystemExit(f"Review changed incident evidence in {name}")
        print(f"Verified {name}")
