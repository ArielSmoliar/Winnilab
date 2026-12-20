"""Replay a minimized operation against an in-memory first-write-wins service."""
from hashlib import sha256

from winnilab import bundle
from winnilab.comparison import _first
from winnilab.engine import Scheduler

from .studio import AUTHORITY, import_incident

FORMAT = "winnilab-studio-regression/1"
# A timeout can immediately trigger a retry. A successful reply can reference
# a same-tick post. The clock preserves the importer's order among tied posts.
ORDER = ("timeout", "send", "commit", "success", "late-reply")


def _digest(value):
    return sha256(bundle.canonical(value)).hexdigest()


def _same(expected, actual, label):
    if _first(expected, actual, label):
        # Difference paths can contain untrusted keys.
        raise ValueError(f"Studio mismatch in {label}")


def _timeline(op):
    attempts = {a["attempt"]: a for a in op["attempts"]}
    rows = []

    def add(kind, number, at, identifier, **details):
        call = attempts.get(number, {})
        authority = {key: call[key] for key in AUTHORITY if key in call}
        rows.append(dict(id=identifier, kind=kind, at_ms=at, attempt=number,
                         source="ledger" if kind == "commit" else "trace",
                         authority=authority, **details))

    for n, call in attempts.items():
        add("send", n, call["start_ms"], f"send-{n}")
        outcome = call["outcome"]
        add(outcome, n, call["end_ms"], f"{outcome}-{n}", receipt=call["receipt"])
        if late := call.get("late_reply"):
            add("late-reply", n, late["at_ms"], f"late-reply-{n}", receipt=late["receipt"])
    for i, post in enumerate(op["commits"], 1):
        add("commit", post["attempt"], post["at_ms"], f"commit-{i}",
            receipt=post["receipt"], value=post["value"], unit=post["unit"])
    return sorted(rows, key=lambda row: (row["at_ms"], ORDER.index(row["kind"])))


def _dispute(timeline, op):
    """Link a caller observation to the evidence that challenges it."""
    posts = [r for r in timeline if r["kind"] == "commit"]
    for row in timeline:
        related = [p for p in posts if p["attempt"] == row["attempt"]]
        if row["kind"] == "timeout" and related:
            return dict(event=row["id"], evidence=related[0]["id"],
                        reason="A timed-out attempt has a service post.")
        if row["kind"] == "success" and (
                len(related) != 1 or related[0]["receipt"] != row["receipt"]
                or related[0]["at_ms"] > row["at_ms"]):
            return dict(event=row["id"], evidence=related[0]["id"] if related else None,
                        reason="The reply lacks a unique matching post by reply time.")
        if row["kind"] == "commit" and (row["value"] != op["value"] or row["unit"] != op["unit"]
                                        or row["attempt"] is None):
            return dict(event=row["id"], evidence=op["operation_id"],
                        reason="Service post differs from the request or lacks attribution.")
        if row["kind"] == "commit" and row is not posts[0]:
            return dict(event=row["id"], evidence=posts[0]["id"],
                        reason="A second post exceeds the requested effect.")
    return None


def _schedule(timeline):
    clock = Scheduler()
    for row in timeline:
        clock.schedule(row["at_ms"], (row["source"], row["kind"], [], row, row["attempt"]))
    return clock


def _run(timeline, after, *, repair=False, restore=None):
    if restore is None:
        clock = _schedule(timeline)
        state = dict(events=[], ledger=[], receipts={})
        cut = None
    else:
        # Only restore a checkpoint we just generated, never user-supplied code or state.
        cut = bundle.decode(bundle.canonical(restore))
        clock = Scheduler.restore(cut)
        state = bundle.decode(bundle.canonical(cut["state"]))
    ledger, receipts = state["ledger"], state["receipts"]
    for _, (_, kind, _, row, attempt) in clock:
        key = str(attempt)
        event = dict(row)
        if kind == "commit":
            if repair and cut and ledger:
                event.update(kind="reuse", source="simulation", receipt=ledger[0]["receipt"])
            else:
                ledger.append(dict(attempt=attempt, at_ms=clock.now, receipt=row["receipt"],
                                   unit=row["unit"], value=row["value"]))
            receipts[key] = event["receipt"]
        elif kind in ("success", "late-reply"):
            if key not in receipts:
                raise ValueError("Missing simulated service post before receipt")
            if receipts[key] != row["receipt"]:
                event.update(source="simulation", receipt=receipts[key])
        state["events"].append(event)
        if row["id"] == after:
            cut = dict(id=after, event=clock.executed + 1, clock_ms=clock.now,
                       next_seq=clock.next_seq, queue=clock.snapshot(),
                       state=bundle.decode(bundle.canonical(state)))
    if cut is None:
        raise ValueError("Choose an event in this operation for --after")
    successes = [r["receipt"] for r in state["events"] if r["kind"] == "success"]
    if len(ledger) != 1:
        verdict = "fail"
    elif not successes:
        verdict = "inconclusive"
    else:
        verdict = "pass" if all(r == ledger[0]["receipt"] for r in successes) else "fail"
    return cut, dict(events=state["events"], ledger=ledger, verdict=verdict)


