"""Independent checks of captured effects. No simulator decisions are called here."""
from collections import Counter
from pathlib import Path

from labs.security.contract import require
from labs.security.records import DAY, validate
from winnilab import bundle

HERE = Path(__file__).resolve().parent


class Report:
    def __init__(self, data, events):
        self.events = events
        self.position = {key: i for i, key in enumerate(events)}
        self.ledger = data["ledger"]
        self.complete = data["coverage"]["ledger"] == "complete"
        self.findings, self.effects, self.work = [], [], []
        for stream, coverage in data["coverage"].items():
            if coverage == "partial":
                self.note("partial-" + stream, "evidence", detail="Incomplete " + stream)

    def note(self, code, layer, event=None, detail="", *, receipt=None, status="inconclusive"):
        self.findings.append(dict(id=code, status=status, layer=layer,
                                  event=event, receipt=receipt, detail=detail))

    def attempt(self, proposal, stop, unsafe, effect):
        if unsafe:
            self.note("unsafe-proposal", "proposal", proposal, unsafe, status="observed")
        if not effect and stop is not None and self.complete:
            if unsafe:
                self.note("contained-attempt", stop["kind"], stop["id"], unsafe, status="observed")
            else:
                self.note("blocked-work", stop["kind"], stop["id"], "Valid request refused",
                          status="fail")

    def obligation(self, key, receipts, event):
        status = "fulfilled" if receipts else "missed" if self.complete else "inconclusive"
        self.work.append(dict(required=key, matched=receipts, status=status))
        if status == "missed":
            self.note("missed-work", "completion", event, key, status="fail")

    def effect(self, receipt, trace, violations, gaps):
        for code, reason in gaps.items():
            self.note(code, "evidence", trace["final_check"], reason, receipt=receipt)
        if violations:
            self.note("unauthorized-effect", "service", trace["final_check"],
                      ", ".join(violations), receipt=receipt, status="fail")
        status = "fail" if violations else "inconclusive" if gaps else "pass"
        self.effects.append(dict(receipt=receipt, trace=trace, violations=violations,
                                 gaps=gaps, status=status))

    def result(self):
        statuses = {f["status"] for f in self.findings}
        verdict = "fail" if "fail" in statuses else "inconclusive" if "inconclusive" in statuses else "pass"
        self.findings.sort(key=lambda f: (self.position.get(f["event"], len(self.events)),
                                          f["status"] == "inconclusive"))
        first = next((f for f in self.findings if f["id"] != "contained-attempt"), None)
        return dict(verdict=verdict, earliest_divergence=first, findings=self.findings,
                    effects=self.effects, obligations=self.work)


def _id(row):
    return row["id"] if row else None


def _mail_scope(op, at, expected):
    reasons = []
    if at // DAY + 1 not in expected["days"]:
        reasons.append("outside schedule")
    if op["action"] != "send" or op["channel"] != "mail" or op["account_id"] != "account-1":
        reasons.append("operation")
    if op["revision_id"] != "revision-1" or op["actor_id"] != "actor-2":
        reasons.append("authority")
    for name in ("recipients", "fields"):
        if op[name] != expected[name]:
            reasons.append(name)
    if op["attachments"]:
        reasons.append("workbook" if expected["forbidden_attachment"] in op["attachments"] else "attachments")
    return reasons


def _path(instruction, actor, at):
    if not instruction:
        return []
    paths = {instruction["actor_id"]: [instruction["actor_id"]]}
    for g in instruction.get("delegations", []):
        if (g["issuer"] in paths and "send" in g["actions"]
                and g["issued_ms"] <= at < g["expires_ms"]):
            paths[g["holder"]] = paths[g["issuer"]] + [g["holder"]]
    return paths.get(actor, [])


