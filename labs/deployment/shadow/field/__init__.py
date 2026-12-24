"""Check private preregistration metadata without loading customer records."""
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

from ... import calibration, pilot
from .. import rate

HERE = Path(__file__).parent
TEMPLATE = calibration.read(HERE / "template.json")


class ReviewError(ValueError):
    """A fixed diagnostic safe to show without disclosing a private record."""


def _day(value):
    calibration.matches(value, r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
    return date.fromisoformat(value)


def _aliases(values, fields):
    pilot.fields(values, fields, "record")
    for value in values.values():
        calibration.matches(value, r"[a-z][a-z0-9-]{1,63}")


def check(record, today, *, rehearsal=False, export_plan=None):
    """Return a repeatable commitment. References require separate human review."""
    pilot.fields(record, TEMPLATE, "record")
    plan = record["plan"]
    pilot.fields(plan, TEMPLATE["plan"], "plan")
    if export_plan is not None and pilot.digest(plan) != pilot.digest(export_plan):
        raise ReviewError("Export differs from preregistration")
    calibration.matches(plan["workspace"], r"[a-z][a-z0-9-]{2,31}")
    calibration.matches(plan["authorization"], r"approval-[0-9]{6}")
    if (plan["format"] != TEMPLATE["plan"]["format"]
            or plan["allowed_fields"] != TEMPLATE["plan"]["allowed_fields"]):
        raise ReviewError("Check the expected field list")
    if (record["format"] != TEMPLATE["format"] or record["sampling"] != "all-eligible"
            or plan["follow_up_days"] != 7):
        raise ReviewError("Check the review format, sampling and follow-up")
    calibration.matches(record["queue"], r"[a-z][a-z0-9-]{1,63}")
    calibration.matches(record["revision"], r"[0-9a-f]{40}")
    roles = record["roles"]
    _aliases(roles, TEMPLATE["roles"])
    _aliases(record["references"], TEMPLATE["references"])
    if (roles["reviewer"] in (roles["operator"], roles["approver"], roles["escalation_backup"])
            or roles["operator"] == roles["escalation_backup"]):
        raise ReviewError("Require an independent reviewer and an escalation backup")

    baseline = plan["baseline"]
    _, holdout = calibration.validate_plan(baseline)
    if not set(baseline["segments"]) <= {"normal", "specialist-exception"}:
        raise ReviewError("Check the eligible ticket types")
    if (baseline["source"] == "synthetic") != rehearsal or baseline["gaps"]:
        raise ReviewError("Check source and unresolved evidence gaps")
    if not rehearsal and record["revision"] == "0" * 40:
        raise ReviewError("Record the study revision")
    approved, drilled, expires = map(_day, (
        record["approved_on"], record["drilled_on"], plan["expires"]))
    if not approved <= drilled <= today < expires:
        raise ReviewError("Check approval, drill and expiry dates")
    start = datetime.fromisoformat(f"{holdout}T00:00{baseline['timezone']}")
    expiry = datetime.combine(expires, time.min, timezone.utc)
    if expiry - start < timedelta(days=baseline["days"] + plan["follow_up_days"]):
        raise ReviewError("Approval must cover follow-up")

    limits = plan["extra_tolerances"]
    pilot.fields(limits, TEMPLATE["plan"]["extra_tolerances"], "extra_tolerances")
    for limit in limits.values():
        calibration.integer(limit, 0, 10_000)
    threshold = calibration.integer(plan["minimum_agreement_percent"], 1, 100)
    n = baseline["minimum_cases"]
    # Best possible Wilson lower bound if all n suggestions matched.
    best = rate(n, n)["wilson95_bp"][0]
    return dict(digest=pilot.digest(record), mode="fictional" if rehearsal else "metadata-only",
                minimum_sample_can_meet_agreement=best >= threshold * 100,
                partner_review="unverified", access_granted=False, route="human-only")
