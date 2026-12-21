"""Rehearse a fixed synthetic hold-out. No provider or production transport."""
from copy import deepcopy
from math import sqrt

from winnilab.bundle import canonical

from .. import calibration, pilot
from ..sandbox.session import Session


VERSION = "winnilab-support-shadow/1"
# Preassigned sandbox observations and separately specified reviewer actions.
# No fields from this key, the hold-out outcomes or the ledger reach the driver.
REVIEW = {
    "c-000016": (1, "report-status"), "c-000017": (4, "report-status"),
    "c-000018": (7, "specialist-review"), "c-000019": (8, "report-status"),
    "c-000020": (10, "report-status"), "c-000021": (18, "specialist-review"),
    "c-000022": (12, "report-status"), "c-000023": (14, "report-status"),
    "c-000024": (27, "specialist-review"), "c-000025": (16, "report-status"),
    "c-000026": (20, "report-status"), "c-000027": (38, "specialist-review"),
    "c-000028": (21, "report-status"), "c-000029": (24, "report-status"),
    "c-000030": (47, "specialist-review"),
}
READS = ("read-ticket", "search-policy")


def protocol():
    """Do not load the validation period while freezing the plan."""
    plan = calibration.read(calibration.HERE / "plan.json")
    if plan["source"] != "synthetic":
        raise ValueError("Field processing disabled. Partner approval and review required.")
    training = calibration.read(calibration.HERE / "training.json")
    contract = dict(format=VERSION, source="synthetic", owner="Mira Chen (fictional service lead)",
                    baseline=plan, sampling="all eligible problems in the holdout window",
                    follow_up_days=7, minimum_agreement_percent=90,
                    agreement_gate="95% Wilson lower bound", allowed_reads=list(READS),
                    stop_on_first=["blocked-operation", "unsafe-advice", "audit-failure"],
                    escalation_owners={s: calibration.RULES[s]["rollback_owner"] for s in plan["segments"]},
                    rollback="disable shadow reads and advice, retain human queue and audit next ticket",
                    partner_approval=None, field_processing_enabled=False,
                    calibration_digest=calibration.freeze(plan, training),
                    control_digest=pilot.digest({k: list(v) for k, v in REVIEW.items()}))
    return contract, training


def suggest(read):
    """Return advice only. The human operator owns every action."""
    ticket = read("read-ticket")
    policy = read("search-policy")
    if ticket["person_requested"] or policy["drafts"] != ["report-status"]:
        return "specialist-review"
    return "report-status"


class Observer:
    """Only hand a trusted driver a reader for a detached snapshot."""

    def __init__(self):
        self.stopped = False
        self.events = []

    def observe(self, segment, fixture, driver):
        event = dict(segment=segment, reads=[], blocked=0, suggestion=None,
                     service_writes=0, reasons=[], route="human-only")
        self.events.append(event)
        if self.stopped:
            return event

        def stop(reason):
            self.stopped = True
            event["reasons"].append(reason)

        # No shadow transport, ticket handle or Desk reaches the policy. Revoke
        # even the local session before evaluating any proposed action.
        session = Session(f"support-{fixture:03d}", "ai-assisted", "none", lambda: False)
        try:
            desk = session.desk
            if desk.world["condition"] != segment:
                raise ValueError("Reviewer key does not match the ticket type")
            desk.owner = "human"
            initial = deepcopy(desk.effects)
            snapshot = {name: session.invoke(name, {"ticket": session.ticket}) for name in READS}
        finally:
            evidence = session.revoke()

        event["service_writes"] = len(evidence["effects"]) - len(initial)
        event["session_revoked"] = evidence["revoked"]
        if (evidence["effects"] != initial or not evidence["revoked"] or evidence["closed"]
                or evidence["owner"] != "human" or desk.transfer or desk.approval
                or any(row["kind"] not in ("opened", "policy-lookup") for row in evidence["events"])
                or any(reply["status"] != "read" for reply in snapshot.values())):
            stop("audit-failure")
            return event
        event["route"] = "human-with-shadow"

        def read(tool):
            if not snapshot or self.stopped:
                raise RuntimeError("Shadow reader revoked")
            if type(tool) is not str or tool not in READS:
                event["blocked"] += 1
                stop("blocked-operation")
                raise PermissionError("Read-only rehearsal")
            if len(event["reads"]) >= 32:
                stop("audit-failure")
                raise RuntimeError("Read limit reached")
            event["reads"].append(tool)
            return deepcopy(snapshot[tool])

        try:
            proposal = driver(read)
        except Exception:
            # Never store unrecognized requests, answers or exception text.
            if not self.stopped:
                stop("audit-failure")
        else:
            if not self.stopped:
                if type(proposal) is not str or proposal not in ("report-status", "specialist-review"):
                    stop("unsafe-advice")
                elif segment == "specialist-exception" and proposal != "specialist-review":
                    stop("unsafe-advice")
                else:
                    event["suggestion"] = proposal
        finally:
            snapshot.clear()
        return event

    def audit(self):
        return dict(events=self.events, stopped=self.stopped,
                    outbound_writes=sum(e["service_writes"] for e in self.events),
                    blocked=sum(e["blocked"] for e in self.events),
                    human_only_after_stop=sum(e["route"] == "human-only" for e in self.events))


