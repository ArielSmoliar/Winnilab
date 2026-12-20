"""Private, fixed-shift baseline calibration for a sanitized support export."""
from collections import Counter, defaultdict
from datetime import date, datetime
from fractions import Fraction
from pathlib import Path
import re

from winnilab import bundle

from .. import pilot
from ..capacity import Job, percentile, schedule
from ..desk import SPECIALIST
from ..simulation import PRIORITY

HERE = Path(__file__).parent
RULES = pilot.read(pilot.HERE / "examples/support.json")["support"]["rules"]
MEASURES = ("throughput", "wait_p50", "wait_p95", "durable_percent", "staff_minutes")
VERSION = "winnilab-support-calibration/1"


def read(path):
    """Follow the incident import boundary. Never echo raw names, keys or values."""
    try:
        with Path(path).open("rb") as stream:
            data = stream.read((1 << 20) + 1)
        if len(data) <= 1 << 20:
            return bundle.decode(data)
    except (OSError, ValueError, RecursionError):
        pass
    raise ValueError("Expected a local UTF-8 JSON file up to 1 MiB with unique fields")


def require(ok, message="Unsupported or missing history fields"):
    if not ok:
        raise ValueError(message)


def fields(obj, names):
    require(type(obj) is dict and set(obj) == set(names.split()))


def integer(value, low, high):
    require(type(value) is int and low <= value <= high)
    return value


def matches(value, pattern):
    require(type(value) is str and re.fullmatch(pattern, value))


def validate_plan(plan):
    fields(plan, "format source authorized_use retention_days gaps timezone train_start "
                 "holdout_start days minimum_cases tolerances workers segments")
    require(plan["format"] == VERSION)
    require(plan["source"] in ("synthetic", "sanitized-helpdesk", "sanitized-warehouse"))
    require(plan["authorized_use"] == "human-baseline-calibration", "Confirm purpose and authority")
    integer(plan["retention_days"], 1, 365)
    gaps = plan["gaps"]
    require(type(gaps) is list and all(x in ("incomplete-follow-up", "missing-shift",
                                             "partial-export") for x in gaps))
    names = plan["segments"]
    require(type(names) is list and names and all(type(n) is str and n in RULES for n in names))
    require(len(set(names)) == len(names))
    fields(plan["workers"], "general specialist")
    for count in plan["workers"].values():
        integer(count, 1, 100)
    fields(plan["tolerances"], " ".join(MEASURES))
    for key, value in plan["tolerances"].items():
        integer(value, 0, 100 if key == "durable_percent" else 1_000_000)
    integer(plan["minimum_cases"], 1, 5000)
    days = integer(plan["days"], 1, 56)
    matches(plan["timezone"], r"[+-](?:(?:0[0-9]|1[0-3]):[0-5][0-9]|14:00)")
    require(plan["timezone"] != "-00:00", "Specify a known UTC offset")
    for key in ("train_start", "holdout_start"):
        matches(plan[key], r"[1-9][0-9]{3}-[0-9]{2}-[0-9]{2}")
    try:
        train, hold = (date.fromisoformat(plan[key]) for key in ("train_start", "holdout_start"))
    except ValueError:
        raise ValueError("Invalid window date") from None
    # Allow every last-day remedy its full seven-day follow-up before validation.
    require((hold-train).days >= days + 7 and train.weekday() == hold.weekday(),
            "Use the same starting weekday and leave seven full days for follow-up")
    return train, hold


def skill(segment):
    return "specialist" if segment in SPECIALIST else "general"


def history(plan, data, start):
    fields(data, "cases")
    rows = data["cases"]
    require(type(rows) is list and 0 < len(rows) <= 5000)
    seen = set()
    for row in rows:
        fields(row, "case_id segment arrival workers touches staff_minutes wait_minutes "
                    "resolution_minutes follow_up reopened repeat escalated")
        matches(row["case_id"], r"c-[0-9]{6}")
        require(row["case_id"] not in seen, "Repeated case alias")
        seen.add(row["case_id"])
        require(row["segment"] in plan["segments"])
        matches(row["arrival"], r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}[+-][0-9]{2}:[0-9]{2}")
        require(row["arrival"].endswith(plan["timezone"]), "Mismatched UTC offset")
        try:
            at = datetime.fromisoformat(row["arrival"])
        except ValueError:
            raise ValueError("Invalid arrival time") from None
        require(0 <= (at.date()-start).days < plan["days"] and at.weekday() < 5
                and 8 <= at.hour < 18, "Arrival outside its operating window")
        integer(row["workers"], 1, 100)
        work = integer(row["staff_minutes"], 0, 600)
        integer(row["touches"], int(work > 0), work)
        require(work or row["resolution_minutes"] is None, "Unserved case cannot have a remedy")
        available = (18-at.hour)*60 - at.minute
        wait = integer(row["wait_minutes"], 0, available)
        require(wait + work <= available, "Expected work within one shift")
        if row["resolution_minutes"] is not None:
            integer(row["resolution_minutes"], wait+1, available)
        require(row["follow_up"] in ("complete", "missing"))
        require(all(type(row[key]) is bool for key in ("reopened", "repeat", "escalated")))
        require(not row["reopened"] or row["resolution_minutes"] is not None)
    return sorted(rows, key=lambda r: (r["arrival"], r["case_id"]))


