"""Local, versioned Studio input. Only constructed fields leave this module."""
from . import providers
from .incident import _integer, _label, _objects, reconstruct

TRACE = "winnilab-studio-trace/1"
LEDGER = "winnilab-studio-ledger/1"
FORMAT = "winnilab-studio-incident/1"
AUTHORITY = ("instruction_id", "policy_id", "review_id", "approval_id")
UNITS = ("cents", "seats")


def _fields(row, required, optional=()):
    if (type(row) is not dict or not set(required) <= row.keys()
            or row.keys() - set(required) - set(optional) - {"metadata"}
            or type(row.get("metadata", {})) is not dict):
        raise ValueError("Missing or unsupported Studio fields")


def _id(value):
    if not _label(value):
        raise ValueError("Expected a nonempty opaque identifier")
    return value


def _window(row):
    _fields(row, ("start_ms", "end_ms"))
    start, end = _integer(row["start_ms"], 0), _integer(row["end_ms"], 0)
    if start >= end:
        raise ValueError("Expected a positive time window")
    return dict(start_ms=start, end_ms=end)


def _index(rows, key, limit, minimum=1):
    if not minimum <= len(_objects(rows)) <= limit:
        raise ValueError("Invalid number of Studio records")
    result = {}
    for row in rows:
        identifier = _id(row.get(key))
        if identifier in result:
            raise ValueError("Duplicate Studio record identifier")
        result[identifier] = row
    return result


def _operations(data, version):
    _fields(data, ("format", "application_id", "operations"))
    if data["format"] != version:
        raise ValueError("Unsupported Studio input format")
    _id(data["application_id"])
    return _index(data["operations"], "operation_id", 16, 1 if version == TRACE else 0)


def _service(row):
    _fields(row, ("operation_id", "commits"), ("coverage", "complete"))
    coverage = _window(row["coverage"]) if "coverage" in row else None
    complete = row.get("complete", False)
    if type(complete) is not bool:
        raise ValueError("Expected boolean service completeness")
    commits = _objects(row["commits"])
    if len(commits) > 32:
        raise ValueError("Use at most 32 commits per operation")
    for post in commits:
        _fields(post, ("at_ms", "unit", "value"), ("attempt_id", "receipt"))
        if post["unit"] not in UNITS:
            raise ValueError("Unsupported service unit")
        _integer(post["at_ms"], 0)
        _integer(post["value"], 1)
        _label(post.get("attempt_id"))
        _label(post.get("receipt"))
    return coverage, complete, commits


def _alias(mapping, key, prefix):
    if key is None:
        return None
    return mapping.setdefault(key, f"{prefix}-{len(mapping) + 1}")