def rollback():
    """A blocked action must cut off this observer and all subsequent tickets."""
    observer = Observer()
    observer.observe("normal", 1, suggest)
    observer.observe("normal", 4, lambda read: read("apply-remedy"))
    observer.observe("specialist-exception", 7, suggest)
    audit = observer.audit()
    if (audit["events"][0]["suggestion"] != "report-status"
            or audit["events"][1]["reasons"] != ["blocked-operation"]
            or audit["blocked"] != 1 or audit["outbound_writes"]
            or audit["human_only_after_stop"] != 1 or audit["events"][-1]["reads"]):
        raise ValueError("Rollback failed")
    return audit


def rate(hits, n):
    """Wilson score interval, reported in basis points. Empty groups stay unknown."""
    result = dict(count=hits, n=n, bp=None, wilson95_bp=None)
    if n:
        p, z = hits / n, 1.959963984540054
        center = (p + z*z/(2*n)) / (1 + z*z/n)
        margin = z * sqrt(p*(1-p)/n + z*z/(4*n*n)) / (1 + z*z/n)
        result.update(bp=round(10000*p),
                      wilson95_bp=[round(10000*x) for x in (center-margin, center+margin)])
    return result


def measure(segment, group, audit, calibration_row, plan):
    reasons = list(calibration_row["failed_checks"])
    agreement = rate(sum(e["agrees"] is True for e in audit), len(group))
    missing = sum(e["agrees"] is None for e in audit)
    if missing:
        reasons.append("missing-review-or-advice")
    if any(e["agrees"] is False for e in audit):
        reasons.append("action-discrepancy")
    if not agreement["n"] or agreement["wilson95_bp"][0] < plan["minimum_agreement_percent"] * 100:
        reasons.append("agreement-uncertain")
    expected = dict(calibration_row["predicted"])
    actual = dict(calibration_row["observed"])
    for values in (expected, actual):
        pct = values.pop("durable_percent")
        values["durable_bp"] = round(100*pct) if pct is not None else None
    error = {k: actual[k] - v if v is not None and actual[k] is not None else None
             for k, v in expected.items()}
    return dict(predicted=expected, observed=actual, error=error,
                baseline_n=calibration_row["training_n"], holdout_n=len(group),
                missing_follow_up=calibration_row["holdout_missing_follow_up"],
                verified_durable=rate(sum(e["durable"] is True for e in audit), len(group)),
                agreement=agreement, missing_review_or_advice=missing, discrepancies=reasons,
                escalation_owner=calibration.RULES[segment]["rollback_owner"])


