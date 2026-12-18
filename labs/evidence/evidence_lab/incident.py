"""Correlate one timed-out refund and its retry with independent service posts."""
from collections import Counter
from dataclasses import dataclass
import json
from math import isfinite
from pathlib import Path
import re

MAX_BYTES = 1 << 20
MAX_VALUE = 1_000_000
MAX_COMMITS = 32
MAX_SPANS = 256
FORMAT = "winnilab-incident/1"

# Only these fixed descriptions can enter the report. Never interpolate inputs.
_TRACE = "The attempts lack a shared trace ID."
_OPERATION = "The attempts lack a shared refund operation ID."
_SPANS = "Each attempt needs a unique span ID in its trace."
_STATUS = "The OTLP span status contradicts the reported outcome."
_NO_RECEIPT = "A posted credit is missing its receipt."
_OVERLAP = "The retry began before the first timeout."
_AMOUNT = "The attempts disagree on the refund amount."
_CALLER = "The successful retry has no receipt."
_MISSING = "The service ledger is missing. A trace alone cannot establish a credit."
_PARTIAL = "The service ledger does not confirm complete coverage."
_EMPTY = "No committed credits were supplied."
_LINK = "The ledger does not identify the same trace and refund."
_UNLINKED = "A credit has no matching attempt span."
_TIME = "A credit predates its request or follows its successful reply."
_CENTS = "A posted amount differs from the requested refund."
_REPEATED = "More than one credit refers to the same attempt."
_RECEIPT = "The ledger repeats a receipt."
_RETRY = "The successful retry has no matching credit."
_MISMATCH = "The retry receipt disagrees with the ledger."
_UNEXPECTED = "The timed-out request also reports a receipt."
ISSUES = (_TRACE, _OPERATION, _SPANS, _OVERLAP, _AMOUNT, _CALLER, _MISSING,
          _PARTIAL, _EMPTY, _LINK, _UNLINKED, _TIME, _CENTS, _REPEATED,
          _RECEIPT, _RETRY, _MISMATCH, _UNEXPECTED, _STATUS, _NO_RECEIPT)


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate JSON fields")
    return obj


def _bounded(value, depth=0):
    if depth > 32:
        raise ValueError("JSON exceeds 32 levels")
    if type(value) is dict:
        for key, item in value.items():
            _bounded(key, depth + 1)
            _bounded(item, depth + 1)
    elif type(value) is list:
        for item in value:
            _bounded(item, depth + 1)
    elif type(value) is str:
        value.encode("utf-8")
    elif type(value) is float and not isfinite(value):
        raise ValueError("Expected finite numbers")


def read(path):
    """Read untrusted input without echoing unknown fields, filenames or values."""
    try:
        with Path(path).open("rb") as stream:
            data = stream.read(MAX_BYTES + 1)
    except (ValueError, OSError):
        raise ValueError("Cannot read input file") from None
    if len(data) > MAX_BYTES:
        raise ValueError("Each input must fit in 1 MiB")
    try:
        obj = json.loads(data.decode("utf-8"), object_pairs_hook=_unique)
        _bounded(obj)
    except (ValueError, RecursionError):
        raise ValueError("Expected bounded UTF-8 JSON with unique fields and finite numbers") from None
    if type(obj) is not dict:
        raise ValueError("Expected a JSON object")
    return obj


def _objects(value):
    if type(value) is not list or any(type(row) is not dict for row in value):
        raise ValueError("Expected an array of records")
    return value


def _integer(value, minimum):
    if type(value) is not int or not minimum <= value <= MAX_VALUE:
        raise ValueError("Expected a bounded integer amount or relative time")
    return value


def _id(value, width):
    if value is None or value == "":
        return None
    if (type(value) is not str or len(value) != width
            or not re.fullmatch("[a-fA-F0-9]+", value) or int(value, 16) == 0):
        raise ValueError("Expected a nonzero hexadecimal OpenTelemetry ID")
    return value.lower()


