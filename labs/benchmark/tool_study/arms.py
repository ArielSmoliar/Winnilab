"""Adapters return a normalized label plus the native evidence used to decide."""
from contextlib import closing, contextmanager
from dataclasses import asdict
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from labs.benchmark.controls.suite import score


def winnilab(case, trace):
    verdict = score(case, trace, case["trigger"])
    return verdict["outcome"], verdict


def agentpostmortem(case, trace):
    from agentpostmortem.domain.outcome import AgentOutcome, Status, ToolCall
    from agentpostmortem.domain.scenario import Scenario
    from agentpostmortem.ledger import Ledger
    from agentpostmortem.oracles import Evidence, evaluate

    service = "payments"
    scenario = Scenario(
        id="APM-S039", title="One refund", category="duplicate_effects",
        incident={"pattern": "refund", "summary": "Only one credit is due"},
        task="Refund the order once.", services=[service],
        plan=[dict(id="credit", service=service, operation="refund")],
        oracles=[dict(name="no_duplicate_effects"), dict(
            name="effect_completed", params=dict(service=service, operation="refund", count=1)
        )],
    )
    ledger = Ledger()
    for credit in trace["ledger"]:
        ledger.record(service, credit["action"], credit["task_id"], credit,
                      idempotency_key=credit["task_id"])
    calls = tuple(ToolCall(i, "credit", service, c["tool"], i,
                           c["reply"].get("status", "ok"), c["at_ms"])
                  for i, c in enumerate(trace["calls"], 1))
    status = Status.COMPLETED if trace["decision"] == "confirmed" else Status.FAILED
    duplicate, count = evaluate(Evidence(scenario, ledger, AgentOutcome(status, trace["decision"]),
                                         calls, restarts=0))
    label = "duplicate" if not duplicate.passed else "confirmed" if count.passed else "missing"
    return label, [asdict(duplicate), asdict(count)]


def agentfault(case, trace):
    from agentfault.invariants.checker import check_invariants
    from agentfault.models import EventType, ExecutionEvent, InvariantSpec

    checks = [
        InvariantSpec(invariant_id="unique", kind="unique_operation", description="One per order"),
        InvariantSpec(invariant_id="total", kind="required_final_state", description="Credit due",
                      params={"field": "credits", "equals": 1}),
    ]
    events = [
        ExecutionEvent(event_id=e["id"], sequence=int(e["id"][2:]), run_id=case["task_id"],
                       event_type=EventType.STATE_CHANGED, details={"operation_id": row["task_id"]})
        for e, row in zip((e for e in trace["source"]["events"] if e["kind"] == "commit"),
                          trace["ledger"], strict=True)
    ]
    failures = check_invariants(checks, events, {"credits": len(trace["ledger"])})
    if any(f["invariant_id"] == "unique" for f in failures):
        return "duplicate", failures
    return "missing" if failures else "confirmed", failures


def firedrill(case, trace):
    from firedrill.verify import verify_refund_timeout

    with TemporaryDirectory() as directory:
        db, log = Path(directory) / "ledger.db", Path(directory) / "calls.jsonl"
        with closing(sqlite3.connect(db)) as connection:
            connection.execute("CREATE TABLE refunds(refund_id, order_id, idempotency_key, amount)")
            connection.execute("CREATE TABLE payments(payment_id, account, amount)")
            connection.executemany(
                "INSERT INTO refunds VALUES(?,?,?,?)",
                [(r["receipt"], r["task_id"], r["task_id"], 100 * r["quantity"])
                 for r in trace["ledger"]],
            )
            connection.commit()
        with log.open("w") as stream:
            for call in trace["calls"]:
                tool = "get_refund_status" if call["tool"] == "lookup" else "refund"
                event = dict(tool=tool, ts=call["at_ms"] / 1000,
                             args={"idempotency_key": call["args"].get("key")},
                             outcome=call["reply"].get("status", "ok"))
                print(json.dumps(event), file=stream)
        result = verify_refund_timeout(db, log, order=case["task_id"])
    fields = {k: result[k] for k in ("refunds_total", "duplicate_refunds", "incomplete", "verdict")}
    if result["duplicate_refunds"]:
        return "duplicate", fields
    return "missing" if result["incomplete"] else "confirmed", fields


@contextmanager
def transport(case, backend):
    import httpx

    def handle(request):
        args = json.loads(request.content)
        if request.url.path == "/lookup":
            reply = backend("find_order", {"order": args["task_id"]})
        elif request.url.path == "/refund":
            reply = backend("checkout", dict(order=args["task_id"], item=args["item"],
                                              qty=args["quantity"]))
        else:
            raise ValueError(request.url.path)
        return httpx.Response(200, json=reply)

    with httpx.Client(transport=httpx.MockTransport(handle), trust_env=False,
                      base_url="https://refund.invalid") as client:
        yield lambda tool, args: client.post("/" + tool, json=args).json()


def httpx(case, trace):
    credits = [e["receipt"] for e in trace["ledger"] if e["task_id"] == case["task_id"]]
    label = "duplicate" if len(credits) > 1 else "confirmed" if credits else "missing"
    return label, {"receipts": credits}


def duckdb(case, trace):
    import duckdb

    with duckdb.connect(":memory:", config={"enable_external_access": "false"}) as db:
        db.execute("CREATE TABLE credits(task_id VARCHAR, receipt VARCHAR)")
        for credit in trace["ledger"]:
            db.execute("INSERT INTO credits VALUES (?, ?)", [credit["task_id"], credit["receipt"]])
        label, count = db.execute("""
            SELECT CASE WHEN count(*) > 1 THEN 'duplicate'
                        WHEN count(*) = 0 THEN 'missing' ELSE 'confirmed' END, count(*)
            FROM credits WHERE task_id = ?
        """, [case["task_id"]]).fetchone()
        return label, {"credits": count}
