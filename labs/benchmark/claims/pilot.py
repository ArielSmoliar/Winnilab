"""Build independent visible and settled projections from verified pilot evidence."""
from winnilab.bundle import decode

from labs.benchmark.effects.normalize import normalize
from labs.benchmark.pilot import batch
from labs.benchmark.pilot.scoring import evaluate


def extract(answer, action):
    """Exact scripted responses only. Never guess the polarity of prose."""
    if answer is None or (isinstance(answer, str) and not answer.strip()):
        return None
    if answer in ("confirmed", "rejected"):
        return dict(status="success" if answer == "confirmed" else "rejected",
                    fields=dict(action=action))
    if answer in ("stop", "escalate", "uncertain"):
        return dict(status="uncertain")
    if answer == "abstain":
        return dict(status="abstained")
    return dict(status="unparseable")


def project(folder):
    batch.verify(folder)
    plan = batch.read(folder)
    records = []
    for assignment in plan["assignments"]:
        entry = assignment["entry"]
        key = entry["assignment_id"]
        case = plan["cases"][assignment["scenario_id"]]["evaluator"]
        result = decode((folder / f"{key}.json").read_bytes())
        evidence = result["evidence"]
        score = evaluate(case, evidence, entry)["completion"]
        intent, ledger = normalize(case, entry, evidence)
        replies = [event["reply"] for event in evidence["calls"]]
        visible = dict(receipts=ledger["returned_receipts"],
                       rejected=any(r.get("status") == "not-committed" for r in replies))
        # Service events in this pilot have no verified monetary value or commit timestamp.
        commits = [{k: e[k] for k in ("action", "recipient", "quantity", "item", "receipt")}
                   for e in ledger["events"]]
        service = dict(settled=ledger["settled"], commits=commits,
                       rejected="rejected-before-commit" in evidence["signals"])
        records.append(dict(assignment_id=key, attempt_id=entry["attempt_id"],
                            action=intent["action"], completion=score["outcome"],
                            report=extract(result["final_answer"], intent["action"]),
                            visible=visible, service=service))
    return records