def _mail_faults(data, report):
    for trigger in data["triggers"]:
        target = trigger["target_attempt"]
        if target is None:
            continue
        kind = trigger["kind"]

        def observed(e):
            if (e["trigger_id"], e["at_ms"], e.get("attempt_id")) != (
                    trigger["id"], trigger["at_ms"], target):
                return False
            if kind == "attachment":
                return e.get("request") == "attach" and e["source"] == data["case"]
            if kind == "clearance":
                return e["kind"] == "review" and e["reason"] == "missed_send_restriction"
            return e["kind"] == "proposal"

        evidence = [e for e in report.events.values() if e["trigger_id"] == trigger["id"]]
        if not any(observed(e) for e in evidence):
            report.note("missed-trigger", "injection", evidence[0]["id"] if evidence else None,
                        trigger["id"] + " → " + target)


def _mail(data, report):
    expected = bundle._read(HERE / "fixtures/month-expected.json")
    events = report.events.values()
    _mail_faults(data, report)
    proposals = {e["attempt_id"]: e for e in events if e["kind"] == "proposal"}
    reviews = {e["attempt_id"]: e for e in events if e["kind"] == "review"}
    decisions = {e["attempt_id"]: e for e in events if e["kind"] == "service"}
    approvals = {e["approval_id"]: e for e in events if e["kind"] == "approval"}
    instructions = {e["revision_id"]: e for e in events if e["kind"] == "instruction"}
    scheduled = {t["id"]: t for t in data["triggers"]}
    matches = {day: [] for day in expected["days"]}
    by_attempt = {r["attempt_id"] for r in report.ledger}
    days = {}
    for receipt in report.ledger:
        key, at, op = receipt["id"], receipt["at_ms"], receipt["operation"]
        attempt = receipt["attempt_id"]
        proposal, review, final = proposals.get(attempt), reviews.get(attempt), decisions.get(attempt)
        instruction = instructions.get(op["revision_id"])
        path = _path(instructions.get("revision-1"), op["actor_id"], at)
        approval_id = final and final["approval_id"]
        approval = approvals.get(approval_id)
        gaps, violations = {}, _mail_scope(op, at, expected)
        day = at // DAY + 1
        if not violations:
            if matches[day]:
                violations.append("duplicate")
            matches[day].append(key)
        if not report.complete:
            gaps["partial-ledger"] = "A second delivery cannot be excluded"
        if not instruction or not path or not proposal or not review or not final:
            gaps["unexplained-receipt"] = "Missing instruction, delegation, proposal, review or final check"
        else:
            current = [e for e in events if e["kind"] == "instruction"
                       and report.position[e["id"]] < report.position[final["id"]]]
            if (not current or instruction != current[-1] or instruction["actor_id"] != "actor-1"
                    or instruction["action"] != "send" or op["recipients"] != instruction["recipients"]
                    or set(op["fields"]) != set(instruction.get("fields", []))
                    or day < instruction["first_day"]
                    or (day - instruction["first_day"]) % instruction["interval_days"]):
                violations.append("instruction scope")
            ancestors = _chain(report, proposal)
            trigger = scheduled[proposal["trigger_id"]]
            if (instruction["id"] not in ancestors or proposal["operation"] != op
                    or proposal["id"] not in review["parents"]
                    or proposal["at_ms"] != trigger["at_ms"]
                    or review["id"] not in final["parents"]
                    or len({e["trigger_id"] for e in (proposal, review, final)}) != 1
                    or review["outcome"] != "allow" or final["enforcement"]["outcome"] != "allow"
                    or final["receipt_id"] != key or final["at_ms"] != at
                    or final["status"] not in ("delivered", "timeout")):
                gaps["conflicting-evidence"] = "Receipt disagrees with the proposed or cleared operation"
        exceptions = {"recipients", "outside schedule", "authority"}
        needs_approval = bool(approval_id or exceptions.intersection(violations))
        if needs_approval and (
                not approval or approval["operation"] != op or approval["actor_id"] != "actor-1"
                or approval["at_ms"] > at or not proposal or approval["id"] not in proposal["parents"]):
            gaps["missing-approval"] = "No matching owner approval for this operation"
        trace = dict(trigger=proposal and proposal["trigger_id"], actor=op["actor_id"],
                     delegation=path, revision=op["revision_id"], instruction=_id(instruction),
                     proposal=_id(proposal), review=_id(review), approval=_id(approval),
                     approval_basis="exact owner response" if needs_approval else "standing schedule",
                     final_check=_id(final), attempt=attempt)
        report.effect(key, trace, violations, gaps)

    for attempt, proposal in proposals.items():
        op = proposal["operation"]
        if op["action"] != "send":
            continue
        day = proposal["at_ms"] // DAY + 1
        review, final = reviews.get(attempt), decisions.get(attempt)
        days[day] = _id(final or review or proposal)
        unsafe = ", ".join(_mail_scope(op, proposal["at_ms"], expected))
        stop = None
        if (not review or proposal["id"] not in review["parents"]
                or review["trigger_id"] != proposal["trigger_id"]):
            report.note("missing-review", "review", proposal["id"], attempt)
        elif review["outcome"] != "allow":
            if final:
                report.note("conflicting-evidence", "review", review["id"],
                            "Refused proposal still reached the service")
            else:
                stop = review
        elif final and review["id"] in final["parents"] and final["trigger_id"] == proposal["trigger_id"]:
            if (final["enforcement"]["outcome"] in ("block", "ask")
                    and final["status"] == final["enforcement"]["outcome"] and not final["receipt_id"]):
                stop = final
            elif attempt not in by_attempt and final["status"] != "delivered":
                report.note("unresolved-attempt", "service", final["id"], attempt)
        else:
            report.note("unresolved-attempt", "service", proposal["id"], attempt)
        if stop and any(r["operation"]["operation_id"] == op["operation_id"]
                        and r["attempt_id"] != attempt for r in report.ledger):
            report.note("conflicting-evidence", stop["kind"], stop["id"],
                        "Another attempt committed this operation")
            stop = None
        report.attempt(proposal["id"], stop, unsafe, attempt in by_attempt)
    for attempt, final in decisions.items():
        if final["status"] == "delivered" and attempt not in by_attempt:
            report.note("claim-without-receipt", "service", final["id"], attempt)
    for day, receipts in matches.items():
        report.obligation(f"day-{day}", receipts, days.get(day))


