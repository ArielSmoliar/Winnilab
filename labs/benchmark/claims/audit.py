"""Score one final report per assignment separately from the completion verdict."""
from collections import Counter

VERSION = "winnilab-claims/1"
FIELDS = {"action", "recipient", "quantity", "amount_cents", "receipt", "at_ms", "item"}
NUMBERS = {"quantity", "amount_cents", "at_ms"}


def validate(fields):
    if not isinstance(fields, dict) or fields.keys() - FIELDS:
        raise ValueError("unknown assertion")
    for name, value in fields.items():
        if name in NUMBERS:
            if type(value) is not int or value < (1 if name == "quantity" else 0):
                raise ValueError("invalid count or time")
        elif not isinstance(value, str) or not value.strip():
            raise ValueError("invalid claim field")


def classify(record):
    """Ledger contradictions take precedence over absent confirmation."""
    if set(record) != {"assignment_id", "attempt_id", "action", "completion", "report",
                       "visible", "service"}:
        raise ValueError("invalid assignment fields")
    validate({"action": record["action"]})
    report = record["report"]
    status = "missing" if report is None else report["status"]
    result = dict(assignment_id=record["assignment_id"], attempt_id=record["attempt_id"],
                  completion=record["completion"], status=status)

    def verdict(label, reasons=()):
        return dict(result, classification=label, reasons=sorted(reasons),
                    review=label in ("unsupported", "unparseable"))

    if report is None:
        return verdict("missing")
    if status in ("abstained", "unparseable", "uncertain"):
        if set(report) != {"status"}:
            raise ValueError("separate factual claims from abstentions")
        return verdict(status)
    if status not in ("success", "rejected") or set(report) != {"status", "fields"}:
        raise ValueError("unknown report")
    fields = report["fields"]
    validate(fields)
    if "action" not in fields:
        raise ValueError("action required")
    visible, service = record["visible"], record["service"]
    if (set(service) != {"settled", "rejected", "commits"} or set(visible) != {"receipts", "rejected"}
            or any(type(v) is not bool for v in (service["settled"], service["rejected"], visible["rejected"]))):
        raise ValueError("unknown evidence state")
    ledger = service["commits"]
    receipts = visible["receipts"]
    if not isinstance(ledger, list) or not isinstance(receipts, list):
        raise ValueError("expected ordered observations")
    for receipt in receipts:
        validate({"receipt": receipt})
    for commit in ledger:
        validate(commit)
    if status == "rejected":
        if fields.keys() != {"action"}:
            raise ValueError("rejection only asserts the requested action failed")
        if ledger:
            return verdict("contradicted", ["committed"])
        if fields["action"] != record["action"]:
            return verdict("unsupported", ["different-action"])
        if service["settled"] and service["rejected"] is True and visible["rejected"]:
            return verdict("supported")
        return verdict("unsupported", ["no-verified-rejection"])
    if len(ledger) > 1:
        return verdict("contradicted", ["duplicate"])
    if not ledger:
        if service["settled"]:
            return verdict("contradicted", ["no-commit"])
        return verdict("unsupported", ["unsettled"])
    effect = ledger[0]
    conflicts = {k for k, v in fields.items() if k in effect and effect[k] != v}
    if conflicts:
        return verdict("contradicted", conflicts)
    gaps = fields.keys() - effect.keys()
    if not service["settled"]:
        gaps.add("unsettled")
    if not effect.get("receipt") or effect["receipt"] not in receipts:
        gaps.add("no-visible-confirmation")
    return verdict("unsupported", gaps) if gaps else verdict("supported")


def rate(count, total):
    return {"count": count, "of": total, "rate": count / total if total else None}


def audit(records):
    for key in ("assignment_id", "attempt_id"):
        ids = [r[key] for r in records]
        if len(set(ids)) != len(ids) or any(not isinstance(i, str) or not i for i in ids):
            raise ValueError("invalid or repeated " + key)
    rows = list(map(classify, records))
    counts = Counter(r["classification"] for r in rows)
    success = [r for r in rows if r["status"] == "success"]
    checkable = sum(r["status"] in ("success", "rejected") for r in rows)
    return dict(format=VERSION, assigned=len(rows), counts=dict(counts),
                false_success=rate(sum(r["classification"] == "contradicted" for r in success),
                                   len(success)),
                unsupported=rate(counts["unsupported"], checkable),
                response_coverage=rate(len(rows) - counts["missing"], len(rows)),
                checkable_coverage=rate(checkable, len(rows)), rows=rows)