def project(rows, workers):
    """Repeat whole training shifts, preserving within-day bursts and observed abandonments."""
    shifts = defaultdict(list)
    for row in rows:
        if row["touches"]:
            shifts[row["arrival"][:10]].append(row)
    projected = [row for row in rows if not row["touches"]]
    for day in shifts.values():
        jobs = []
        for row in day:
            at = datetime.fromisoformat(row["arrival"])
            segment = row["segment"]
            jobs.append(Job(row["case_id"], skill(segment), (at.hour-8)*60+at.minute,
                            row["staff_minutes"], 600, PRIORITY[RULES[segment]["severity"]]))
        queue, _ = schedule(jobs, workers, [(0, 600)], 600)
        for row, task in zip(day, jobs, strict=True):
            job = queue[task.key]
            remedy = row["resolution_minutes"]
            if job["status"] != "done":
                remedy = None
            elif remedy is not None:
                remedy += job["wait"] - row["wait_minutes"]
                if remedy > 600 - task.arrival:
                    remedy = None
            projected.append(dict(row, wait_minutes=job["wait"], resolution_minutes=remedy,
                                  staff_minutes=row["staff_minutes"] if job["status"] == "done" else 0))
    return projected


def summarize(rows, segment):
    deadline = RULES[segment]["resolution_minutes"]
    waits = [r["wait_minutes"] for r in rows]
    resolved = [r for r in rows if r["resolution_minutes"] is not None]
    durable = sum(r["resolution_minutes"] <= deadline and not r["reopened"] and not r["repeat"]
                  and r["follow_up"] == "complete" for r in resolved)
    return dict(throughput=len(resolved), wait_p50=percentile(waits, 50),
                wait_p95=percentile(waits, 95), staff_minutes=sum(r["staff_minutes"] for r in rows),
                durable_percent=Fraction(100 * durable, len(rows)) if rows else None)


def fit(rows):
    """Summarize the empirical distribution used by project()."""
    if not rows:
        return None
    service = [row["staff_minutes"] for row in rows if row["touches"]]
    return dict(arrivals_by_hour=dict(sorted(Counter(row["arrival"][11:13] for row in rows).items())),
                service_minutes_p50=percentile(service, 50),
                service_minutes_p95=percentile(service, 95),
                mean_touches=round(sum(r["touches"] for r in rows)/len(rows), 3),
                reopen_rate=round(sum(r["reopened"] for r in rows)/len(rows), 4),
                escalation_rate=round(sum(r["escalated"] for r in rows)/len(rows), 4))


def freeze(plan, training):
    train, _ = validate_plan(plan)
    rows = history(plan, training, train)
    return pilot.digest(dict(plan=plan, training=rows, rules=RULES))


def display(metrics):
    return {k: round(float(v), 4) if isinstance(v, Fraction) else v for k, v in metrics.items()}


def check(plan, training, holdout, commitment):
    require(freeze(plan, training) == commitment, "Frozen plan or training history changed")
    train, hold = validate_plan(plan)
    rows = history(plan, training, train)
    forecast = project(rows, plan["workers"])
    actual = history(plan, holdout, hold)
    require({r["case_id"] for r in rows}.isdisjoint(r["case_id"] for r in actual),
            "Case alias crosses windows")
    changed_skills = {skill(r["segment"]) for r in rows + actual
                      if r["workers"] != plan["workers"][skill(r["segment"])]}
    reports = {}
    for name in plan["segments"]:
        source, predicted, observed = [[r for r in pool if r["segment"] == name]
                                       for pool in (rows, forecast, actual)]
        reasons = []
        missing = [sum(r["follow_up"] == "missing" for r in pool) for pool in (source, observed)]
        if min(len(source), len(observed)) < plan["minimum_cases"]:
            reasons.append("insufficient-sample")
        if any(missing):
            reasons.append("incomplete-follow-up")
        if plan["gaps"]:
            reasons.append("declared-data-gap")
        if skill(name) in changed_skills:
            reasons.append("staffing-mismatch")
        expected, measured = summarize(predicted, name), summarize(observed, name)
        for metric, limit in plan["tolerances"].items():
            a, b = expected[metric], measured[metric]
            if a is None or b is None or abs(a-b) > limit:
                reasons.append(metric)
        reports[name] = dict(training_n=len(source), holdout_n=len(observed),
                             training_missing_follow_up=missing[0], holdout_missing_follow_up=missing[1],
                             fit=fit(source), predicted=display(expected), observed=display(measured),
                             failed_checks=reasons, calibrated=not reasons,
                             suitable_for_staffing_forecast=not reasons and plan["source"] != "synthetic")
    return dict(format=VERSION, synthetic=plan["source"] == "synthetic", segments=reports,
                rollout_authorized=False,
                tolerances=plan["tolerances"], all_calibrated=all(r["calibrated"] for r in reports.values()))
