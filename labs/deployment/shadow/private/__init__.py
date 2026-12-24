"""Local, read-only support export v1. Only the fixed offline policy runs."""
from datetime import date, datetime, timezone

from winnilab.bundle import canonical

from ... import calibration as cal, pilot
from ...calibration import fields, integer, matches, require
from .. import measure, rate, rollback, suggest

VERSION = "winnilab-private-shadow/1"
ARRIVAL = "case_id segment arrival person_requested"
SERVICE = ("workers touches staff_minutes wait_minutes resolution_minutes follow_up "
           "reopened repeat escalated remedy_evidence")
APPROVED = sorted((ARRIVAL + " " + SERVICE + " review").split())
ACTIONS = ("report-status", "specialist-review")


def validate_plan(plan):
    fields(plan, "format workspace authorization expires allowed_fields baseline "
                 "follow_up_days minimum_agreement_percent extra_tolerances")
    require(plan["format"] == VERSION)
    matches(plan["workspace"], r"[a-z][a-z0-9-]{2,31}")
    matches(plan["authorization"], r"approval-[0-9]{6}")
    matches(plan["expires"], r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
    expires = date.fromisoformat(plan["expires"])
    require(datetime.now(timezone.utc).date() < expires)
    require(plan["allowed_fields"] == APPROVED)
    integer(plan["follow_up_days"], 7, 7)
    integer(plan["minimum_agreement_percent"], 1, 100)
    fields(plan["extra_tolerances"], "repeat_bp service_miss_bp")
    for value in plan["extra_tolerances"].values():
        integer(value, 0, 10000)
    windows = cal.validate_plan(plan["baseline"])
    require((expires - windows[1]).days >= plan["baseline"]["days"] + plan["follow_up_days"])
    require(set(plan["baseline"]["segments"]) <= {"normal", "specialist-exception"})
    return windows


def roster(plan, data, columns):
    fields(data, "workspace cases")
    require(data["workspace"] == plan["workspace"])
    require(type(data["cases"]) is list and 0 < len(data["cases"]) <= 5000)
    rows = {}
    for row in data["cases"]:
        fields(row, columns)
        alias = row["case_id"]
        matches(alias, r"c-[0-9]{6}")
        require(alias not in rows)
        if "person_requested" in row:
            require(type(row["person_requested"]) is bool)
        rows[alias] = row
    return rows


def observed(row):
    """Map independently verified service to the existing human model."""
    data = dict(row)
    data.pop("person_requested")
    evidence = data.pop("remedy_evidence")
    require(evidence in ("service-ledger", "no-remedy", "unknown"))
    require((data["resolution_minutes"] is not None) == (evidence == "service-ledger"))
    require(data["follow_up"] in ("complete", "missing"))
    if evidence == "unknown":
        data["follow_up"] = "missing"
    return data


def proposals(assignments):
    # No provider, plugin, service client or callable from input. Supply only
    # the two permitted facts available at arrival, before opening outcomes.
    choices = {}
    for alias, row in assignments.items():
        drafts = ["report-status"] if row["segment"] == "normal" else []
        facts = {"read-ticket": {"person_requested": row["person_requested"]},
                 "search-policy": {"drafts": drafts}}
        action = suggest(facts.__getitem__)
        require(action in ACTIONS)
        require(not (row["person_requested"] or not drafts) or action == "specialist-review")
        choices[alias] = action
    return choices


def freeze(plan, training, assignments):
    """Validate the split and bind the pre-outcome advice to the plan."""
    train, hold = validate_plan(plan)
    source = roster(plan, training, ARRIVAL + " " + SERVICE)
    pending = roster(plan, assignments, ARRIVAL)
    require(source.keys().isdisjoint(pending))
    base = plan["baseline"]
    cal.history(base, {"cases": [observed(r) for r in source.values()]}, train)
    # Check assignment timestamps and segments with the same shift rules
    # as training, without reading any outcome or treating stubs as evidence.
    stubs = [dict(case_id=k, arrival=r["arrival"], segment=r["segment"], workers=1,
                  staff_minutes=0, wait_minutes=0, touches=0, resolution_minutes=None,
                  follow_up="missing", repeat=False, reopened=False, escalated=False)
             for k, r in pending.items()]
    cal.history(base, {"cases": stubs}, hold)
    choices = proposals(pending)
    digest = pilot.digest(dict(plan=plan, training=training, assignments=assignments,
                               rules=cal.RULES, suggestions=choices))
    return digest, choices


def rates(rows, segment):
    deadline = cal.RULES[segment]["resolution_minutes"]
    return {
        "repeat_bp": rate(sum(r["repeat"] for r in rows), len(rows)),
        "service_miss_bp": rate(sum(r["resolution_minutes"] is None or
                                    r["resolution_minutes"] > deadline for r in rows), len(rows)),
    }


def evaluate(plan, training, assignments, commitment, outcomes, reviews):
    digest, choices = freeze(plan, training, assignments)
    require(commitment == digest)
    baseline = plan["baseline"]
    service = roster(plan, outcomes, "case_id " + SERVICE)
    key = roster(plan, reviews, "case_id review")
    require(choices.keys() == service.keys() == key.keys())
    source = {"cases": [observed(r) for r in training["cases"]]}
    actual, audit = [], []
    for row in assignments["cases"]:
        alias, segment = row["case_id"], row["segment"]
        label = key[alias]["review"]
        require(label is None or label in ACTIONS)
        require(label != "specialist-review" or choices[alias] == label, "Mandatory referral missed")
        record = observed(row | service[alias])
        actual.append(record)
        remedy = record["resolution_minutes"]
        if remedy is not None:
            integer(remedy, 1, 600)
        durable = (remedy is not None and remedy <= cal.RULES[segment]["resolution_minutes"]
                   and not record["repeat"] and not record["reopened"])
        audit.append(dict(case_id=alias, segment=segment, suggestion=choices[alias], review=label,
                          agrees=None if label is None else label == choices[alias],
                          durable=durable if record["follow_up"] == "complete" else None))
    checks = cal.check(baseline, source, {"cases": actual}, cal.freeze(baseline, source))
    start, _ = cal.validate_plan(baseline)
    projected = cal.project(cal.history(baseline, source, start), baseline["workers"])
    results = {}
    for segment, check in checks["segments"].items():
        group = [r for r in actual if r["segment"] == segment]
        events = [r for r in audit if r["segment"] == segment]
        result = measure(segment, group, events, check, plan)
        predicted = rates([r for r in projected if r["segment"] == segment], segment)
        measured = rates(group, segment)
        result["observed_rates"] = measured
        result["training_missing_follow_up"] = check["training_missing_follow_up"]
        for name, tolerance in plan["extra_tolerances"].items():
            a, b = predicted[name]["bp"], measured[name]["bp"]
            result["predicted"][name], result["observed"][name] = a, b
            error = None if None in (a, b) else b - a
            result["error"][name] = error
            if error is None or abs(error) > tolerance:
                result["discrepancies"].append(name)
        results[segment] = result
    failed = any(r["discrepancies"] for r in results.values())
    summary = dict(assigned=len(choices), unknown=sum(e["durable"] is None for e in audit),
                   status="withhold" if failed else "within-margins")
    report = dict(format=VERSION, commitment=digest, source=baseline["source"],
                  evidence_digest=pilot.digest([outcomes, reviews]), segments=results,
                  assignments=audit, summary=summary, built_in_rollback=rollback(),
                  route="human-only", partner_review="pending", rollout_authorized=False,
                  ai_effects="unmeasured")
    return canonical(report) + b"\n", summary
