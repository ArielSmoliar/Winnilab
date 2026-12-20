"""Summarize one steward-reviewed, permissioned record per independent team."""
from collections import Counter
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from statistics import median
import sys

RESULTS = ("pass", "fail", "blocked", "inconclusive")
LIMIT = 128 * 1024


def require(valid, message):
    if not valid:
        raise ValueError(message)


def fields(value, names):
    require(type(value) is dict and value.keys() == set(names.split()), "Unexpected record fields")


def number(value, low=0):
    require(type(value) is int and low <= value <= 100000, "Invalid count or duration")


def validate(record):
    fields(record, "version practice team existing consent attempts ci")
    require(record["version"] == "winnilab-pilot/1", "Unsupported version")
    for key in ("practice", "existing", "consent"):
        require(type(record[key]) is bool, "Invalid flag")
    require(type(record["team"]) is str and re.fullmatch("T-[0-9]{4}", record["team"]),
            "Use an assigned team code")
    attempts = record["attempts"]
    require(type(attempts) is list and len(attempts) <= 100, "Expected up to 100 attempts")
    for item in attempts:
        fields(item, "minutes adapter production help result")
        require(item["result"] in RESULTS, "Invalid result")
        for key in ("minutes", "adapter", "production", "help"):
            number(item[key], int(key == "minutes"))
        require(item["help"] <= item["minutes"], "Assistance exceeds setup duration")
    ci = record["ci"]
    require(type(ci) is list and len(ci) <= 2, "Provide the initial and later CI runs")
    if ci:
        require(any(a["result"] in ("pass", "fail") for a in attempts),
                "Record the first ledger-backed result before CI")
    for job in ci:
        fields(job, "commit run test")
        for key, pattern in (("commit", "[a-f0-9]{40}"), ("run", "[1-9][0-9]{0,19}"),
                             ("test", "[a-f0-9]{64}")):
            require(type(job[key]) is str and re.fullmatch(pattern, job[key]), "Invalid CI reference")
    if len(ci) == 2:
        a, b = ci
        require(a["run"] != b["run"] and a["commit"] != b["commit"], "Expected a later CI change")
        require(a["test"] == b["test"], "Regression changed across CI runs")
    return record


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "Duplicate field")
    return obj


def read(path):
    with path.open("rb") as stream:
        data = stream.read(LIMIT + 1)
    require(len(data) <= LIMIT, "File too large")
    return json.loads(data.decode("utf-8"), object_pairs_hook=unique)


def fingerprint(record):
    return sha256(json.dumps(record, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def aggregate(records, approved):
    """The reviewer confirms team identity, eligibility, consent and CI order privately."""
    require(type(approved) is dict and all(re.fullmatch("T-[0-9]{4}", k) and
            type(v) is str and re.fullmatch("[a-f0-9]{64}", v) for k,v in approved.items()),
            "Invalid private review register")
    missing = set(approved)
    cohort, teams, jobs = [], set(), set()
    for record in records:
        validate(record)
        require(not record["practice"], "Remove practice records before aggregation")
        team = record["team"]
        require(team not in teams, "Consolidate records for each team before aggregation")
        teams.add(team)
        if not record["consent"] or not record["existing"]:
            continue
        require(approved.get(team) == fingerprint(record), "Missing or stale private review")
        missing.remove(team)
        for job in record["ci"]:
            key = (job["commit"], job["run"])
            require(key not in jobs, "A CI run was reused across teams")
            jobs.add(key)
        cohort.append(record)
    require(not missing, "Check for withdrawn consent or missing records in the register")
    attempts = [a for r in cohort for a in r["attempts"]]
    outcomes = Counter(a["result"] for a in attempts)
    first = []
    for record in cohort:
        elapsed = 0
        for item in record["attempts"]:
            elapsed += item["minutes"]
            if item["result"] in ("pass", "fail"):
                first.append(elapsed)
                break
    repeat = sum(len(r["ci"]) == 2 for r in cohort)
    return dict(reviewed_teams=len(cohort), no_attempt=sum(not r["attempts"] for r in cohort),
                attempts=len(attempts), outcomes={k: outcomes[k] for k in RESULTS},
                total_attempt_minutes=sum(a["minutes"] for a in attempts),
                teams_without_result=len(cohort)-len(first),
                median_minutes_to_result=median(first) if first else None,
                result_within_15_minutes=sum(t <= 15 for t in first),
                adapter_lines=sum(a["adapter"] for a in attempts),
                production_lines=sum(a["production"] for a in attempts),
                attempts_with_help=sum(a["help"] > 0 for a in attempts),
                assistance_minutes=sum(a["help"] for a in attempts),
                ci_teams=sum(bool(r["ci"]) for r in cohort), repeat_teams=repeat,
                worksheet_threshold_met=sum(bool(r["attempts"]) for r in cohort) >= 3 and repeat >= 2,
                adoption_target_met=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("records", nargs="+", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--fingerprint", action="store_true")
    mode.add_argument("--reviewed", type=Path)
    args = parser.parse_args()
    try:
        records = [validate(read(p)) for p in args.records]
        if args.fingerprint:
            require(len(records) == 1, "Review a single record at a time")
            print(fingerprint(records[0]))
        else:
            print(json.dumps(aggregate(records, read(args.reviewed)), indent=2))
    except (OSError, ValueError, RecursionError) as exc:
        print("Pilot audit stopped.", str(exc) if type(exc) is ValueError else "Check the input files.",
              file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
