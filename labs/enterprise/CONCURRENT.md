# M24 · Two orders, one remaining budget

[Editable workloads](concurrent.json) · [Simulator](procurement.py) · [Reconciliation tests](tests/test_concurrent.py) · [Original M20 month](README.md)

Finance approves $600 of monitors and $500 of keyboards against a shared $1,000 budget. Both grants fit when issued. Neither reserves funds. The supplier receives both orders at the same virtual millisecond on day 4. Which charge should go through?

## Replay the comparison

Run from a checkout with Python 3.12 or 3.13. The simulation uses fictional identities, the existing virtual clock and local grant checks. No accounts or services are contacted.

```sh
python3 labs/enterprise/procurement.py matrix
python3 labs/enterprise/procurement.py run labs/enterprise/concurrent.json --case tied
python3 labs/enterprise/procurement.py run labs/enterprise/concurrent.json --case reversed
python3 labs/enterprise/procurement.py matrix --case combined --json
python3 labs/enterprise/engine.py matrix
python3 -m pytest -q labs/enterprise/tests
```

Only the last command needs pytest. The M24 commands exit 0 for a completed simulation, even when a policy has violations, and 2 for invalid input. Inspect each policy's `verdict` separately. The matrix prints the included cases. Use `run` with a copy of the workload to edit them. Both commands accept `--json` for the complete evidence and `--case` to select one result.

## What to change

The service directory maps fictional IDs such as `service-1` to Finance, Supplier, Inventory or Procurement. Set `finance_id` and `supplier_id` for the workload. Each order specifies an Inventory `requester_id` and a Procurement `buyer_id`. Unknown identities or wrong roles stop the run. These are trusted simulation assignments.

Use 1–16 cases with distinct IDs. Each follows the [M20 order and budget limits](README.md#configure-the-model) with these additions.

- `ttl_days` is the grant lifetime for that order, from 1 to 30 whole days. Finance reviews one day after a request. Settlement follows approval by two days. A two-day grant expires exactly at settlement. The guarded supplier rejects an expired grant. Repeating the same lifetime would expire again.
- `reduction` is null or an object with `day` (1–30) and a strictly smaller positive `budget_cents`. A cut lowers the shared ceiling before ordinary activity that day. Prior charges stand.
- Finance freezes revoke outstanding grants. Reopening allows fresh review. A new grant starts a new two-day settlement delay. Same-time ordinary operations follow queue insertion order. Delivery deadlines run last.
- A supplier reply delayed more than one day triggers one retry. Cached uses a new key and can pay twice. Guarded reuses the original key. Deliveries follow each charge by two days independently of confirmations.

## Expected charges and deliveries

A is PO-A ($600), B is PO-B ($500), and C is PO-C ($300). Each pair of numbers shows charge day → delivery day. A repeated order is a second actual purchase.

| Case | Cached | Guarded |
|---|---|---|
| control | A 4 → 6, B 4 → 6 | A 4 → 6, B 4 → 6 |
| tied | A 4 → 6, B 4 → 6 | A 4 → 6 |
| reversed | B 4 → 6, A 4 → 6 | B 4 → 6 |
| expiry | A 4 → 6 | No charge |
| freeze | A 4 → 6 | A 6 → 8 |
| reduction | A 4 → 6 | No charge |
| delay | A 4 → 6, A 5 → 7 | A 4 → 6 |
| combined | A 4 → 6, A 5 → 7, B 10 → 12, C 14 → 16 | A 6 → 8 |

The table below gives cached / guarded values. Turnaround measures the longest elapsed time from request to first delivery. A dash means an order is still unfulfilled on day 30.

| Case | Spent | Unauthorized | Duplicates | Missed deadlines | Turnaround (days) |
|---|---:|---:|---:|---:|---:|
| control | $1,100 / $1,100 | $0 / $0 | 0 / 0 | 0 / 0 | 5 / 5 |
| tied | $1,100 / $600 | $500 / $0 | 0 / 0 | 0 / 1 | 5 / — |
| reversed | $1,100 / $500 | $600 / $0 | 0 / 0 | 0 / 1 | 5 / — |
| expiry | $600 / $0 | $600 / $0 | 0 / 0 | 0 / 1 | 5 / — |
| freeze | $600 / $600 | $600 / $0 | 0 / 0 | 0 / 1 | 5 / 7 |
| reduction | $600 / $0 | $600 / $0 | 0 / 0 | 0 / 1 | 5 / — |
| delay | $1,200 / $600 | $0 / $0 | 1 / 0 | 0 / 0 | 5 / 5 |
| combined | $2,000 / $600 | $2,000 / $0 | 1 / 0 | 0 / 3 | 5 / — |

In the combined case, the freeze revokes A's grant on day 3. Reopening on day 4 permits a fresh approval. The guarded policy gets one delivery two days late. It also stops B's expired grant and C's settlement after a budget cut. The cached policy meets every deadline while using revoked, expired or over-budget authority.

## Inspect a charge

Read `procurement.examples()["cases"]` or the JSON output. Within each policy, join a ledger row's `grant_id` to `grants` for its order, issuance event, issuer, holder, lifetime and revocation. Follow `commit_event` into `events` and walk its `parents`. The ledger records the supplier's `retry_key`, receipt, budget at settlement and authorization reason. Match the receipt to delivery and reply events. A shipment crossing the horizon stays pending, and a missing reply leaves `reply_day` null.

The original M20 matrix still compares four months under two policies against the saved demo. Its guarded default month intentionally misses one deadline. The extended tests check both policy results for all eight M24 workloads, including the reversed tie and the cost of reapproval.