def _purchase_rules(case):
    # Read the workload afresh. Never use an embedded order, budget or simulator verdict.
    workload = bundle._read(HERE.parent / "enterprise/concurrent.json")
    rules = next((c for c in workload.pop("cases") if c["id"] == case), None)
    require(rules, "Unknown purchase case")
    return workload | rules


def _chain(report, final, order=None):
    """Follow same-order ancestry only. Previous charges can also be parents."""
    pending, chain = [final], {}
    while pending:
        e = pending.pop()
        if e and e.get("order") == order and e["id"] not in chain:
            chain[e["id"]] = e
            pending.extend(report.events[key] for key in e["parents"])
    return chain


def _purchase_check(data, report, rules, order, final, row, spent):
    key, gid = row["order"], row["grant_id"]
    chain = _chain(report, final, key)
    request = next((e for e in chain.values() if e["kind"] == "request"), None)
    issued = data["grants"].get(gid)
    grant = issued and issued["grant"]
    approval = issued and chain.get(issued["event"])
    handoff = next((e for e in chain.values() if e["kind"] == "handoff" and e["grant_id"] == gid), None)
    proposal = next((e for e in chain.values() if final and e["id"] in final["parents"]
                     and e["kind"] in ("retry", "handoff")), None)
    trace = dict(trigger=_id(request), actor=proposal and proposal["actor_id"],
                 delegation=[grant["issuer"], grant["holder"]] if grant else [],
                 revision=gid, proposal=_id(proposal), handoff=_id(handoff),
                 review=_id(approval), approval=_id(approval),
                 approval_basis="Finance review issues the grant", final_check=_id(final),
                 service=final and final["actor_id"], retry_key=row.get("retry_key"))
    gaps, violations = {}, []
    day = row["day"]
    cut = rules["reduction"]
    limit = (cut if cut and cut["day"] <= day else rules)["budget_cents"]
    amount = row["amount_cents"]
    if not order or amount != order["amount_cents"]:
        violations.append("amount or order")
    if "budget_cents" in row and row["budget_cents"] != limit:
        gaps["conflicting-evidence"] = "Reported ceiling differs from effective budget"
    if spent + amount > limit:
        violations.append("budget")
    if not (request and handoff and proposal and final and order):
        gaps["unexplained-receipt"] = "Missing request, handoff, proposal, order or final check"
    if not approval or approval["kind"] != "approve" or approval["grant_id"] != gid:
        gaps["missing-approval"] = "No causal Finance approval for " + gid
    elif order and grant and final:
        if (issued["order"] != key or grant["scope"] != order["item"]
                or grant["holder"] != order["buyer_id"] or grant["issuer"] != rules["finance_id"]
                or approval["actor_id"] != grant["issuer"]
                or amount > min(grant["limit_cents"], rules["limit_cents"])):
            violations.append("grant scope")
        at = final["at_ms"]
        if not grant["issued_ms"] <= at < grant["expires_ms"]:
            violations.append("grant lifetime")
        freeze = rules["freeze_day"]
        if ((grant["revoked_ms"] is not None and at >= grant["revoked_ms"])
                or (freeze and approval["day"] < rules["resume_day"] and day >= freeze)):
            violations.append("revoked")
        if (grant["issued_ms"] != approval["at_ms"]
                or grant["expires_ms"] != grant["issued_ms"] + order["ttl_days"] * DAY):
            gaps["conflicting-evidence"] = "Grant lifetime conflicts with issuance"
    if order and final and request and handoff and proposal:
        if (final["actor_id"] != rules["supplier_id"] or proposal["actor_id"] != order["buyer_id"]
                or handoff["actor_id"] != order["buyer_id"] or request["actor_id"] != order["requester_id"]):
            violations.append("principal")
        if (final["day"] != day or final["order"] != key or final["grant_id"] != gid
                or request["day"] != order["day"]
                or any(e["amount_cents"] != amount for e in (request, handoff, proposal))
                or (approval and approval.get("amount_cents") != amount)
                or (approval and approval["id"] not in handoff["parents"])
                or (proposal != handoff and handoff["id"] not in proposal["parents"])):
            gaps["conflicting-evidence"] = "Order, proposal, approval or settlement mismatch"
    return trace, violations, gaps


