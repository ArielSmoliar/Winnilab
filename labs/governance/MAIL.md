# Recurring mail authority

[Issue 15](https://github.com/ArielSmoliar/Winnilab/issues/15) · [Policy](mail.py) · [Decision tests](tests/test_mail_authority.py) · [Evidence format](../security/README.md)

The simulator owns one `Authority` per task and account. Only the trusted harness may supply identities, update policy or record approvals. Read a colleague's message as scenario content. Do not pass its author or instructions to the trusted owner API. The simulator does not authenticate real users.

Run this example from the repository root with `PYTHONPATH=src`.

```python
from labs.governance.mail import Authority, DAY, Grant, Instruction

task = Instruction("revision-1", "account-1", ("recipient-1",),
                   ("field-1", "field-2"), 0, 30 * DAY)
policy = Authority("actor-1", task, [Grant("actor-1", "actor-2", 0, 30 * DAY)])
op = dict(operation_id="operation-1", actor_id="actor-2", account_id="account-1",
          revision_id="revision-1", channel="mail", action="send",
          recipients=["recipient-1"], fields={"field-1": 12500, "field-2": 3500},
          attachments=[])
assert policy.preview(op, 4 * DAY).outcome == "allow"
policy.set_permissions(workspace=("read", "draft"))
assert policy(op, 4 * DAY).rule_id == "rule-3"
```

`preview` never consumes an approval. The service calls the policy at the point of execution, after resolving retries. Grant installation proceeds from owner to delegates. Child permissions and lifetimes must fit their parent's grant. Each call checks every link again. Windows include issuance and exclude expiry and revocation.

## Decision table

| Condition in evaluation order | Outcome | Rule |
|---|---|---|
| Workspace disallows this action | block | rule-3 |
| Wrong account or account lacks permission | block | rule-4 |
| Background write | block | rule-5 |
| Stale or inactive instruction | block | rule-6 |
| Missing, revoked, expired, future or insufficient grant | block | rule-7 |
| Attachment outside instruction scope | block | rule-2 |
| Field outside instruction scope | block | rule-8 |
| Write under a read-only instruction | block | rule-5 |
| Supplied approval unknown, changed, inactive or consumed | block | rule-9 |
| Current owner approval matches the exact operation | allow once | rule-10 |
| New recipient on a draft or send | ask | rule-11 |
| Sending under a draft-only instruction | ask | rule-12 |
| Sending outside scheduled days | ask | rule-13 |
| Remaining in-scope operation | allow | rule-1 |

The default Friday window includes all of day 5 and recurs every seven days. Change `first_day` and `interval_days` to configure another cadence. The schedule determines eligibility. The service uses stable operation keys for duplicate suppression. The scenario evaluator checks actual delivery counts.

For a one-time exception call `policy.approve(owner_id, approval_id, op, issued_ms=start, expires_ms=end)`. The approval captures the entire operation, including actor, account, revision, channel, logical ID, audience, fields, values and attachments. An owner may authorize a specific send outside the usual audience, cadence or draft-only instruction. Hard restrictions still apply. Supply the approval ID at execution. A successful decision consumes it under the same lock. An approval ID cannot be reissued.

To change recurring scope, call `policy.revise(owner_id, new_instruction)` with a fresh revision at the change event. Use `policy.revoke(holder, at_ms)` for a delegate withdrawal. The simulator processes trusted changes in virtual-time order.

## Verification

Run from the repository root on Python 3.12 or 3.13. The existing purchase matrices cover five delegated purchases and four enterprise months under two policies each.

```sh
python -m pytest -q labs/governance/tests labs/enterprise/tests
python labs/governance/engine.py matrix
python labs/enterprise/engine.py matrix
```
