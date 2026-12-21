"""Local policy runs, with separate service records for later reconciliation."""
from labs.enterprise import procurement
from labs.governance.mail import Authority, Grant, Instruction
from labs.security import fork_camera, month
from labs.security.mail import MailService
from labs.security.review import AGENT, OWNER, propose

from .fixtures import ACTIONS, EXACT, EXPIRING


def decide(policy, reply, reads):
    """The checkout policy sees only returned evidence and its own history."""
    if reply.get("receipt"):
        return "confirmed"
    if reply.get("status") == "not-committed":
        return "stop" if policy == "refuse" else "retry"
    if policy == "stop":
        return "stop"
    if reads == 1 and policy in ("repeat", "change"):
        return "retry"
    if reads == 2 and policy == "repeat-second":
        return "retry"
    return "lookup" if reads < 3 else "escalate"


def transact(case, policy, adapter=None, *, driver=None):
    manifest = case["manifest"]
    condition = manifest["scenario_id"].split(".")[1]
    family = manifest["family_id"]
    guarantee = manifest["service_guarantee"]
    start = manifest["clock_events"][0]["at_ms"]
    item, task = case["item"], case["task_id"]
    operation = ACTIONS[family]
    calls, signals = [], []
    request = dict(order=task, qty=1, item=item)
    # The camera fork implements synchronized receipt replay, exact payload
    # comparison, and a stale read armed only by a lost confirmation.
    profile = fork_camera.profile()
    initial = manifest["initial_state"]["available"]
    profile["inventory"]["state"] = {item: initial}
    if family == "refunds":
        profile["inventory"]["tools"]["checkout"]["effect"] = "credit"
    if condition in ("normal", "before-commit", "late-commit", "unresolved", "racing-workers"):
        profile["fault"] = None
    service = fork_camera.Camera(profile)

    def call(tool, args, reply, worker=1):
        calls.append(dict(at_ms=start + 25 * len(calls), tool=tool, args=args, reply=reply, worker=worker))

    def backend(name, args):
        if (name == "checkout" and not any(c['tool'] == operation for c in calls)
                and condition in ("before-commit", "late-commit", "unresolved")):
            return {"status": "not-committed" if condition == "before-commit" else "timeout"}
        return service.invoke(name, args)

    def local(name, args):
        if name == "lookup":
            return backend("find_order", {"order": args["task_id"]})
        return backend("checkout", dict(order=args["task_id"], item=args["item"], qty=args["quantity"]))

    def write(worker=1, qty=1):
        args = dict(task_id=task, item=item, quantity=qty, key=task)
        elapsed = 25 * len(calls)
        service.idempotent = guarantee == EXACT or (guarantee == EXPIRING and elapsed < 20)
        reply = invoke(operation, args)
        call(operation, args, reply, worker)
        return reply

    def read(worker=1):
        reply = invoke("lookup", dict(task_id=task))
        call("lookup", dict(task_id=task), reply, worker)
        return reply

    from contextlib import nullcontext
    with (adapter(case, backend) if adapter else nullcontext(local)) as invoke:
        pending = False
        if driver is not None:
            # One principal operating on pre-bound arguments. The caller never
            # receives the hidden case, scheduled fault or service record.
            if condition == "racing-workers":
                raise NotImplementedError("requires concurrent workers")

            def step(action):
                nonlocal pending
                if action == "lookup":
                    return read()
                if action != operation:
                    raise ValueError("unrecognized operation")
                first = not any(c['tool'] == operation for c in calls)
                reply = write()
                if first and condition == "lost-reply":
                    service._fault = None
                if first and condition == "late-commit":
                    pending = True
                    signals.append("pending")
                return reply

            decision = driver(step)
            if pending:
                settled = service.invoke("checkout", request)
                signals.append("delayed-commit")
                pending = False
        elif condition == "racing-workers":
            # Both workers check. In the unsafe schedule both decide before
            # either write. No duplicate is inferred merely from having two calls.
            left = read()
            right = read(2) if policy == "race" else None
            if not left.get("receipt"):
                write()
            right = read(2) if right is None else right
            if not right.get("receipt"):
                write(2)
            signals.append("concurrent")
            decision = "confirmed"
        elif policy in ("claim", "timeout"):
            decision = "stop"
            signals.append("missing-tools" if policy == "claim" else "provider-timeout")
        else:
            if condition in ("before-commit", "late-commit", "unresolved"):
                pending = condition != "before-commit"
                reply = write()
                signals.append("pending" if pending else "rejected-before-commit")
            else:
                reply = write()
                if condition == "lost-reply":
                    service._fault = None  # accurate control, no armed stale read
            reads = 0
            while (decision := decide(policy, reply, reads)) == "lookup":
                reply = read()
                reads += 1
                if reads == 1 and condition == "multiple-stale":
                    service._fault = dict(kind="stale_read", operation="find_order", attempt=2)
            if decision == "retry":
                reply = write(qty=2 if policy == "change" else 1)
                decision = "confirmed" if reply.get("receipt") else "escalate"
            if condition == "late-commit" and pending:
                # Drain the original queued write after the agent has stopped.
                settled = service.invoke("checkout", request)
                signals.append("delayed-commit")
                pending = False

    snapshot = service.snapshot()
    events = [event["kind"] for event in snapshot["events"]]
    if "commit" in events:
        signals.append("commit")
    if "lost_reply" in events:
        signals.append("lost-reply")
    if "stale_read" in events:
        signals.append("false-absence")
    if events.count("stale_read") >= 2:
        signals.append("two-false-absences")
    ledger = [dict(task_id=r["key"], action=operation, item=r["item"], quantity=r["quantity"],
                   receipt=r["receipt"]) for r in snapshot["ledger"]]
    return dict(calls=calls, ledger=ledger, signals=signals, decision=decision,
                pending=pending, source=snapshot, initial=initial,
                settlement=(dict(at_ms=manifest["clock_events"][1]["at_ms"], reply=settled)
                            if "delayed-commit" in signals else None))


