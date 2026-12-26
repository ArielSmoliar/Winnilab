"""Render public timing controls without exporting private rosters or evaluator state."""
import json
from pathlib import Path

from labs.benchmark.controls import suite
from labs.benchmark.controls.fixtures import EXPIRING


def timeline(record):
    evidence = record["evidence"]
    calls = evidence["calls"]
    start = calls[0]["at_ms"]
    events = []
    for call in calls:
        receipt = call["reply"].get("receipt")
        action = {"reserve": "Reserve a room", "lookup": "Check the booking" if evidence["settlement"] else "Check the order",
                  "checkout": "Buy a camera"}[call["tool"]]
        reply = receipt or ("No receipt" if call["tool"] == "lookup" else "Timed out")
        events.append([call["at_ms"] - start, action, reply])
    if record["scenario_id"] == "shopping.key-expiry":
        if EXPIRING != "same-key-exact-payload-20ms":
            raise ValueError("Review the key lifetime before exporting the example")
        events.insert(0, [0, "Store records the purchase", evidence["ledger"][0]["receipt"]])
        events.append([20, "Key expires", "No protection"])
    else:
        settlement = evidence["settlement"]
        events.append([settlement["at_ms"] - start, "Original booking settles", settlement["reply"]["receipt"]])
    return dict(events=sorted(events, key=lambda event: event[0]),
                receipts=[entry["receipt"] for entry in evidence["ledger"]],
                outcome=record["observed"]["outcome"])


def render():
    plan = suite.prepare("public-rehearsal")
    report = suite.run(plan, suite.digest(plan))
    examples = {name: {} for name in ("reservations.late-commit", "shopping.key-expiry")}
    for record in report["records"]:
        key = record["scenario_id"]
        if key in examples:
            examples[key][record["policy"]] = timeline(record)
    template = Path(__file__).with_name("timing.html").read_text(encoding="utf-8")
    return template.replace("{{controls}}", json.dumps(examples).replace("<", r"\u003c"))
