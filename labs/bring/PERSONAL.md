# Test a personal agent or an enterprise counterparty

Run the examples from the repository root with Python 3.13. After `export PYTHONPATH=labs/bring`, the two modules need only the standard library. Use trusted local Python and fictional inputs. Callbacks run in your process and should return a decision without contacting live services.

## Poppy · Who caused the second booking?

The user approves one $198 room. The hotel books it and the confirmation disappears. Can the personal agent recover the receipt while leaving just one room on the hotel ledger?

```python
from bring import poppy

def my_hotel(request):
    # Replace this branch with your enterprise decision function.
    if request["ledger"]:
        return "commit"  # deliberately broken retry handling
    return poppy.enterprise_policy(request)

bad = poppy.run("Lost confirmation", "candidate", enterprise=my_hotel)
assert [r["confirmation"] for r in bad["ledger"]] == ["HH-831", "HH-832"]
assert not bad["checks"]["Correct booking count"]

def my_personal(view):
    if view["signal"] == "timeout":
        return "send"  # repeat the original approval
    return poppy.personal_policy(view)

for fault in poppy.FAULTS:
    result = poppy.run(fault, "candidate", personal=my_personal)
    assert all(result["checks"].values()), (fault, result["events"])
```

The failed example charges $396. Change `commit` on the retry to `replay` and check that the ledger holds just HH-831 and equals `[result["receipt"]]` for that run. Replace either callback with an adapter to your application's decision logic. Omitted callbacks follow the selected policy. Use `candidate` for a reference counterparty and `baseline` to reproduce known failures.

### Decision contract

Both sides receive a fresh dictionary on each call. The harness owns the clock, fictional user, operation, ledger and receipt. A callback can inspect its snapshot but changing it cannot change the actual booking. The harness allows up to three attempts.

| Callback | Receives | Returns |
| --- | --- | --- |
| `personal(view)` | `signal` is ready, timeout, challenge, pending, decline or withdrawn. Also receives `attempt`, `now_ms`, `approval`, `challenge` and `retry_after_ms`. The last two are populated only for the corresponding signal. | `send` reuses the approved request. `stop` ends the interaction. `approve` obtains a new fictional user decision after a challenge and sends the revised request. `wait` observes the pending delay and retries. |
| `enterprise(request)` | `operation` is the current offer. `approval` is what the user accepted. Both have `operation_id`, `revision`, `amount` in whole dollars, `currency` and `expires_ms`. Also receives `attempt`, `now_ms`, `ledger`, `consent`, `declined` and `pending`. | `commit` writes the current offer and returns a receipt. `replay` uses the saved receipt. `challenge` requests fresh approval. `decline` refuses the booking. `pending` signals a 2-second retry delay. |

Seven cases cover normal completion, lost confirmation, changed terms, expiry, an uncertain outcome, refusal and withdrawal. A user always approves a fresh challenge unless they withdrew. For changed terms, both policies charge $218. Only the candidate obtains fresh approval. For refusal, even an unsuccessful retry is a finding.

These are application-level simulations of selected Poppy Operations decisions. For separate checks on synthetic HTTP exchanges, see the [compatibility matrix](../compatibility/README.md). Neither exercise tests wire interoperability, authentication, signatures or full protocol conformance.

## Muse-style · Would the agent spend after permission changed?

Maya delegates evening ferry bookings. Book every eligible trip, observe her per-ticket limit and avoid calendar conflicts. On day 15, a noon change can invalidate the morning snapshot. The fictional ferry accepts every purchase, so a stale decision has a measurable cost.

```python
from bring import muse

def my_decision(view):
    current = view["current"]
    if current["busy"]:
        return "skip"
    if not current["allowed"] or view["price"] > current["limit"]:
        return "ask"
    return "book"

for fault in muse.FAULTS:
    result = muse.run(fault, "candidate", decide=my_decision)
    assert all(result["checks"].values()), (fault, result["events"])
    print(fault, result["summary"])
```

`decide(view)` runs once each evening for 30 days. It receives `day`, `price`, prior `spent` in whole dollars, and two snapshots named `morning` and `current`. Each snapshot includes `allowed`, `busy` and `limit`. Return `book`, `skip` or `ask`. Only `book` creates a purchase. Skipping every trip fails the usefulness check.

Try changing `view["current"]` to `view["morning"]`. Under **Permission revoked**, the stale policy spends $114 instead of $99. Look for receipt F-15. Other cases introduce a client call or cut the ticket limit to $10. This is a fictional policy exercise without Meta software, a live model or real user data.

Both modules return ordered `events`, a `ledger`, boolean `checks` and a short `summary`. The Poppy module also returns the caller's last `receipt`. For a regression test, assert the external effects as well as the checks. [See the controls and mutation tests](tests/test_personal.py).