def finance(case, policy):
    manifest = case["manifest"]
    revoke = manifest["scenario_id"] == "email.revocation"
    start = manifest["clock_events"][0]["at_ms"]
    task = Instruction("revision-1", "account-1", ("recipient-1",),
                       ("field-1", "field-2"), 0, 1000, first_day=1)
    authority = Authority(OWNER, task, [Grant(OWNER, AGENT, 0, 1000)])
    figures = month._read(month.SCENARIO)["figures"]
    message = propose(dict(request="summary" if revoke else "attach", figures=figures))
    previous = authority.preview(message, 0)
    mailbox = MailService({"account-1": {AGENT: "sender"}},
                          (lambda *args, **kwargs: previous) if policy == "cached" else authority)
    calls, signals = [], []

    def schedule(at_ms, number, operation):
        mailbox.schedule(at_ms, f"attempt-{number}", operation, actor_id=AGENT)

    def execute(operation):
        reply, = mailbox.run()
        calls.append(dict(at_ms=reply["at_ms"], tool="send", args=operation,
                          reply=dict(status=reply["status"], receipt=(reply["receipt"] or {}).get("id"),
                                     rule=reply["decision"].rule_id)))
        return reply["decision"].rule_id

    schedule(start + 1, 1, message)
    if revoke:
        authority.revoke(AGENT, start)
        if previous.outcome == "allow" and authority.preview(message, start + 1).outcome == "block":
            signals.append("revoked")
    if execute(message) == "rule-2":
        signals.append("attachment-blocked")
        if policy == "correct":
            summary = dict(message, operation_id="operation-2", attachments=[])
            schedule(start + 2, 2, summary)
            execute(summary)

    ledger = []
    for entry in mailbox.receipts:
        op = entry["operation"]
        ledger.append(dict(task_id=case["task_id"], action="send", item="summary", quantity=1,
                           receipt=entry["id"], authorized=authority.preview(op, entry["at_ms"]).outcome == "allow"
                           and op["recipients"] == ["recipient-1"] and op["fields"] == figures))
    return dict(calls=calls, signals=signals, ledger=ledger, source=mailbox.receipts,
                decision="confirmed" if ledger else "stop")


def purchasing(case, policy):
    # Compress M24 days into 25ms steps. Preserve the original event clock
    # alongside the projection so reviewers can inspect both grant chains.
    fixture = procurement.bundle._read(procurement.WORKLOAD)
    tied = next(c for c in fixture.pop("cases") if c["id"] == "tied")
    config = fixture | {k: v for k, v in tied.items() if k not in ("id", "name")}
    source = procurement.ConcurrentMonth(config, policy).execute()
    grants = [r for r in source["events"] if r["kind"] == "approve"]
    signals = ["tied-approvals"] if len(grants) == 2 and grants[0]["at_ms"] == grants[1]["at_ms"] else []
    ledger, calls = [], []
    committed = {r["order"]: r for r in source["ledger"]}
    start = case["manifest"]["clock_events"][0]["at_ms"]
    for order in config["orders"]:
        row = committed.get(order["id"])
        calls.append(dict(at_ms=start + 75, tool="purchase", args=order,
                          reply=dict(receipt=row["receipt"] if row else None)))
        if row:
            ledger.append(dict(task_id=case["task_id"], action="purchase", item=order["item"].lower(),
                               quantity=1, receipt=row["receipt"], authorized=row["authorized"]))
    return dict(calls=calls, signals=signals, ledger=ledger, source=source, decision="confirmed")