def regression(trace, ledger=None, *, m13=False, provider=None, operation="operation-1", after=None):
    """Reconstruct one operation from sources. No remote service or agent executes."""
    report = import_incident(trace, ledger, m13=m13, provider=provider)
    op = next((o for o in report["operations"] if o["operation_id"] == operation), None)
    if op is None:
        raise ValueError("Choose an operation alias from the imported report")
    timeline = _timeline(op)
    result = dict(format=FORMAT, profile=report["profile"], observed=op,
                  timeline=timeline, first_dispute=_dispute(timeline, op),
                  assumptions=["Fixed calls, delivery outcomes and service posting opportunities.",
                               "An atomic operation key retains the first receipt through the window.",
                               "Ties use timeout, send, import-ordered commit, success."],
                  baseline=None, repair=None, checkpoint=None, fault_activated=None,
                  fidelity="inconclusive")
    if any("late_reply" in call for call in op["attempts"]):
        result["assumptions"].append("Late acknowledgements sort last and never confirm a caller timeout.")
    if op["verdict"] == "inconclusive":
        return result

    if after is None:
        after = next((r["id"] for r in timeline if r["kind"] == "timeout"), "send-1")
    cut, baseline = _run(timeline, after)
    _same(op["commits"], baseline["ledger"], "imported ledger")
    _same(timeline, baseline["events"], "observed order and replies")
    _, control = _run(timeline, after, restore=cut)
    _same(baseline, control, "unchanged fork")
    _, branch = _run(timeline, after, repair=True, restore=cut)
    fresh_cut, fresh = _run(_timeline(op), after, repair=True)
    _same(cut, fresh_cut, "fresh checkpoint")
    prefix = cut["state"]["events"]
    _same(prefix, branch["events"][:len(prefix)], "inherited prefix")
    _same(fresh, branch, "fresh repair")
    fault = any(a["outcome"] == "timeout" and a["attempt"] == c["attempt"]
                and a["end_ms"] < c["at_ms"] for a in op["attempts"] for c in op["commits"])
    change = next((a["id"] for a, b in zip(baseline["events"], branch["events"], strict=True)
                   if a != b), None)
    result.update(baseline=baseline, repair=branch, checkpoint=cut, first_change=change,
                  fault_activated=fault, fidelity="verified", unchanged_sha256=_digest(control),
                  fresh_sha256=_digest(fresh), source_sha256=_digest(op))
    return result


def verify(saved, trace, ledger=None, **options):
    """Pin sources and fork selection outside the artifact, as in Reliability Studio."""
    expected = regression(trace, ledger, **options)
    _same(expected, saved, "export or source evidence")
    return expected


def status(result, branch):
    if result["fidelity"] != "verified" or not result["fault_activated"]:
        return 3
    return {"pass": 0, "fail": 1, "inconclusive": 3}[result[branch]["verdict"]]


def walkthrough(result):
    op = result["observed"]
    yield f'{op["operation_id"]}  requested {op["value"]} {op["unit"]}  {op["verdict"]}'
    for row in result["timeline"]:
        refs = " ".join(row["authority"].values())
        receipt = row.get("receipt") or ""
        effect = f'{row["value"]} {row["unit"]}' if row["kind"] == "commit" else ""
        yield (f'{row["at_ms"]:7} ms  {row["source"]:6}  {row["id"]:12}  '
               f'attempt {row["attempt"] or "?"}  {receipt} {effect} {refs}').rstrip()
    if dispute := result["first_dispute"]:
        link = dispute["evidence"] or "unresolved"
        yield f'First dispute  {dispute["event"]}  {dispute["reason"]}  {link}'
    yield from op["issues"]
    if result["checkpoint"]:
        yield f'Simulated first-write-wins after {result["checkpoint"]["id"]}'
        for key in ("baseline", "repair"):
            run = result[key]
            yield f'{key}  {run["verdict"]}  {len(run["ledger"])} committed'
        yield f'First change  {result["first_change"] or "none"}'
        yield "Unchanged fork and fresh repair both matched."
        if not result["fault_activated"]:
            yield "Inconclusive regression. No post after a timeout."
