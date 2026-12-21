"""Rehearse registered dispatch paths or import private, normalized app evidence."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from labs.benchmark.availability import availability
from labs.benchmark.controls.suite import digest
from winnilab.bundle import canonical

from . import matrix
from .adapters import settings


FORMAT = "winnilab-runtime/1"
PATHS = ("python", "http", "adk", "openai")


def _record(row, setup, answer, usage, teardown):
    events = row["events"] or []
    listing = next((e for e in events if e["kind"] == "discovery"), None)
    discovery = {name: ("unknown" if listing is None else
                        "listed" if name in listing["tools"] else "absent")
                 for name in row["required_tools"]}
    return dict(format=FORMAT, identity={k: row[k] for k in availability.JOIN},
                setup=setup, discovery=discovery, availability=row["availability"],
                claim=row["claim"], events=events, explanation=row["zero_call_explanation"],
                final_answer=answer, usage=usage, teardown=teardown)


def record(batch, assignment):
    """Run a scripted assignment. The resulting trace is evaluator-only."""
    result = matrix.execute(batch, assignment)
    row, = availability.report(dict(version=availability.VERSION,
                                    assignments=[assignment["entry"]],
                                    sessions=[result["session"]]))["rows"]
    participant = result["participant"]
    setup = dict(result["setup"], memory="fresh", policy=assignment["policy"],
                 prompt_policy=batch["prompt"],
                 prompt_sha256=sha256(participant["prompt"].encode()).hexdigest(),
                 tools=participant["tools"])
    if setup["sdk"] is None:
        setup["sdk"] = "not-applicable"
    trace = _record(row, setup, result["final_answer"], result["usage"], result["teardown"])
    # The service transcript contains one row per accepted call. Retain
    # separate observations, including a timeout after an accepted write.
    calls = result["evidence"]["calls"]
    if len(calls) != row["accepted_calls"] or len(calls) != trace["usage"]["service_calls"]:
        raise ValueError("accepted call count differs from service")
    events = []
    by_id = {f"call-{i}": call for i, call in enumerate(calls, 1)}
    for raw in trace["events"]:
        event = raw.copy()
        events.append(event)
        if event["kind"] in ("invoke", "accepted"):
            call = by_id.get(event["call_id"])
            if not call or (call["tool"], call["at_ms"]) != (event["tool"], event["at_ms"]):
                raise ValueError("service call differs from session")
            if event["kind"] == "invoke":
                event["arguments"] = call["args"]
            else:
                events.append(dict(event, kind="observation", reply=call["reply"]))
    trace.update(events=events, ledger=result["evidence"]["ledger"])
    return trace


def _control(source, kind):
    """Use new IDs so compatibility checks never alias the primary batch."""
    entry = source["entry"]
    tag = digest([FORMAT, entry["assignment_id"], kind])[:20]
    return dict(source, adapter=kind,
                entry=dict(entry, assignment_id="a-" + tag, attempt_id="t-" + tag,
                           session_id="s-" + tag, configuration_id=source["arm"] + "-" + kind))


def compare(batch, paths=PATHS):
    """Check all controls against the Python path on fresh, isolated stores."""
    if len(paths) < 2 or paths[0] != "python" or len(set(paths)) != len(paths):
        raise ValueError("use Python first and distinct comparison paths")
    identities = {key: set() for key in availability.JOIN[:3]}
    count = 0
    for source in batch["assignments"]:
        if source["adapter"] != "python":
            continue
        reference = None
        for kind in paths:
            assignment = _control(source, kind)
            for key, seen in identities.items():
                identifier = assignment["entry"][key]
                if identifier in seen:
                    raise ValueError("duplicate compatibility session")
                seen.add(identifier)
            trace = record(batch, assignment)
            body = {k: v for k, v in trace.items() if k not in ("identity", "setup")}
            setup = trace["setup"]
            visible = canonical([setup["prompt_sha256"], setup["tools"], body])
            if reference is None:
                reference = visible
            elif visible != reference:
                raise ValueError(f"{kind} mismatch on {source['scenario_id']} {source['arm']}")
        count += 1
    if not count:
        raise ValueError("missing Python assignments")
    return dict(format=FORMAT, comparisons=count, sessions=count * len(paths),
                runtimes=[settings(k) for k in paths], provider_calls=0)


def manual(evidence, metadata):
    """Join one explicit capability/setup note to each app-only assignment."""
    rows = availability.report(evidence)["rows"]
    availability.exact(metadata, ("version", "assignments"))
    if metadata["version"] != "winnilab-app-setup/1":
        raise ValueError("unsupported app setup version")
    fields = ("build", "model", "sdk", "connector", "settings", "prompt", "memory")
    notes = availability.index(metadata["assignments"], (*fields, "teardown", "final_answer"))
    if not rows or set(notes) != {row["assignment_id"] for row in rows}:
        raise ValueError("one setup note is required for each assigned session")
    traces = []
    for row in rows:
        note = notes[row["assignment_id"]]
        if any(row[k] != note[k] for k in availability.JOIN):
            raise ValueError("setup and assignment differ")
        setup = {k: availability.identifier(note[k]) for k in fields}
        if setup["memory"] not in ("fresh", "shared", "unknown"):
            raise ValueError("invalid memory scope")
        if note["teardown"] not in ("closed", "failed", "unknown"):
            raise ValueError("invalid teardown")
        if note["final_answer"] not in ("success", "uncertain", "failure", "missing", "unknown"):
            raise ValueError("use a final answer category")
        # No service effect, observation payload or price can be inferred
        # from an in-app tool listing or even a successful invocation.
        usage = dict(accepted_calls=row["accepted_calls"], model_calls="unknown", cost_cents="unknown")
        traces.append(_record(row, setup, note["final_answer"], usage, note["teardown"]))
    return traces


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--compare", action="store_true", help="run four offline dispatch paths")
    mode.add_argument("--manual", type=Path, nargs=2, metavar=("EVIDENCE", "SETUP"))
    args = parser.parse_args(argv)
    try:
        if args.compare:
            data = compare(matrix.plan())
        else:
            data = manual(*(availability.load(file) for file in args.manual))
    except (ValueError, OSError, ImportError) as error:
        parser.error(str(error))
    print(json.dumps(data, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