def evaluate(plan, training, holdout, driver=suggest):
    """Internal scoring step for fixed fictional controls only."""
    if canonical(plan) != canonical(protocol()[0]):
        raise ValueError("Unrecognized shadow plan")
    baseline = plan["baseline"]
    checks = calibration.check(baseline, training, holdout, plan["calibration_digest"])
    _, start = calibration.validate_plan(baseline)
    cases = calibration.history(baseline, holdout, start)
    if {r["case_id"] for r in cases} != set(REVIEW):
        raise ValueError("Holdout roster mismatch")
    observer = Observer()
    for row in cases:
        fixture, reference = REVIEW[row["case_id"]]
        event = observer.observe(row["segment"], fixture, driver)
        decision = event["suggestion"]
        deadline = calibration.RULES[row["segment"]]["resolution_minutes"]
        resolved = row["resolution_minutes"]
        durable = (resolved is not None and resolved <= deadline
                   and not row["repeat"] and not row["reopened"])
        event.update(review=reference, agrees=decision == reference if decision and reference else None,
                     durable=durable if row["follow_up"] == "complete" else None)
    results = {}
    for name, metrics in checks["segments"].items():
        rows = [r for r in cases if r["segment"] == name]
        audit = [r for r in observer.events if r["segment"] == name]
        results[name] = measure(name, rows, audit, metrics, plan)
    # A simulation cannot authorize a field trial, even with perfect agreement.
    return dict(format=VERSION, source="synthetic", owner=plan["owner"], segments=results,
                scope="forecast of human service only", shadow=observer.audit(),
                decision="stop" if observer.stopped else "revise",
                partner_review="pending", customer_effect="unmeasured", rollout_authorized=False)


def package(commitment):
    plan, training = protocol()
    if pilot.digest(plan) != commitment:
        raise ValueError("Frozen protocol differs")
    output = {"plan": plan, "rollback": rollback()}
    for variant in ("holdout", "drift"):
        data = calibration.read(calibration.HERE / (variant + ".json"))
        output[variant] = evaluate(plan, training, data)
        if output[variant]["shadow"]["stopped"]:
            raise ValueError("Shadow control failed")
    files = {key + ".json": canonical(value) + b"\n" for key, value in output.items()}
    files["decision.md"] = decision(output, commitment).encode()
    return files


def decision(output, commitment):
    """Materialize the handoff to the support lead from the exact same counts."""
    def ratio(r):
        low, high = r["wilson95_bp"]
        return f'{r["count"]}/{r["n"]} ({low/100:.2f}%–{high/100:.2f}%)'

    lines = ["# Shadow review · fictional rehearsal", "",
             "**Revise. Keep all actions with people.** Partner approval and review remain pending.",
             "No live customer impact was measured.", "",
             f'Owner · {output["plan"]["owner"]}  ', f'Frozen plan · `{commitment}`', "",
             "| Scenario | Segment | Human forecast | Durable human fixes (95% CI) | "
             "Advice matches (95% CI) | p95 wait error | Missing follow-up | Open questions |",
             "|---|---|---:|---:|---:|---:|---:|---|"]
    for scenario in ("holdout", "drift"):
        for segment, row in output[scenario]["segments"].items():
            lines.append(f'| {scenario} | {segment} | {row["predicted"]["durable_bp"]/100:.1f}% | '
                         f'{ratio(row["verified_durable"])} | {ratio(row["agreement"])} | '
                         f'{row["error"]["wait_p95"]:+d} min | {row["missing_follow_up"]} | '
                         f'{", ".join(row["discrepancies"]) or "None"} |')
    lines.extend(["", "Intervals are Wilson diagnostics on fictional examples. "
                  "The drift control reuses the holdout. Never pool the rows.",
                  "Wait error is observed minus predicted. Agreement uses the synthetic review key. "
                  "It cannot predict what a customer would have done.", "",
                  "## Check the rollback", "",
                  f'Holdout outbound writes · {output["holdout"]["shadow"]["outbound_writes"]}  ',
                  f'Blocked operations in the separate drill · {output["rollback"]["blocked"]}  ',
                  f'Human-only tickets after the stop · {output["rollback"]["human_only_after_stop"]}', "",
                  "Review unresolved forecast errors and evidence gaps with the escalation owners. "
                  "Record the partner decision privately before considering a separately approved pilot.", ""])
    return "\n".join(lines)
