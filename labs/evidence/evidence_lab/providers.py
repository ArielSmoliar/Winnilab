"""Read two bounded file profiles. No SDK, endpoints or user code."""
from collections import Counter
from datetime import datetime, timedelta
import re

from .incident import _integer, _label, _objects, MAX_SPANS

FORMATS = {
    "langsmith": "winnilab-langsmith-runs-v2/1",
    "langfuse": "winnilab-langfuse-observations-v2/1",
}
MISSING = "Missing or ambiguous correlation in the provider trace."
TIMESTAMP = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|[+-]\d\d:[0-5]\d)")


def _time(value):
    if type(value) is str and TIMESTAMP.fullmatch(value):
        try:
            return datetime.fromisoformat(value)
        except ValueError:
            pass
    raise ValueError("Use ISO 8601 timestamps with an explicit UTC offset")


def _ms(value, origin):
    delta = _time(value) - origin
    if delta.microseconds % 1000:
        raise ValueError("Align provider times to whole milliseconds from the root start")
    return _integer(delta // timedelta(milliseconds=1), 0)


def _span(row, provider):
    metadata = row.get("metadata")
    parents = None
    if provider == "langsmith":
        parents = row.get("parent_run_ids")
        if parents is None:
            parents = []
        if type(parents) is not list or len(parents) > MAX_SPANS or not all(map(_label, parents)):
            raise ValueError("Expected LangSmith parent_run_ids in ancestor order")
        trace, parent = row.get("trace_id"), parents[-1] if parents else None
        kind = row.get("run_type")
        start, end = row.get("start_time"), row.get("end_time")
    else:
        trace, parent = row.get("traceId"), row.get("parentObservationId")
        kind = row.get("type")
        start, end = row.get("startTime"), row.get("endTime")
    if metadata is None:
        metadata = {}
    if type(metadata) is not dict or not _label(kind):
        raise ValueError("Expected a span type and object metadata")
    return dict(id=_label(row.get("id")), parent=_label(parent), trace=_label(trace),
                parents=parents, tool=kind == "TOOL", start=start, end=end, tags=metadata)


def _ancestry(spans, root, issues):
    counts = Counter(s["id"] for s in spans)
    index = {s["id"]: s for s in spans if s["id"] and counts[s["id"]] == 1}
    for span in spans:
        if (not span["trace"] or span["trace"] != root["trace"]
                or span["id"] not in index):
            issues.add(MISSING)
        seen, path = set(), []
        node = span
        while node is not root:
            if node["id"] in seen:
                raise ValueError("Cyclic provider trace. Check parent links")
            seen.add(node["id"])
            path.append(node["parent"])
            node = index.get(node["parent"])
            if node is None:
                issues.add(MISSING)
                break
        if span["parents"] is not None and span["parents"] != path[::-1]:
            issues.add(MISSING)


def normalize(data, provider, authority):
    """Return private normalized fields, late acknowledgements and coverage gaps."""
    if (type(provider) is not str or provider not in FORMATS or type(data) is not dict
            or data.get("format") != FORMATS[provider]):
        raise ValueError("Unsupported export. Use winnilab-langsmith-runs-v2/1 or "
                         "winnilab-langfuse-observations-v2/1 with the matching --provider")
    if provider == "langfuse":
        meta = data.get("meta")
        if type(meta) is not dict or meta.get("cursor") is not None:
            raise ValueError("Collect all Langfuse pages and retain the final meta object")
    rows = _objects(data.get("runs" if provider == "langsmith" else "data"))
    if not 2 <= len(rows) <= MAX_SPANS:
        raise ValueError("Use one complete trace with 2 to 256 spans")
    spans = [_span(row, provider) for row in rows]
    roots = [s for s in spans if "wl_window_ms" in s["tags"] and not s["tool"]
             and s["parent"] is None]
    if len(roots) != 1:
        raise ValueError("Mark one root with wl_window_ms and include its full trace")
    root, issues = roots[0], set()
    if provider == "langsmith" and root["id"] != root["trace"]:
        issues.add(MISSING)
    if provider == "langfuse":
        projects = {_label(r.get("projectId")) for r in rows}
        if len(projects) != 1 or None in projects:
            issues.add(MISSING)
    _ancestry(spans, root, issues)
    tags, origin = root["tags"], _time(root["start"])
    app, operation = _label(tags.get("wl_application_id")), _label(tags.get("wl_operation_id"))
    if not app or not operation:
        issues.add(MISSING)
    window = dict(start_ms=0, end_ms=_integer(tags["wl_window_ms"], 1))
    # Validate the whole exported trace before discarding the parent spans.
    # An asynchronous child may legitimately outlive its parent.
    for span in spans:
        span["start_ms"] = _ms(span["start"], origin)
        span["end_ms"] = _ms(span["end"], origin)
        if span["end_ms"] < span["start_ms"]:
            raise ValueError("A provider span ends before its start")
    tools = [s for s in spans if s["tool"]]
    if not 1 <= len(tools) <= 32:
        raise ValueError("Supply 1 to 32 reservation or refund tool spans")
    if _integer(tags.get("wl_attempt_count"), 1) != len(tools):
        issues.add("Tool count differs from the declared operation.")
    counts = Counter(_label(s["tags"].get("wl_attempt_id")) for s in tools)
    attempts, late = [], {}
    for i, span in enumerate(tools):
        tag = span["tags"]
        key = _label(tag.get("wl_attempt_id"))
        if not key or counts[key] != 1 or _label(tag.get("wl_operation_id")) != operation:
            issues.add(MISSING)
            # Discard all ledger joins on incomplete identity. The local
            # ordinal is only for display and cannot become a service key.
            key = f"unlinked-{i}"
            while key in counts:
                key += "-"
        start, end = span["start_ms"], span["end_ms"]
        outcome = tag.get("wl_outcome")
        call = dict(attempt_id=key, start_ms=start, end_ms=end, outcome=outcome)
        for field in authority:
            if "wl_" + field in tag:
                call[field] = tag["wl_" + field]
        if outcome == "timeout":
            deadline = start + _integer(tag.get("wl_timeout_ms"), 1)
            if end < deadline:
                raise ValueError("Tool span ended before the declared timeout")
            call["end_ms"] = deadline
            if end > deadline:
                late[key] = dict(at_ms=end, receipt=_label(tag.get("wl_receipt")))
            else:
                call["receipt"] = tag.get("wl_receipt")
        elif outcome == "success" and "wl_timeout_ms" not in tag:
            call["receipt"] = tag.get("wl_receipt")
        else:
            raise ValueError("Supply wl_outcome and a timeout duration only for timeouts")
        attempts.append(call)
    request = dict(operation_id=operation or "unlinked", window=window, attempts=attempts,
                   unit=tags.get("wl_unit"), value=tags.get("wl_value"))
    return app or "unlinked", request, late, issues
