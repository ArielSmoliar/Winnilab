"""Local support event imports. Source identifiers never leave this boundary."""
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
import sys

from winnilab.bundle import canonical

from .. import calibration as cal
from ..calibration import require
from ..shadow import private
from ..shadow.private.__main__ import offline, read


@dataclass(frozen=True)
class Event:
    uid: str
    ticket: str
    at: datetime
    kind: str
    parent: str | None = None


KINDS = frozenset("opened linked repeat bot human transfer assigned pending solved closed "
                  "reopened snoozed resumed milestone updated excluded incomplete".split())
OBSERVED = "workers staff_minutes touches wait_minutes resolution_minutes remedy_evidence follow_up"


class UnsupportedVersion(ValueError):
    pass


def _identifier(value):
    require(type(value) is str and 0 < len(value) <= 512 and value.strip() and value.isprintable())


def _collect(events):
    unique, starts = {}, {}
    counts = dict(source=0, accepted=0, excluded=0, incomplete=0, duplicates=0)
    for event in events:
        counts["source"] += 1
        require(counts["source"] <= 50_000 and isinstance(event, Event))
        _identifier(event.uid)
        _identifier(event.ticket)
        require(event.kind in KINDS and event.at.utcoffset() is not None)
        if event.kind == "linked":
            _identifier(event.parent)
        else:
            require(event.parent is None)
        if event.uid in unique:
            require(unique[event.uid] == event)
            counts["excluded"] += 1
            counts["duplicates"] += 1
            continue
        unique[event.uid] = event
        if event.kind in ("opened", "linked"):
            require(event.ticket not in starts)
            starts[event.ticket] = event
    return unique.values(), starts, counts


def _roots(starts, roster):
    """Resolve verified links only. Cache paths, including cycles and missing parents."""
    roots = {}
    for ticket in roster:
        require(ticket in starts and starts[ticket].kind == "opened")
        roots[ticket] = ticket
    for ticket in starts:
        chain = set()
        while ticket not in roots and ticket in starts and ticket not in chain:
            chain.add(ticket)
            event = starts[ticket]
            if event.parent not in starts or starts[event.parent].at > event.at:
                break
            ticket = event.parent
        root = roots.get(ticket)
        for member in chain:
            roots[member] = root
    return roots


def _evidence(plan, evidence):
    cal.fields(evidence, "workspace cases")
    require(evidence["workspace"] == plan["workspace"])
    require(type(evidence["cases"]) is list and 1 <= len(evidence["cases"]) <= 5000)
    roster = {}
    for row in evidence["cases"]:
        cal.fields(row, "ticket case_id segment person_requested review " + OBSERVED)
        _identifier(row["ticket"])
        require(row["ticket"] not in roster)
        require(row["segment"] in plan["baseline"]["segments"])
        cal.matches(row["case_id"], r"c-[0-9]{6}")
        require(row["follow_up"] in ("complete", "missing"))
        require(row["review"] is None or row["review"] in private.ACTIONS)
        if row["resolution_minutes"] is not None:
            cal.integer(row["resolution_minutes"], 1, 600)
        roster[row["ticket"]] = row
    return roster


