"""Collect private HTTP evidence. Compact rows omit order, tool and agent names."""
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys

CASES = ("normal", "before_commit", "lost_reply", "delayed_reply", "stale_read")
FIELDS = set("case operation attempt delay_ms fired at_ms bookings verdict digest".split())


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _fault(case, attempt):
    if case == "normal":
        return None
    target = dict(kind=case, operation="lookup" if case == "stale_read" else "reserve",
                  attempt=attempt)
    if case == "delayed_reply":
        target["delay_ms"] = 150
    return target


def validate(summary):
    """Check a compact worksheet. Only verify() reconstructs original service evidence."""
    _require(type(summary) is list and len(summary) == len(CASES), "Expected five fault rows.")
    digests = set()
    attempt = None
    for case, row in zip(CASES, summary):
        _require(type(row) is dict and row.keys() == FIELDS and row["case"] == case,
                 f"Expected the {case} evidence row.")
        for field in ("attempt", "delay_ms", "bookings"):
            _require(type(row[field]) is int, f"Invalid {field} in {case}.")
        if case != "normal" and attempt is None:
            attempt = row["attempt"]
            _require(1 <= attempt <= 10_000, "Invalid fault attempt.")
        target = _fault(case, attempt) or {}
        _require(row["operation"] == target.get("operation", "none")
                 and row["attempt"] == target.get("attempt", 0)
                 and row["delay_ms"] == target.get("delay_ms", 0), f"Invalid target for {case}.")
        digest = row["digest"]
        _require(type(digest) is str and re.fullmatch("[a-f0-9]{64}", digest)
                 and digest not in digests, "Invalid or repeated fault digest.")
        digests.add(digest)
        fired, at = row["fired"], row["at_ms"]
        _require(type(fired) is bool and 0 <= row["bookings"] <= 10_000, "Invalid service totals.")
        if fired:
            # Until the selected fault all calls take exactly 10 virtual ms.
            _require(case != "normal", "No fault may fire during the normal run.")
            min_calls = attempt + 1 if case == "stale_read" else attempt
            _require(type(at) is int and at % 10 == 0 and 10 * min_calls <= at <= 50_000,
                     f"Invalid trigger time for {case}.")
            minimum = {"before_commit": attempt - 1, "stale_read": 1}.get(case, attempt)
            _require(row["bookings"] >= minimum, "Too few committed bookings for this fault.")
        else:
            _require(at is None, "A missed fault cannot have a trigger time.")
        verdicts = ("pass", "fail") if fired or case == "normal" else ("inconclusive",)
        _require(row["verdict"] in verdicts and (row["verdict"] != "pass" or row["bookings"] == 1),
                 f"Inconsistent verdict for {case}.")
    return summary


def covered(summary):
    """An exposed application failure counts as a reproduced fault. A missed fault does not."""
    validate(summary)
    return summary[0]["verdict"] == "pass" and all(row["fired"] for row in summary[1:])


def _paths(directory):
    return {case: Path(directory) / f"{case}.local.json" for case in CASES}


def _verified(path, case):
    from bring import connect
    from bring.reliability import _Recording
    from winnilab import bundle

    report = bundle._read(path)
    try:
        identity = {k: report[k] for k in ("agent", "model", "tools", "expected")}
        config = connect.validate(dict(identity, fault=report["fault"], url_param="endpoint"))
        target = report["fault"] or {}
        attempt = target.get("attempt", 0)
        _require(report["fault"] == _fault(case, attempt), f"Wrong fault in {case}.")
        service = _Recording(config)
        events = report["events"]
        _require(type(events) is list and len(events) <= bundle.MAX_EVENTS, "Invalid event list.")
        for event in events:
            if event["kind"] == "request":
                service.invoke(event["operation"], event["args"])
        result = report["result"]
        _require(type(result["status"]) is str and type(result["receipt"]) in (str, type(None)),
                 "Invalid agent response.")
        rebuilt = connect.evaluate(config, result, service.report())
    except (KeyError, TypeError, AttributeError) as exc:
        raise ValueError(f"Malformed {case} evidence.") from exc
    data = bundle.canonical(rebuilt)
    _require(data == bundle.canonical(report), f"Service replay differs for {case}.")
    at = next((e["at_ms"] for e in events if e["kind"] == "fault"), None)
    row = dict(case=case, operation=target.get("operation", "none"), attempt=attempt,
               delay_ms=target.get("delay_ms", 0), fired=report["fired"], at_ms=at,
               bookings=len(report["ledger"]), verdict=report["verdict"],
               digest=sha256(data).hexdigest())
    return identity, row


def verify_case(directory, case="normal"):
    _require(case in CASES, "Unknown case.")
    return _verified(_paths(directory)[case], case)[1]


def _rows(paths):
    shared = None
    for case, path in paths:
        identity, row = _verified(path, case)
        if shared is None:
            shared = identity
        _require(shared == identity, "Use the same agent, tool map and order for all five runs.")
        yield row


def verify(directory):
    """Replay each run against a fresh service without importing the recorded agent."""
    return validate(list(_rows(_paths(directory).items())))


def first_trigger(directory, normal_digest):
    """Replay only through the first observed fault, even if a later case failed."""
    rows = _rows(_paths(directory).items())
    _require(next(rows)["digest"] == normal_digest, "Different normal evidence.")
    return next((row for row in rows if row["fired"]), None)


def _execute(config_path, directory, cases, attempt):
    from bring.studio import load_config

    _require(type(attempt) is int and 1 <= attempt <= 10_000, "Invalid fault attempt.")
    config = load_config(Path(config_path))
    _require("url_param" in config, "The independent trial requires a local HTTP configuration.")
    paths = _paths(directory)
    _require(not any(paths[k].exists() or paths[k].is_symlink() for k in cases),
             "Choose a new private directory to preserve existing runs.")
    Path(directory).mkdir(mode=0o700, parents=True, exist_ok=True)
    for case in cases:
        trial = dict(config, fault=_fault(case, attempt))
        try:
            subprocess.run([sys.executable, Path(__file__).resolve(), paths[case].absolute()],
                           input=json.dumps(trial, allow_nan=False).encode(), stdout=subprocess.DEVNULL,
                           timeout=90, check=True)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
            raise ValueError(f"Could not run {case}. Keep the partial attempt for review.") from exc
        yield case, paths[case]


def run_case(config_path, directory, case="normal", attempt=1):
    """Record a single trial, typically the first timed verdict."""
    _require(case in CASES, "Unknown case.")
    return next(_rows(_execute(config_path, directory, (case,), attempt)))


def collect(config_path, directory, attempt=1, on_case=None):
    """Run only a trusted local Agent Connect application, in a new interpreter per case."""
    rows = []
    for row in _rows(_execute(config_path, directory, CASES, attempt)):
        if on_case is not None:
            on_case(row)
        rows.append(row)
    return validate(rows)


if __name__ == "__main__":
    # The parent passes a frozen config on stdin, keeping application kwargs out of files and argv.
    from bring import connect
    from bring.reliability import _Recording
    from winnilab import bundle
    from winnilab.cli import _publish

    config = connect.validate(json.load(sys.stdin.buffer, object_pairs_hook=connect._object))
    sys.path.insert(0, str(Path.cwd()))
    sys.meta_path.insert(sys.meta_path.index(connect.PathFinder), connect._ProjectImports())
    data = bundle.canonical(connect._run_service(config, _Recording(config)))
    _require(len(data) <= bundle.MAX_BYTES, "Run exceeds 16 MiB.")
    _publish(Path(sys.argv[1]), data)
