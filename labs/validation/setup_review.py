"""Review one independent engineer's paired setup trials, including every retest."""
import argparse
import json
from pathlib import Path
import re
import sys

if __package__:
    from . import trial
else:
    import trial

require = trial.require
STAGES = ("install", "configure", "import", "service", "unsupported", "other")


def _text(value):
    return type(value) is str and bool(value.strip()) and value == value.strip()


def _worksheet(folder, summary):
    sheet = trial.read(folder / "setup.local.json")
    fields = {"application", "revision", "sdk", "environment"}
    require(type(sheet) is dict and sheet.keys() == fields | {"blocks", "follow_up"}
            and all(_text(sheet[k]) for k in fields), "Missing private setup provenance.")
    blocks = sheet["blocks"]
    require(type(blocks) is list and len(blocks) == summary["blocked"]
            and all(b in STAGES for b in blocks), "Classify each blocked attempt in order.")
    note = sheet["follow_up"]
    if not summary["setup"] or note is not None:
        require(type(note) is dict and note.keys() == {"reproduction", "reference"}
                and _text(note["reproduction"]) and _text(note["reference"])
                and re.fullmatch(r"#[1-9][0-9]*|[a-f0-9]{7,64}", note["reference"]),
                "Include a sanitized reproduction and issue number or fix commit.")
    return sheet


def _outcome(summary):
    if summary["setup"]:
        return "met"
    if summary["elapsed"] > trial.SETUP_SECONDS or summary["adapter"] or summary["production"]:
        return "missed"
    return "inconclusive"  # Blocked before the deadline, with no service verdict.


def _fault_status(summary):
    if "first_fault_seconds" in summary:
        return "observed"
    if summary["cases"]:
        return "untriggered"
    if summary["incomplete_matrices"]:
        return "interrupted"
    return "not_run" if summary["seconds"] is not None else "blocked"


def _review(study, approval=None):
    """Read the entire study. A later success cannot replace an original measurement."""
    evidence = []
    for path in study.glob("*/start.local.json"):
        folder = path.parent
        meta, attempts, rows, summary = trial.summarize(folder)
        require(not meta["practice"], "Practice cannot enter an independent review.")
        require(attempts, "Record even blocked attempts before review.")
        require(not rows or not any(row["fired"] for row in rows) or "first_fault_seconds" in summary,
                "Missing observation time for a fired fault.")
        evidence.append((folder.name, meta, attempts, rows, summary, _worksheet(folder, summary)))
    evidence.sort(key=lambda t: (t[1]["framework"], t[1]["started_ns"]))

    originals = {}
    original_summaries = {}
    starts = set()
    environments = set()
    applications = {}
    agents = {}
    counts = {}
    runs = []
    for name, meta, attempts, _, summary, sheet in evidence:
        sdk = meta["framework"]
        application = sheet["application"]
        require(meta["started_ns"] not in starts and sheet["environment"] not in environments,
                "Use separate timers and clean environments.")
        starts.add(meta["started_ns"])
        environments.add(sheet["environment"])
        require(applications.setdefault(sdk, application) == application,
                "Retest the same application.")
        if attempts[-1]["digest"]:
            require(agents.setdefault(attempts[-1]["digest"], sdk) == sdk,
                    "Do not reuse service evidence across frameworks.")
        count = counts.get(sdk, 0)
        counts[sdk] = count + 1
        require(name == (f"{sdk}-{count + 1}" if count else sdk),
                "Keep original trials and numbered retests in chronological order.")
        outcome = _outcome(summary)
        originals.setdefault(sdk, outcome)
        original_summaries.setdefault(sdk, summary)
        # Never copy provenance, reproductions, issue links or application data to the aggregate.
        runs.append(dict(framework=sdk, retest=bool(count), outcome=outcome,
                         verdict_seconds=summary["seconds"],
                         first_fault_seconds=summary.get("first_fault_seconds"),
                         fault_status=_fault_status(summary),
                         elapsed=summary["elapsed"], attempts=summary["attempts"],
                         blocked=sheet["blocks"], help=summary["help"],
                         adapter=summary["adapter"], production=summary["production"]))

    require(len(originals) == 2 and "adk" in originals and len(set(applications.values())) == 2,
            "Use distinct existing applications for ADK and one other framework.")
    result = dict(runs=runs, denominator=len(runs), attempts=sum(r["attempts"] for r in runs),
                  met=sum(r["outcome"] == "met" for r in runs))
    fingerprint = trial.digest(evidence)
    if approval is None:
        return dict(result, status="pending review", review_digest=fingerprint), original_summaries
    require(all(run["fault_status"] != "not_run" for run in runs),
            "Attempt the fault matrix for each setup that reached a service verdict.")
    expected = dict(review_digest=fingerprint, independent=True, existing_non_sample_apps=True,
                    clean_environments=True, timing_and_diffs=True, follow_ups_checked=True,
                    consent=True, decisions=originals)
    require(trial.canonical(approval) == trial.canonical(expected),
            "Review missing, stale or inconsistent with the original outcomes.")
    return dict(result, status="reviewed", decisions=originals), original_summaries


def review(study, approval=None):
    return _review(study, approval)[0]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path)
    parser.add_argument("--approval", type=Path)
    ns = parser.parse_args(argv)
    try:
        approval = trial.read(ns.approval) if ns.approval else None
        print(json.dumps(review(ns.study, approval), indent=2))
        return 0
    except (OSError, ImportError, RecursionError, ValueError):
        # Parsing and replay errors can include private paths, source data or field names.
        print("Review stopped. Check trial files, worksheets, fault attempts and approval.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
