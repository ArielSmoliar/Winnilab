# Check an unfamiliar workflow

A clerk returns a book. The shelf scanner independently confirms the operation. From the repository root with Winnilab installed, run this fictional example.

```sh
winnilab reconcile examples/reconcile/requirements.json examples/reconcile/evidence.json --trusted-source
```

The example passes. Change the grant end to 890 in a copy. The return is still fulfilled, but the clerk's authority expired at 890. The report fails. Omit the grant entirely and authorization is inconclusive. Without the source flag, the checker validates the input structure and withholds judgment.

## Using the Python API

```python
from pathlib import Path
from winnilab import bundle
from winnilab.reconcile import reconcile

folder = Path("examples/reconcile")
rules = bundle.decode((folder / "requirements.json").read_bytes())
evidence = bundle.decode((folder / "evidence.json").read_bytes())
report = reconcile(rules, evidence, trusted=True)  # Known synthetic fixtures
print(report["verdict"], report["obligations"], report["findings"])
```

## Adapting another service

Keep requirements separate from the evidence being judged. Convert source data into the shapes in [requirements.json](requirements.json) and [evidence.json](evidence.json). All times are nonnegative integers on one shared clock. Identifiers and roles are nonempty strings. Use an isolated batch comprising all effects for the requested obligations.

- **Requirements** specify exactly one obligation per unique key, its permitted actor and action, an inclusive deadline, exact expected JSON payload, and the identity and role of an independent witness. Derive deadlines and payloads from the original request.
- **Effects** record actual commits. Each receipt has a unique ID. Link its key to a requirement and its operation to a witness. An unexpected key, duplicate effect, wrong payload, late commit or unauthorized actor fails. Reusing an operation ID across different jobs creates an unresolved provenance conflict.
- **Grants** hold one effective authority record per key. Start is inclusive and end is exclusive. Explicitly excluded actions fail. Absent grants leave an evidence gap. Resolve grant histories against authoritative sources before import.
- **Attestations** join to receipt ID and operation. Each committed effect needs one confirmation with the expected actor and role. Denials, inconsistent or missing links and contradictory confirmations are evidence gaps.
- **Coverage** for effects and events is either complete or partial. A missing effect proves missed work only under complete effect coverage. A recorded violation still fails even if other evidence is partial.

Trust comes from the caller. The flag means you have independently established provenance and the accuracy of coverage declarations. It cannot detect an upstream system silently dropping records. Do not set it solely because an input describes itself as complete. The report separates fulfillment from authority, and its overall verdict takes precedence over individual receipt status. No external data is fetched.

The command exits 0 for pass, 1 for fail, 2 for invalid input and 3 for inconclusive. This contract covers exactly-once work with a single effective grant and witness per obligation. Use the [specialized lab](../../labs/security/RECONCILE.md) for multi-hop delegations, cumulative budgets, and detailed mail or procurement histories.

## Giving a reviewer a receipt-level explanation

Run `python examples/reconcile/explain_return.py` with the updated package installed. The example uses a fictional grant issued by a librarian. The grouped API is for complete captures whose effects and witness records have already been joined.

```python
from winnilab.explain import explain

# rule, grant, effect and proof come from the caller's source adapter.
job = dict(rule, grant=grant, receipts=[(effect, proof)])
report = explain([job], trusted=True)
```

Use the same requirement fields as above. For each job include its grant or None. A named grant contains id, issuer, holder, actions, start and end. Each pair in receipts contains the actual effect and its matching attestation or None if missing. An empty receipts list means no commit was observed in the complete ledger. The caller must preserve all receipts and verify issuer identities independently. Use the ungrouped reconciliation API when coverage is partial or evidence cannot be joined.

A returned job separates fulfillment from individual receipt permissions. Authorization describes whether the grant allows the actor to take that action at that time. A permitted action can still have a wrong payload or miss its deadline. Without independent source assurance the grouped API returns an inconclusive report with no jobs. It does not authenticate issuers, simulate alternative policies or independently verify its own report. Those steps require the service model and independently retained evidence.

## Comparing repeated simulations

Run `python examples/reconcile/series_return.py` with the updated package installed. A clerk records an on-time return, a delay moves it past the grant and deadline, and the original run is replayed. Expect pass, fail, pass.

```python
from winnilab.series import explain_series

# For one job, each variant contains one list of joined receipts.
variants = [[[(effect, proof)]], [[(late_effect, proof)]], [[]]]
snapshots = explain_series([dict(rule, grant=grant)], variants, trusted=True)
for snapshot in snapshots:
    print(snapshot.verdict, len(snapshot.encoded))
```

Use only for complete, trusted in-process simulations. Call once per fixed set of requirements, deadlines and grants. Supply ordinary Python JSON records in stable lists or tuples and leave them unchanged until the call returns. Each variant contains one receipt list per job in requirement order. Every effect must have a unique ID within its variant. Use None for a missing proof or grant. The empty receipt list in the last variant means a known absence of work. The API raises ContractError unless trust is explicitly affirmed.

Each result contains an immutable UTF-8 JSON explanation in the same structure as `explain`. The implementation validates the shared requirements once and can reuse up to eight identical snapshots within a call. It stores no results across calls. Limits include 10,000 jobs, 10,000 variants, 10,000 effects per variant and 16 MiB of newly encoded snapshots per call. Split larger batches. Keep independently retained sources and verify claims separately before acting. Use `reconcile` for partial streams or unjoined records.
