# Delegation Lab

[Open the demo](https://arielsmoliar.github.io/Winnilab/demos/m19.html) · [Tutorial 23](../../docs/tutorials/23-governance.md) · [Five paired traces](../../docs/demos/m19.json)

The fictional worker checks a $48 equipment order at 200 ms, sends it at 220 ms and waits for the service to commit at 400 ms. Maya can revoke authority while the order is pending. Both policies enforce scope and price at the initial check. Only `recheck` verifies all ancestors again as part of the simulated ledger write.

| Case ID | Earlier decision alone | With commit check | Effective constraint |
|---|---|---|---|
| `allowed` | $48 | $48 | Both grants valid |
| `over_limit` | $0 | $0 | $62 exceeds the $50 child limit |
| `scope` | $0 | $0 | Travel falls outside equipment access |
| `expired` | $48 unauthorized | $0 | G-2 expires at 400 ms |
| `revoked` | $48 unauthorized | $0 | G-1 revoked at 250 ms |

## Reproduce one case

From the repository root, use Python 3.12 or 3.13. The engine uses only the standard library. The output path must be new.

```sh
python3 labs/governance/engine.py run expired -o expired.local.json
python3 labs/governance/engine.py verify expired.local.json
python3 labs/governance/engine.py check expired.local.json --policy recheck
python3 labs/governance/engine.py matrix
python3 -m pytest -q labs/governance/tests
```

`verify` recomputes the named example and checks every field, including both ledgers. `check` additionally evaluates the selected policy. A correct decision returns 0, an incorrect decision returns 1 and invalid input returns 2. Replay checks consistency with the named fixture. It cannot establish the identity of a file’s author.

## Evaluate an authority chain in Python

```python
from labs.governance.engine import authorize, run

chain = run("revoked")["chain"]
purchase = dict(issuer="Maya", holder="Checkout", scope="equipment", amount_cents=4800)
assert authorize(chain, **purchase, at_ms=249)["allowed"]
assert authorize(chain, **purchase, at_ms=250) == {
    "allowed": False, "reason": "revoked", "blocked_by": "G-1"
}
```

Provide a list of one to sixteen trusted grant dictionaries ordered from root to leaf. Each grant has exactly the following fields.

| Field | Meaning |
|---|---|
| `id`, `issuer`, `holder` | Unique grant ID, granting principal and recipient. The next issuer must match the previous holder. |
| `scope` | One exact activity label, inherited without expansion |
| `limit_cents` | Positive integer ceiling per transaction. A child may keep or lower it. |
| `issued_ms`, `expires_ms` | Start inclusive and end exclusive. Child intervals must fit within their parent. |
| `revoked_ms` | First instant of withdrawal, or JSON null when no revocation exists |

Use nonnegative integer milliseconds and integer cents below 2⁵³. Labels are printable strings up to 100 characters without leading or trailing whitespace. A malformed grant raises `ValueError`. A denied request identifies the first blocking grant. The logic rejects cycles, broken links and widened grants.

The simulator assumes a trusted local grant history, a single currency and an atomic check and write at the merchant. It does not verify signatures, enforce a cumulative budget or connect to a payment provider. The downloadable examples contain synthetic records only.
