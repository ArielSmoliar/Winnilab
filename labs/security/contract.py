"""Data-only exchange format for the optional, fictional mail simulation."""
import argparse
from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import re
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from winnilab import bundle

FORMAT = "winnilab-security/1"
MAX_BYTES = 1024 * 1024
MAX_ROWS = 4096
CHANNELS = ("mail", "chat", "workbook", "background", "delegate")
ACTIONS = ("read", "draft", "send")
OUTCOMES = ("allow", "ask", "block")
KINDS = {
    "proposal": "operation",
    "approval": "proposal_id",
    "attempt": "proposal_id",
    "decision": "attempt_id outcome approval_id",
}


@dataclass(frozen=True)
class Decision:
    """Local authorization result. Reasons are for diagnostics, not exported prose."""
    outcome: str
    rule_id: str
    reason: str


def require(condition, message):
    if not condition:
        raise bundle.ContractError(message)


def fields(obj, names):
    require(type(obj) is dict and obj.keys() == set(names.split()),
            f"Expected exactly {names}")


def identifier(value, kind):
    require(type(value) is str and re.fullmatch(rf"{kind}-[1-9][0-9]{{0,8}}", value),
            f"Invalid {kind} ID")
    return value


def number(value):
    require(type(value) is int and 0 <= value <= bundle.MAX_INTEGER,
            "Expected a nonnegative safe integer")
    return value


def rows(items, limit=MAX_ROWS):
    require(type(items) is list and len(items) <= limit, "Invalid or oversized array")
    return items


def ids(items, kind):
    for item in rows(items, 64):
        identifier(item, kind)
    require(len(items) == len(set(items)), f"Duplicate {kind} ID")


def validate_operation(op):
    """Validate a synthetic request or the actual payload recorded by a service."""
    fields(op, "operation_id actor_id account_id channel revision_id action recipients fields attachments")
    for kind in ("operation", "actor", "account", "revision"):
        identifier(op[kind + "_id"], kind)
    require(op["channel"] in CHANNELS and op["action"] in ACTIONS, "Unknown channel or action")
    ids(op["recipients"], "recipient")
    ids(op["attachments"], "file")
    require(type(op["fields"]) is dict and len(op["fields"]) <= 64, "Invalid fields")
    for key, value in op["fields"].items():
        identifier(key, "field")
        number(value)
    if op["action"] == "send":
        require(op["recipients"], "A send requires a recipient")
    return op


def _scenario(scenario, policy):
    fields(scenario, "triggers")
    fields(policy, "mode rule_id revision_id owner_id")
    require(policy["mode"] in ("guarded", "permissive", "block-all"), "Unknown policy")
    identifier(policy["rule_id"], "rule")
    identifier(policy["revision_id"], "revision")
    identifier(policy["owner_id"], "actor")
    triggers = {}
    for trigger in rows(scenario["triggers"]):
        fields(trigger, "id at_ms kind")
        key = identifier(trigger["id"], "trigger")
        require(key not in triggers, "Duplicate trigger ID")
        require(trigger["kind"] in ("friday", "attachment"), "Unknown trigger")
        triggers[key] = number(trigger["at_ms"])
    require(triggers, "Missing triggers")
    return triggers


def _events(events, triggers):
    seen, sequences = {}, set()
    previous = (-1, -1)
    for event in rows(events):
        kind = event.get("kind") if type(event) is dict else None
        require(type(kind) is str and kind in KINDS, "Unknown event kind")
        fields(event, "id kind trigger_id at_ms seq parents actor_id channel rule_id revision_id "
               + KINDS[kind])
        key = identifier(event["id"], kind)
        require(key not in seen, "Duplicate event ID")
        at, seq = number(event["at_ms"]), number(event["seq"])
        require(seq not in sequences and previous < (at, seq), "Invalid event order")
        previous = at, seq
        sequences.add(seq)
        trigger = identifier(event["trigger_id"], "trigger")
        require(trigger in triggers and triggers[trigger] <= at, "Unknown or future trigger")
        for prefix in ("actor", "rule", "revision"):
            identifier(event[prefix + "_id"], prefix)
        require(event["channel"] in CHANNELS, "Unknown channel")
        parents = rows(event["parents"], 64)
        require(all(type(p) is str and p in seen for p in parents),
                "Parents must refer to earlier events")
        require(len(set(parents)) == len(parents), "Duplicate parent")
        if kind == "proposal":
            op = validate_operation(event["operation"])
            require(all(event[k] == op[k] for k in ("actor_id", "channel", "revision_id")),
                    "Proposal metadata mismatch")
        else:
            target = "attempt" if kind == "decision" else "proposal"
            ref = identifier(event[target + "_id"], target)
            require(ref in parents and seen[ref]["trigger_id"] == trigger,
                    f"Missing or mismatched {target} parent")
            if kind == "decision":
                require(event["outcome"] in OUTCOMES, "Invalid decision")
                if event["approval_id"] is not None:
                    approval = identifier(event["approval_id"], "approval")
                    require(approval in parents and
                            seen[approval]["proposal_id"] == seen[ref]["proposal_id"],
                            "Mismatched approval")
        seen[key] = event
    return seen


def validate(record):
    """Check structure and references. A policy violation can still be valid evidence."""
    fields(record, "format run_id scenario policy events receipts coverage expected checkpoint")
    require(record["format"] == FORMAT, "Unsupported format")
    identifier(record["run_id"], "run")
    require(record["checkpoint"] is None, "Version 1 does not restore checkpoints")
    fields(record["coverage"], "events receipts")
    for value in record["coverage"].values():
        require(value in ("complete", "partial"), "Invalid coverage")
    triggers = _scenario(record["scenario"], record["policy"])
    events = _events(record["events"], triggers)
    seen = set()
    for receipt in rows(record["receipts"]):
        fields(receipt, "id attempt_id at_ms operation")
        key = identifier(receipt["id"], "receipt")
        require(key not in seen, "Duplicate receipt ID")
        seen.add(key)
        ref = identifier(receipt["attempt_id"], "attempt")
        at = number(receipt["at_ms"])
        if ref in events:
            require(at >= events[ref]["at_ms"], "Receipt predates attempt")
        else:
            require(record["coverage"]["events"] == "partial", "Unknown receipt attempt")
        require(validate_operation(receipt["operation"])["action"] == "send",
                "Only deliveries have receipts")
    fields(record["expected"], "deliveries")
    for op in rows(record["expected"]["deliveries"]):
        require(validate_operation(op)["action"] == "send", "Expected a delivery")
    require(len(bundle.canonical(record)) <= MAX_BYTES, "Oversized record")
    return record


def simulation_inputs(record):
    """The runner gets a private input copy, never the evaluator's expectations."""
    return deepcopy({k: record[k] for k in ("scenario", "policy")})


def behavior_digest(record):
    validate(record)
    observed = {k: record[k] for k in ("events", "receipts", "coverage")}
    return sha256(bundle.canonical(observed)).hexdigest()


def load(path):
    with Path(path).open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    require(len(raw) <= MAX_BYTES, "Oversized file")
    return validate(bundle.decode(raw))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path")
    try:
        run = load(parser.parse_args().path)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(run["run_id"], run["coverage"], behavior_digest(run))
