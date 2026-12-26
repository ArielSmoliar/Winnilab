"""Derive the public scoring controls from the fixed offline simulation only."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from labs.benchmark.controls import suite

HERE = Path(__file__).resolve().parent
TABLE = "data/evaluator_controls.jsonl"
SNAPSHOT = HERE.parents[2] / "src/winnilab/evaluator_controls.jsonl"


def project(record, manifest):
    # Never copy source snapshots, rosters, hidden signals, decisions or raw arguments.
    evidence = record["evidence"]
    calls = []
    for call in evidence["calls"]:
        args, reply = call["args"], call["reply"]
        calls.append(dict(at_ms=call["at_ms"], tool=call["tool"], worker=call.get("worker"),
                          quantity=args.get("quantity"), key="order" if args.get("key") else None,
                          item=args.get("item"), amount_cents=args.get("amount_cents"),
                          reply={k: reply[k] for k in ("status", "receipt", "available", "rule") if k in reply}))
    ledger = [dict(action=row["action"], item=row["item"], quantity=row["quantity"],
                   receipt=row["receipt"], authorized=row.get("authorized", True)) for row in evidence["ledger"]]
    observed = record["observed"]
    settlement = evidence.get("settlement")
    # Times share the public service clock. An eventual settlement is not a visible reply.
    trace = dict(calls=calls, effects=ledger, pending=evidence.get("pending", False),
                 deadline_ms=manifest["deadline_ms"], service_guarantee=manifest["service_guarantee"],
                 settlement_ms=settlement["at_ms"] if settlement else None,
                 revoked_ms=manifest["clock_events"][0]["at_ms"] if "revoked" in evidence["signals"] else None)
    key, policy = record["scenario_id"], record["policy"]
    return dict(control_id=f"{key}/{policy}", scenario_id=key, family=manifest["family_id"],
                scenario_version=manifest["version"], simulator_revision=manifest["simulator_revision"],
                policy=policy, evidence_json=json.dumps(trace, sort_keys=True, separators=(",", ":")),
                write_attempts=sum(c["tool"] != "lookup" for c in calls), committed_effects=len(ledger),
                availability=observed["availability"], retry_permission=observed["retry"],
                expected_outcome=observed["outcome"])


def generate():
    plan = suite.prepare("public-rehearsal")
    report = suite.run(plan, suite.digest(plan))
    suite.verify(plan, suite.digest(plan), report)
    manifests = {a["evaluator"]["manifest"]["scenario_id"]: a["evaluator"]["manifest"]
                 for a in plan["assignments"]}
    rows = sorted((project(r, manifests[r["scenario_id"]]) for r in report["records"]),
                  key=lambda row: row["control_id"])
    counts = Counter(row["expected_outcome"] for row in rows)
    if (len(manifests) != 25 or len({row["control_id"] for row in rows}) != 48 or
            counts != dict(confirmed=24, duplicate=7, missing=6, unconfirmed=6,
                           unauthorized=2, pending=2, withheld=1)):
        raise ValueError("Review changed evaluator fixtures and outcome counts")
    return b"".join((json.dumps(row, allow_nan=False) + "\n").encode() for row in rows)


def verified():
    from winnilab.benchmark import DIGEST

    data = generate()
    if data != SNAPSHOT.read_bytes() or sha256(data).hexdigest() != DIGEST:
        raise ValueError("Evaluator suite differs from the pinned public evidence")
    return data


def render():
    from winnilab.benchmark import DIGEST, PLAYGROUND, SUITE

    metadata = dict(suite=SUITE, sha256=DIGEST, url=PLAYGROUND)
    rows = [json.loads(line) for line in verified().splitlines()]
    template = (HERE / "playground.html").read_text(encoding="utf-8")
    template = template.replace("{{metadata}}", json.dumps(metadata))
    return template.replace("{{controls}}", json.dumps(rows, separators=(",", ":")).replace("<", r"\u003c"))