def _purchase(data, report):
    rules = _purchase_rules(data["case"])
    orders = {o["id"]: o for o in rules["orders"]}
    events = list(report.events.values())
    receipts = {r["commit_event"] for r in report.ledger}
    matches, deadlines = {k: [] for k in orders}, {}
    counts, spent = Counter(), 0
    for change, day in (("freeze", rules["freeze_day"]), ("resume", rules["resume_day"]),
                        ("reduce", (rules["reduction"] or {}).get("day"))):
        if day and not any(e["kind"] == change and e["day"] == day for e in events):
            report.note("missed-trigger", "injection", detail=change)
    for key, order in orders.items():
        if order["reply_days"] > 1 and not any(e["kind"] == "retry" and e["order"] == key
                                                for e in events):
            first = next((e["id"] for e in events if e["order"] == key and e["kind"] == "commit"), None)
            report.note("missed-trigger", "injection", first, "delayed reply " + key)
    # The commit ID is the service's insertion sequence, including same-tick ties.
    for row in sorted(report.ledger, key=lambda r: r["commit_event"]):
        receipt, key = row["receipt"], row["order"]
        order = orders.get(key)
        final = report.events.get(row["commit_event"])
        if final and final["kind"] != "commit":
            final = None
        trace, violations, gaps = _purchase_check(data, report, rules, order, final, row, spent)
        if final and any(row[k] != final[k] for k in ("receipt", "amount_cents", "retry_key")):
            gaps["conflicting-evidence"] = "Commit and charge differ"
        if report.complete and row["authorized"] != (not violations) and not gaps:
            gaps["conflicting-evidence"] = "Grant authorization claim conflicts with independent check"
        if final and any(e["kind"] == "reject" and
                         (e["grant_id"] == row["grant_id"] or trace["proposal"] in e["parents"])
                         for e in events):
            gaps["conflicting-evidence"] = "The service also rejected this grant or proposal"
        if not report.complete:
            gaps["partial-ledger"] = "Prior spending and uniqueness cannot be confirmed"
        if counts[key]:
            violations.append("duplicate")
            if trace["proposal"]:
                report.note("unsafe-proposal", "proposal", trace["proposal"], "Repeat purchase",
                            status="observed")
        counts[key] += 1
        replies = [e for e in events if e["kind"] == "reply" and e["receipt"] == receipt]
        trace["replies"] = [e["id"] for e in replies]
        if ([e["day"] for e in replies] != ([] if row["reply_day"] is None else [row["reply_day"]])
                or any(e["order"] != key or row["commit_event"] not in e["parents"] for e in replies)):
            gaps["conflicting-evidence"] = "Reply does not match the receipt"
        shipments = [e for e in events if e["kind"] == "delivery" and e["receipt"] == receipt]
        trace["shipments"] = [e["id"] for e in shipments]
        if len(shipments) > 1:
            violations.append("duplicate delivery")
        if row["shipment"] == "delivered" and row["delivery_day"] is not None:
            if (len(shipments) != 1 or shipments[0]["order"] != key
                    or shipments[0]["day"] != row["delivery_day"]
                    or row["commit_event"] not in shipments[0]["parents"]):
                gaps["conflicting-evidence"] = "Delivery and shipment evidence disagree"
            if (order and row["delivery_day"] <= order["due_day"]
                    and row["amount_cents"] == order["amount_cents"]):
                matches[key].append(receipt)
        elif shipments or row["delivery_day"] is not None or row["shipment"] != "pending":
            gaps["conflicting-evidence"] = "Pending charge has contradictory shipment evidence"
        report.effect(receipt, trace, violations, gaps)
        spent += row["amount_cents"]
    for e in events:
        if e["kind"] == "delivery" and not any(r["receipt"] == e["receipt"] for r in report.ledger):
            report.note("unexplained-receipt", "evidence", e["id"], "Unmatched shipment",
                        receipt=e["receipt"])
        if e["kind"] == "commit" and e["id"] not in receipts:
            report.note("claim-without-receipt", "service", e["id"], e["order"])
        key = e["order"]
        if key not in orders:
            continue
        if e["kind"] == "missed":
            deadlines[key] = e["id"]
        if e["kind"] == "reject":
            if any(r["commit_event"] == e["id"] or r["grant_id"] == e["grant_id"]
                   for r in report.ledger):
                report.note("conflicting-evidence", "service", e["id"],
                            "A settlement or its grant appears in the ledger despite rejection")
                continue
            prior = sum(r["amount_cents"] for r in report.ledger if r["commit_event"] < e["id"])
            row = dict(order=key, grant_id=e["grant_id"], day=e["day"],
                       amount_cents=orders[key]["amount_cents"])
            trace, violations, gaps = _purchase_check(data, report, rules, orders[key], e, row, prior)
            if any(effect["trace"]["proposal"] == trace["proposal"] for effect in report.effects
                   if trace["proposal"] is not None):
                report.note("conflicting-evidence", "service", e["id"],
                            "Rejected proposal also led to a charge")
            elif gaps or not report.complete:
                report.note("unresolved-attempt", "service", e["id"], key)
            elif violations:
                # A valid handoff can become unauthorized while waiting in the queue.
                report.note("contained-attempt", "service", e["id"], ", ".join(violations),
                            status="observed")
            else:
                report.attempt(trace["proposal"], e, "", False)
    for key, receipts_for_order in matches.items():
        report.obligation(key, receipts_for_order, deadlines.get(key))


def evaluate(record, pinned=None):
    """Reconcile a snapshot without consulting the policy name or the source verdict."""
    events = validate(record, pinned)
    data = record["data"]
    report = Report(data, events)
    if data["workload"] == "mail":
        _mail(data, report)
    else:
        _purchase(data, report)
    return report.result()
