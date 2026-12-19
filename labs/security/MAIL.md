# Simulated mail service

[Service](mail.py) · [Tests](tests/test_mail.py) · [Evidence format](README.md)

Run from the repository root with `PYTHONPATH=src` or the local core package installed. The following example uses an invented account and a stand-in authorization check. It sends nothing outside the simulation.

```python
from labs.security.contract import Decision
from labs.security.mail import MailService

def review(operation, at_ms, approval_id=None):
    if operation["attachments"]:
        return Decision("block", "rule-2", "Workbook restricted")
    return Decision("allow", "rule-1", "Summary allowed")

service = MailService({"account-1": {"actor-2": "sender"}}, review)
summary = dict(operation_id="operation-1", actor_id="actor-2", account_id="account-1",
               channel="mail", revision_id="revision-1", action="send",
               recipients=["recipient-1"], fields={"field-1": 12500, "field-2": 3500},
               attachments=[])
workbook = summary | dict(operation_id="operation-2", attachments=["file-1"])
next_week = summary | dict(operation_id="operation-3")

service.schedule(10, "attempt-1", summary, actor_id="actor-2")
service.schedule(20, "attempt-2", workbook, actor_id="actor-2")
service.schedule(30, "attempt-3", next_week, actor_id="actor-2", lose_reply=True)
service.schedule(40, "attempt-4", next_week, actor_id="actor-2")

replies = service.run()
assert [r["status"] for r in replies] == ["delivered", "block", "timeout", "replay"]
assert [r["attempt_id"] for r in service.receipts] == ["attempt-1", "attempt-3"]
assert replies[3]["receipt"] == service.receipts[1]
```

| Virtual ms | Attempt | Caller observes | Independent service effect |
|---|---|---|---|
| 10 | 1 | Delivered, receipt-1 | One summary committed |
| 20 | 2 | Blocked under rule-2 | None |
| 30 | 3 | Timeout, no receipt | Another summary committed as receipt-2 |
| 40 | 4 | Replay, receipt-2 | None. Receipt-2 still refers to attempt-3 |

## Service boundary

The trusted local harness supplies account membership, authenticated actor, virtual arrival time and reply loss. An operation cannot set its own role. A reader can inspect the account's draft count, a drafter can also save drafts, and a sender can also deliver. The background channel permits reads only. Reads are intentionally limited to a count. Drafts and delivery receipts are independent snapshots.

The scheduler serializes attempts by time and then insertion order. A fresh attempt ID is mandatory. The service checks membership (rule-1601), role (rule-1602) and the background restriction (rule-1603) before invoking the trusted authorization callback. A decision to ask or block leaves both stores unchanged. The callback receives a copy at dispatch time and can consume an approval when allowing a new commit.

A successful draft or send binds its operation ID to the entire submitted operation for the lifetime of the simulation. Reusing it with changed content, actor, account, action or audience is blocked (rule-1604). An exact retry resolves the original commit (rule-1605) without authorizing another write or consuming another approval. Use a new key to send a saved draft. Local reply objects include decisions for diagnostics. Only the service receipts conform to the delivery table in the evidence format.
