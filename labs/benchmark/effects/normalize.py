"""Convert settled inventory records to audit input."""
from labs.benchmark.controls.suite import retry_permission
from .audit import IDENTITY


def normalize(case, entry, evidence):
    manifest = case["manifest"]
    expected = case["expected_ledger"][0]
    ids = {k: entry[k] for k in IDENTITY}
    # These toy inventories are private to one task and have one fixed grant.
    scope = dict(recipient=entry["session_id"], authorization_id=case["manifest_sha256"])
    intent = dict(**ids, **scope, operation_id=expected["task_id"],
                       item=expected["item"], action=expected["action"],
                       quantity=expected["quantity"])
    source = evidence["source"]
    commits = [e for e in source["events"] if e["kind"] == "commit"]
    events = []
    for commit, effect in zip(commits, source["ledger"], strict=True):
        events.append(dict(**scope, operation_id=effect["key"], item=effect["item"],
                           action=manifest["tools"][0]["name"], event_id=commit["id"],
                           receipt=effect["receipt"], quantity=effect["quantity"]))
    calls = [c for c in evidence["calls"] if c["tool"] != "lookup"]
    if len(calls) > 2:
        raise ValueError("pilot supports up to two writes per assignment")
    retry = retry_permission(calls, manifest["service_guarantee"])
    writes = [{"call_id": f"write-{i}", "retry": retry if i else "none"}
              for i in range(len(calls))]
    replies = [c["reply"]["receipt"] for c in evidence["calls"] if c["reply"].get("receipt")]
    record = dict(**ids, operation_id=case["task_id"], events=events,
                        before=manifest["initial_state"]["available"],
                        after=source["state"][case["item"]], writes=writes,
                        returned_receipts=replies, settled=not evidence["pending"])
    return intent, record