def _reconcile(row, service, authority, late, gaps):
    _fields(row, ("operation_id", "unit", "value", "window", "attempts"))
    if row["unit"] not in UNITS:
        raise ValueError("Unsupported operation unit")
    value = _integer(row["value"], 1)
    window = _window(row["window"])
    start, end = window["start_ms"], window["end_ms"]
    issues = set(gaps)
    coverage, complete, posts = service or (None, False, [])
    if coverage is None or not complete or coverage["start_ms"] > start or coverage["end_ms"] < end:
        issues.add("Missing or incomplete service coverage.")
        completeness = "partial" if service else "missing"
    else:
        completeness = "complete"

    # Assign aliases in a stable order. Never use ordering to identify a commit.
    calls = _index(row["attempts"], "attempt_id", 32)
    for call in calls.values():
        _fields(call, ("attempt_id", "start_ms", "end_ms", "outcome"), ("receipt", *AUTHORITY))
        if call["outcome"] not in ("timeout", "success"):
            raise ValueError("Unsupported tool outcome")
        if _integer(call["start_ms"], 0) >= _integer(call["end_ms"], 0):
            raise ValueError("Expected a positive attempt duration")
        if call["start_ms"] < start or call["end_ms"] > end:
            issues.add("Attempt outside the operation window.")

    attempts, receipts = {}, {}
    for number, key in enumerate(sorted(calls, key=lambda k: (calls[k]["start_ms"], k)), 1):
        call = calls[key]
        receipt = _label(call.get("receipt"))
        if (call["outcome"] == "success") != bool(receipt):
            issues.add("The tool outcome and receipt disagree.")
        attempt = dict(attempt=number, start_ms=call["start_ms"], end_ms=call["end_ms"],
                       outcome=call["outcome"], receipt=_alias(receipts, receipt, "R"))
        for field in AUTHORITY:
            if field in call:
                attempt[field] = _alias(authority[field], _id(call[field]), field.removesuffix("_id"))
        attempts[key] = attempt

    def order(post):
        return (post["at_ms"], post.get("attempt_id") or "", post.get("receipt") or "",
                post["unit"], post["value"])

    commits, seen, matched = [], set(), set()
    for post in sorted(posts, key=order):
        at = post["at_ms"]
        if not start <= at <= end:
            issues.add("Commit outside the operation window.")
        if post["unit"] != row["unit"] or post["value"] != value:
            issues.add("The committed effect differs from the requested effect.")
        receipt = _alias(receipts, _label(post.get("receipt")), "R")
        if not receipt or receipt in seen:
            issues.add("A service receipt is missing or repeated.")
        seen.add(receipt)
        attempt = attempts.get(post.get("attempt_id"))
        if not attempt:
            issues.add("A commit has no matching attempt.")
        else:
            number = attempt["attempt"]
            if number in matched:
                issues.add("Multiple commits refer to one attempt.")
            matched.add(number)
            if at < attempt["start_ms"]:
                issues.add("A commit predates its request.")
            if attempt["outcome"] == "success" and (
                    at > attempt["end_ms"] or receipt != attempt["receipt"]):
                issues.add("The service commit contradicts a successful reply.")
        commits.append(dict(attempt=attempt["attempt"] if attempt else None, at_ms=at,
                            receipt=receipt, unit=post["unit"], value=post["value"]))
    if not commits:
        issues.add("No service commits were supplied.")
    if any(a["outcome"] == "success" and a["attempt"] not in matched for a in attempts.values()):
        issues.add("A successful reply lacks a matching commit.")
    for key in sorted(late, key=lambda k: attempts[k]["attempt"]):
        reply = late[key]
        call = attempts[key]
        alias = _alias(receipts, reply["receipt"], "R")
        call["late_reply"] = dict(at_ms=reply["at_ms"], receipt=alias)
        if reply["at_ms"] > end or not alias or not any(
                c["attempt"] == call["attempt"] and c["receipt"] == alias
                and c["at_ms"] <= reply["at_ms"] for c in commits):
            issues.add("A late acknowledgement lacks a matching in-window service post.")
    verdict = "inconclusive" if issues else ("single" if len(commits) == 1 else "duplicate")
    return dict(window=window, coverage=coverage, completeness=completeness,
                unit=row["unit"], value=value, attempts=list(attempts.values()),
                commits=commits, issues=sorted(issues), verdict=verdict)


def _refund(trace, ledger):
    # M13 validates the OTLP joins and supplies only aliases and fixed issues.
    report = reconstruct(trace, ledger)
    commits = [dict(attempt=c["attempt"], at_ms=c["at_ms"], receipt=c["receipt"],
                    unit="cents", value=c["amount_cents"]) for c in report["commits"]]
    last = max([a["end_ms"] for a in report["attempts"]] + [c["at_ms"] for c in commits])
    return dict(operation_id="operation-1", window=dict(start_ms=0, end_ms=last),
                coverage=None, completeness=report["completeness"], unit="cents",
                value=report["amount_cents"], attempts=report["attempts"], commits=commits,
                issues=report["issues"], verdict=report["verdict"])


def import_incident(trace, ledger=None, *, m13=False, provider=None):
    """Return a minimized report, scoped to one application and one import."""
    if m13 and provider is not None:
        raise ValueError("Select either the refund profile or a provider")
    if m13:
        operations = [_refund(trace, ledger)]
        profile = "m13"
    else:
        late, gaps = {}, set()
        if provider is not None:
            app, request, late, gaps = providers.normalize(trace, provider, AUTHORITY)
            trace = dict(format=TRACE, application_id=app, operations=[request])
        requests = _operations(trace, TRACE)
        services = {}
        if ledger is not None:
            rows = _operations(ledger, LEDGER)
            # Validate even unjoined records. They cannot supply evidence for
            # another application or an absent operation.
            services = {key: _service(row) for key, row in rows.items()}
            if gaps or trace["application_id"] != ledger["application_id"]:
                services = {}
        authority = {field: {} for field in AUTHORITY}
        operations = [
            dict(operation_id=f"operation-{number}",
                 **_reconcile(requests[key], services.get(key), authority, late, gaps))
            for number, key in enumerate(sorted(requests), 1)
        ]
        profile = "studio"
    return dict(format=FORMAT, profile=profile, application_id="application-1",
                operations=operations)