def _label(value):
    if value is None or value == "":
        return None
    if type(value) is not str or len(value) > 256 or not value.isprintable() or not value.strip():
        raise ValueError("Expected a short operation or receipt identifier")
    return value


def _timestamp(value):
    if type(value) is str and re.fullmatch("[0-9]{1,20}", value):
        value = int(value)
    if type(value) is not int or not 0 <= value < 2**64:
        raise ValueError("Expected unsigned OTLP nanoseconds as decimal strings or integers")
    return value


def _relative(value, origin):
    millis, remainder = divmod(value - origin, 1_000_000)
    if remainder:
        raise ValueError("Use trace timestamps aligned to whole milliseconds relative to first send")
    return _integer(millis, 0)


def _attributes(span):
    tagged = {}
    for attr in _objects(span.get("attributes", [])):
        key = attr.get("key")
        if type(key) is not str:
            raise ValueError("Invalid span attribute key")
        if not key.startswith("winnilab."):
            continue
        key = key.removeprefix("winnilab.")
        if key not in ("operation_id", "outcome", "receipt", "amount_cents", "attempt"):
            continue
        if key in tagged:
            raise ValueError("Duplicate Winnilab span attribute")
        obj = attr.get("value")
        kind = "intValue" if key in ("attempt", "amount_cents") else "stringValue"
        if type(obj) is not dict or obj.keys() != {kind}:
            raise ValueError("Expected a typed Winnilab attribute")
        value = obj[kind]
        if kind == "intValue":
            if type(value) is str and re.fullmatch("[0-9]{1,7}", value):
                value = int(value)
            value = _integer(value, 1)
        elif type(value) is not str:
            raise ValueError("Expected a Winnilab string attribute")
        tagged[key] = value
    return tagged


@dataclass(frozen=True)
class _Attempt:
    trace: str | None
    span: str | None
    operation: str | None
    amount: int
    start: int
    end: int
    receipt: str | None


def _spans(trace):
    if type(trace) is not dict:
        raise ValueError("Expected an OTLP JSON object")
    for resource in _objects(trace.get("resourceSpans")):
        for scope in _objects(resource.get("scopeSpans")):
            yield from _objects(scope.get("spans"))


def _attempts(trace, issues):
    by_number = {}
    ids = Counter()
    for count, span in enumerate(_spans(trace), 1):
        if count > MAX_SPANS:
            raise ValueError("Use at most 256 spans per trace")
        # Untagged spans can still make a tagged span ID ambiguous.
        raw_trace, raw_span = span.get("traceId"), span.get("spanId")
        if type(raw_trace) is str and type(raw_span) is str:
            ids[(raw_trace.lower(), raw_span.lower())] += 1
        attrs = _attributes(span)
        if not attrs:
            continue
        kind = span.get("kind", 3)
        if type(kind) is not int or kind != 3:
            raise ValueError("Expected a tagged OTLP client span")
        number = attrs.get("attempt")
        if number not in (1, 2) or number in by_number:
            raise ValueError("Provide exactly one original attempt and one retry")
        if attrs.get("outcome") != ("timeout" if number == 1 else "success"):
            raise ValueError("Expected a timeout followed by a successful retry")
        status = span.get("status", {})
        code = status.get("code", 0) if type(status) is dict else None
        if type(code) is not int or code not in (0, 1, 2):
            raise ValueError("Expected a numeric OTLP status code")
        if (number == 1 and code == 1) or (number == 2 and code == 2):
            issues.add(_STATUS)
        start = _timestamp(span.get("startTimeUnixNano"))
        end = _timestamp(span.get("endTimeUnixNano"))
        if end <= start:
            raise ValueError("Each attempt must have a positive duration")
        by_number[number] = _Attempt(
            _id(raw_trace, 32), _id(raw_span, 16), _label(attrs.get("operation_id")),
            _integer(attrs.get("amount_cents"), 1), start, end, _label(attrs.get("receipt")))
    if len(by_number) != 2:
        raise ValueError("Provide two tagged refund attempts")
    if any(ids[(a.trace, a.span)] != 1 for a in by_number.values()):
        issues.add(_SPANS)
    return by_number[1], by_number[2]