def _normalize(plan, roster, events):
    unique, starts, counts = _collect(events)
    roots = _roots(starts, roster)
    offset = datetime.fromisoformat("2000-01-01T00:00" + plan["baseline"]["timezone"]).tzinfo
    timeline, gaps, kinds = [], set(), defaultdict(list)
    deadlines = {}
    for root, row in roster.items():
        delay = row["resolution_minutes"] or cal.RULES[row["segment"]]["resolution_minutes"]
        deadlines[root] = starts[root].at + timedelta(minutes=delay, days=plan["follow_up_days"])
    for event in sorted(unique, key=lambda e: (e.at, e.uid)):
        root = roots.get(event.ticket)
        if event.kind == "excluded":
            counts["excluded"] += 1
        elif root is None or event.kind == "incomplete" or event.at < starts[event.ticket].at:
            counts["incomplete"] += 1
            gaps.add(root)
        elif event.at > deadlines[root]:
            counts["excluded"] += 1
        else:
            counts["accepted"] += 1
            kinds[root].append(event.kind)
            timeline.append(dict(case_id=roster[root]["case_id"], kind=event.kind,
                                 at=event.at.astimezone(offset).isoformat()))
    assignments, outcomes, reviews = [], [], []
    for ticket, row in sorted(roster.items(), key=lambda pair: pair[1]["case_id"]):
        alias = row["case_id"]
        arrival = starts[ticket].at.astimezone(offset).isoformat(timespec="minutes")
        assignments.append(dict(case_id=alias, arrival=arrival, segment=row["segment"],
                                person_requested=row["person_requested"]))
        reviews.append(dict(case_id=alias, review=row["review"]))
        history = kinds[ticket]
        outcome = {k: row[k] for k in OBSERVED.split()}
        outcome.update(case_id=alias, escalated="transfer" in history,
                       repeat="linked" in history or "repeat" in history,
                       reopened="reopened" in history and row["resolution_minutes"] is not None)
        # A gap that cannot be attributed to one root affects the whole batch.
        if None in gaps or ticket in gaps or outcome["remedy_evidence"] == "unknown":
            outcome["follow_up"] = "missing"
        outcomes.append(outcome)
    counts.update(problems=len(assignments), repeats=sum(r["repeat"] for r in outcomes),
                  transfers=sum(e["kind"] == "transfer" for e in timeline),
                  unknown=sum(r["follow_up"] == "missing" for r in outcomes))
    require(counts["source"] == counts["accepted"] + counts["excluded"] + counts["incomplete"])
    return assignments, outcomes, reviews, timeline, counts


def build(folder: Path, version: str, parse):
    require(folder.is_dir() and not folder.is_symlink())
    plan = read(folder, "plan")
    _, holdout = private.validate_plan(plan)
    training = read(folder, "training")
    source = read(folder, "source")
    if source["format"] != version:
        raise UnsupportedVersion("unsupported source version")
    require(source["workspace"] == plan["workspace"])
    roster = _evidence(plan, read(folder, "evidence"))
    assigned, service, reviews, timeline, counts = _normalize(plan, roster, parse(source))

    def cases(rows):
        return dict(workspace=plan["workspace"], cases=rows)

    # Check both sides of the contract without evaluating the holdout or
    # exposing outcomes and review labels to the suggestion policy.
    private.freeze(plan, training, cases(assigned))
    rows = [private.observed(a | s) for a, s in zip(assigned, service, strict=True)]
    cal.history(plan["baseline"], {"cases": rows}, holdout)
    return {"plan.json": plan, "training.json": training, "assignments.json": cases(assigned),
            "outcomes.json": cases(service), "reviews.json": cases(reviews),
            "timeline.json": {"events": timeline}, "reconciliation.json": counts}


def main(version, parse, argv=None):
    if argv is None:
        sys.addaudithook(offline)
        argv = sys.argv[1:]
    if len(argv) != 2:
        print("Usage: INPUT_DIR NEW_OUTPUT_DIR", file=sys.stderr)
        return 2
    try:
        folder, output = map(Path, argv)
        files = build(folder, version, parse)
        encoded = {name: canonical(data) + b"\n" for name, data in files.items()}
        require(all(len(content) <= 1 << 20 for content in encoded.values()))
        output.mkdir(mode=0o700)
        for name, content in encoded.items():
            with (output / name).open("xb") as stream:
                stream.write(content)
        print(encoded["reconciliation.json"].decode(), end="")
        return 0
    except UnsupportedVersion:
        message = "unsupported source version"
    except OSError:
        message = "check local files and use a new output directory"
    except (ValueError, TypeError, AttributeError, KeyError, IndexError, OverflowError, RecursionError):
        message = "missing or invalid required field, evidence or case link"
    print("Import rejected. " + message, file=sys.stderr)
    return 2
