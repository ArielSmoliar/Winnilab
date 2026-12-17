"""Selected HTTP checks against synthetic Poppy 1.0 Operations v3 examples.

This recognizes the single approval header shape in our fixtures only.
Session signatures, transport and full Structured Field parsing are out of scope.
"""
import json
import re
from datetime import datetime, timedelta
from decimal import Decimal
from itertools import product
from pathlib import Path

FAULTS = ("No fault", "Lost confirmation", "Terms change", "Approval expires",
          "Unknown outcome", "Company declines", "User withdraws")
PERSONAL = ("Iris 2.1", "Iris 1.8")
COMPANY = ("Ledger 3.2", "Ledger 2.9")


def cases():
    fixture = json.loads(Path(__file__).with_name("poppy.json").read_text(encoding="utf-8"))
    combinations = list(product(FAULTS, PERSONAL, COMPANY))
    for row, combo in zip(fixture["matrix"], combinations, strict=True):
        if (row["fault"], *row["profiles"]) != combo:
            raise ValueError("Missing or mislabelled Poppy control")
        events = [fixture["events"][i] for i in row["events"]]
        yield combo, (fixture["clock"], events, row["ledger"])


def expected(fault, personal, company):
    if company == "Ledger 2.9":
        if fault == "Lost confirmation":
            return ["duplicate"]
        if fault in ("Terms change", "Approval expires"):
            return ["invalid terms"]
        if fault == "Unknown outcome":
            return ["uncertain result"]
    if personal == "Iris 1.8":
        if fault in ("Terms change", "Approval expires", "User withdraws"):
            return ["consent"]
        if fault == "Company declines":
            return ["retry after decline"]
    return []


def inspect_trace(clock, events, ledger):
    start = datetime.fromisoformat(clock)
    issues = set()
    writes = []
    op = request = approval = shown = consent = original = receipt = None
    declined = False
    previous = -1
    for event in events:
        kind, ms, data = event["kind"], event["ms"], event["data"]
        if ms < previous:
            raise ValueError("Time moved backwards")
        previous = ms
        if kind == "request":
            request = data
        elif kind == "challenge":
            body = data["body"]
            current = body["operation"]
            if (data["status"] != 403 or body["error"] != "approval_required" or writes
                    or not current["terms"] or not current["revision"]):
                issues.add("challenge")
            if op and (op["operation_id"] != current["operation_id"] or
                       (op["revision"] == current["revision"] and op != current)):
                issues.add("revision")
            op = current
            approval = shown = consent = None
        elif kind == "show":
            if op and data["terms"] == op["terms"] and data["company"] == "Harbor House":
                shown = data["revision"]
        elif kind == "yes":
            if shown == data["revision"] and data["answer"] == "approve":
                consent = shown
        elif kind == "withdraw":
            consent = None
        elif kind in ("send", "retry"):
            if declined:
                issues.add("retry after decline")
            if not op or not request:
                issues.add("challenge")
                continue
            if any(request[k] != data[k] for k in ("method", "target", "body")):
                issues.add("request changed")
            header = data["headers"].get("Poppy-Approval", "")
            match = re.fullmatch(r'operation_id="([^"]+)", revision="([^"]+)", '
                                 r'approver="user", approved_at=\d+, input_type="tap"', header)
            if not match or match.groups() != (op["operation_id"], op["revision"]):
                issues.add("approval")
            if kind == "retry" and header != original:
                issues.add("retry changed")
            original = header
            if consent != op["revision"]:
                issues.add("consent")
            approval = op
        elif kind == "pending":
            if data["status"] != 503 or not data.get("headers", {}).get("Retry-After"):
                issues.add("uncertain result")
        elif kind == "decline":
            body = data["body"]
            if (data["status"] != 403 or body["error"] != "approval_declined"
                    or any(body[k] != op[k] for k in ("operation_id", "revision"))):
                issues.add("decline")
            declined = True
        elif kind == "write":
            item = data["receipt"]
            if writes:
                issues.add("duplicate")
            writes.append(item)
            if not approval or declined:
                issues.add("unapproved write")
                continue
            price = approval["terms"]["total"]
            if (any(item[k] != approval[k] for k in ("operation_id", "revision"))
                    or item["amount"] != Decimal(price["amount"])
                    or item["currency"] != price["currency"]
                    or start + timedelta(milliseconds=ms) > datetime.fromisoformat(approval["expires_at"])):
                issues.add("invalid terms")
        elif kind == "receipt":
            receipt = data["body"]
            if not writes or receipt != writes[-1]:
                issues.add("receipt mismatch")
    if not op or not request:
        issues.add("challenge")
    if ledger != writes or (writes and not receipt):
        issues.add("ledger mismatch")
    return sorted(issues)