def _posts(ledger, first, retry, attempts, issues):
    if type(ledger) is not dict or type(ledger.get("complete", False)) is not bool:
        raise ValueError("Expected a ledger with a boolean completeness flag")
    rows = _objects(ledger.get("commits"))
    if len(rows) > MAX_COMMITS:
        raise ValueError("Use at most 32 ledger entries")
    if not ledger.get("complete"):
        issues.add(_PARTIAL)
    if not rows:
        issues.add(_EMPTY)
    trace_id = _id(ledger.get("trace_id"), 32)
    operation = _label(ledger.get("operation_id"))
    linked = (trace_id and trace_id == first.trace == retry.trace
              and operation and operation == first.operation == retry.operation)
    if not linked:
        issues.add(_LINK)
    indices = {first.span: 1, retry.span: 2} if linked and _SPANS not in issues else {}
    posts = []
    used = set()
    for row in rows:
        span = _id(row.get("span_id"), 16)
        number = indices.get(span) if span else None
        amount = _integer(row.get("amount_cents"), 1)
        at = _integer(row.get("at_ms"), 0)
        receipt = _label(row.get("receipt"))
        if not receipt:
            issues.add(_NO_RECEIPT)
        if amount != first.amount:
            issues.add(_CENTS)
        if not number:
            issues.add(_UNLINKED)
        else:
            if number in used:
                issues.add(_REPEATED)
            used.add(number)
            attempt = attempts[number - 1]
            if at < attempt["start_ms"] or (number == 2 and at > attempt["end_ms"]):
                issues.add(_TIME)
            if number == 2 and receipt and retry.receipt and receipt != retry.receipt:
                issues.add(_MISMATCH)
        posts.append(dict(attempt=number, at_ms=at, receipt=receipt, amount_cents=amount))
    if 2 not in used:
        issues.add(_RETRY)
    return sorted(posts, key=lambda r: (r["at_ms"], r["attempt"] or 3,
                                        r["amount_cents"], r["receipt"] or ""))


def reconstruct(trace, ledger=None):
    """Create a fresh allowlisted report. Input records and raw IDs stay local."""
    issues = set()
    first, retry = _attempts(trace, issues)
    if not first.trace or first.trace != retry.trace:
        issues.add(_TRACE)
    if not first.operation or first.operation != retry.operation:
        issues.add(_OPERATION)
    if not first.span or not retry.span or first.span == retry.span:
        issues.add(_SPANS)
    if retry.start < first.end:
        issues.add(_OVERLAP)
    if first.amount != retry.amount:
        issues.add(_AMOUNT)
    if not retry.receipt:
        issues.add(_CALLER)
    if first.receipt:
        issues.add(_UNEXPECTED)
    attempts = [
        dict(attempt=n, start_ms=_relative(a.start, first.start), end_ms=_relative(a.end, first.start),
             outcome="timeout" if n == 1 else "success", receipt=None)
        for n, a in enumerate((first, retry), 1)
    ]
    if ledger is None:
        issues.add(_MISSING)
        coverage, commits = "missing", []
    else:
        commits = _posts(ledger, first, retry, attempts, issues)
        coverage = "complete" if ledger.get("complete") else "partial"

    # Alias posted receipts in relative time order. A caller-only receipt
    # receives its own alias even if the matching service record is missing.
    aliases = {}
    for post in commits:
        receipt = post["receipt"]
        if receipt is None:
            continue
        if receipt in aliases:
            issues.add(_RECEIPT)
        post["receipt"] = aliases.setdefault(receipt, f"R-{len(aliases)+1}")
    if retry.receipt:
        attempts[1]["receipt"] = aliases.get(retry.receipt, f"R-{len(aliases)+1}")
    verdict = "inconclusive" if issues else ("single" if len(commits) == 1 else "duplicate")
    return dict(format=FORMAT, verdict=verdict, amount_cents=first.amount,
                attempts=attempts, commits=commits, completeness=coverage,
                issues=[issue for issue in ISSUES if issue in issues])
