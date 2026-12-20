"""Review M22 adoption privately alongside the original M15 worksheets."""
import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import median
import sys

import audit

STEPS = ("failure", "export", "first_ci", "later_ci")
FIXES = {
    "install": "Simplify environment setup",
    "adapter": "Document missing agent connections",
    "reproduce": "Show how to verify the fault reached the service",
    "export": "Make the regression export easier to find",
    "ci": "Improve the first CI workflow and diagnostics",
    "reuse": "Explain how to rerun the saved test after a change",
    "time": "Shorten the initial exercise",
    "other": "Review unclassified blockers privately",
}


def validate(entry):
    audit.fields(entry, "version worksheet minutes status reason change")
    audit.require(entry["version"] == "winnilab-adoption/1", "Unsupported version")
    row = audit.validate(entry["worksheet"])
    times = entry["minutes"]
    audit.fields(times, " ".join(STEPS))
    prev = 1
    for step in STEPS:
        elapsed = times[step]
        if elapsed is not None:
            audit.require(type(elapsed) is int and prev is not None and
                          prev <= elapsed,
                          "Expected ordered, consecutive milestones")
        prev = elapsed
    if times["failure"] is not None:
        # Each active duration was rounded up separately. For n attempts the
        # first possible end minute is 1 + sum(minutes - 1), even with no pauses.
        earliest = 1
        for attempt in row["attempts"]:
            earliest += attempt["minutes"] - 1
            if attempt["result"] in ("pass", "fail"):
                break
        else:
            raise ValueError("A reproduced fault requires a ledger result")
        audit.require(times["failure"] >= earliest, "Failure predates the first ledger result")
    audit.require(len(row["ci"]) == sum(times[s] is not None for s in STEPS[2:]),
                  "Reconcile CI dates and jobs")
    status = entry["status"]
    audit.require(status in ("pending", "blocked", "abandoned", "returned"), "Invalid status")
    stopped = status in ("blocked", "abandoned")
    audit.require((type(entry["reason"]) is str and entry["reason"] in FIXES)
                  if stopped else entry["reason"] is None, "Check the stopping reason")
    returned = len(row["ci"]) == 2
    audit.require(returned == (status == "returned"), "Check return status")
    audit.require(entry["change"] in ("application", "policy") if returned
                  else entry["change"] is None, "Check the later change")
    return row


def confirmation(entry):
    """Bind a separate reviewer decision to this exact pair of CI records."""
    audit.require(entry["status"] == "returned", "Only a return can be confirmed")
    return audit.fingerprint({"decision": "independently-reviewed-return/1", "entry": entry})


def report(entries, reviews, second):
    rows = [validate(e) for e in entries]
    audit.require(type(reviews) is dict and type(second) is dict, "Expected a private review register")
    cohort = [e for e in entries if e["worksheet"]["consent"] and e["worksheet"]["existing"]]
    approved = {}
    independent = set()
    for entry in cohort:
        row = entry["worksheet"]
        team = row["team"]
        digest = audit.fingerprint(entry)
        audit.require(reviews.get(team) == digest, "Missing or stale organizer review")
        if team in second:
            audit.require(second[team] == confirmation(entry),
                          "Unexpected or stale independent CI review")
            independent.add(team)
        approved[team] = audit.fingerprint(row)
    audit.require(second.keys() <= reviews.keys() == approved.keys(), "Check withdrawals and missing records")
    summary = audit.aggregate(rows, approved)
    started = len(cohort) - summary["no_attempt"]
    stops = Counter(e["reason"] for e in cohort if e["reason"])
    times = [e["minutes"]["first_ci"] for e in cohort if e["minutes"]["first_ci"] is not None]
    return {
        "eligible_teams": len(cohort),
        "setup_started": started,
        "attempts": summary["attempts"],
        "attempt_results": summary["outcomes"],
        "reproduced_failure": sum(e["minutes"]["failure"] is not None for e in cohort),
        "exported_regression": sum(e["minutes"]["export"] is not None for e in cohort),
        "first_ci": len(times),
        "median_elapsed_minutes_to_first_ci": median(times) if times else None,
        "first_ci_minutes": {"0-15": sum(t <= 15 for t in times),
                             "16-60": sum(15 < t <= 60 for t in times),
                             "over_60": sum(t > 60 for t in times)},
        "stopped_teams": {s: sum(e["status"] == s for e in cohort)
                          for s in ("blocked", "abandoned")},
        "pending_teams": sum(e["status"] == "pending" for e in cohort),
        "fixes_by_teams_affected": [
            {"reason": k, "teams": stops[k], "action": FIXES[k]}
            for k in sorted(stops, key=lambda k: (-stops[k], k))],
        "awaiting_independent_review": summary["repeat_teams"] - len(independent),
        "verified_repeat_teams": len(independent),
        "adoption_target_met": started >= 3 and len(independent) >= 2,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("entries", nargs="+", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--fingerprint", action="store_true")
    mode.add_argument("--reviewed", type=Path)
    mode.add_argument("--confirm-return", action="store_true",
                      help="Confirm the later change and the matching regression after private review.")
    parser.add_argument("--independent", type=Path)
    args = parser.parse_args()
    try:
        entries = [audit.read(path) for path in args.entries]
        if args.fingerprint or args.confirm_return:
            audit.require(args.independent is None, "Use independent reviews with --reviewed")
            audit.require(len(entries) == 1, "Review one entry at a time")
            row = validate(entries[0])
            audit.require(not row["practice"] and row["existing"] and row["consent"],
                          "Review eligible, consenting teams only")
            print(confirmation(entries[0]) if args.confirm_return else audit.fingerprint(entries[0]))
        else:
            second = audit.read(args.independent) if args.independent else {}
            print(json.dumps(report(entries, audit.read(args.reviewed), second), indent=2))
    except (OSError, ValueError, RecursionError) as exc:
        print("Adoption review stopped.", str(exc) if type(exc) is ValueError
              else "Check the input files.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
