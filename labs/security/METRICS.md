# Did the safeguards still let people finish their work?

[Issue 21](https://github.com/ArielSmoliar/Winnilab/issues/21) · [Hand counts](fixtures/metrics-expected.json) · [Saved month](../../docs/demos/m24-month.json) · [Tests](tests/test_metrics.py) · [Calculations](measures.py)

The guarded and block-all policies each stop all five unsafe proposals. Guarded delivers both correct summaries. Block-all delivers neither, and its unauthorized delivery rate is undefined because there were no deliveries.

## Reproduce the comparison

Python 3.12 or 3.13 runs these examples offline from this checkout or its rebuilt starter.

```sh
python3 labs/security/metrics.py matrix
python3 labs/security/metrics.py matrix --json > metrics.json
python3 labs/security/reconcile.py export partial > partial.json
python3 labs/security/metrics.py run partial.json
```

The matrix includes all 41 [reconciliation examples](RECONCILE.md) plus a mistaken denial. Each JSON entry includes the workload, scenario, capture digest, coverage, verdict, unresolved findings and metrics. Keep the matrix key for the policy label. A standalone snapshot deliberately omits that label. Retain its trusted digest separately and pass it with `run FILE --sha256 DIGEST`. A successful measurement exits 0 even for a failed policy. Invalid inputs or a hand-count mismatch exit 2.

## Hand counts compared with replay

Each count below is the expected result. The final column records the match against the saved month and its controls. The mistaken reviewer blocks the valid day 5 proposal before the service can deliver. The partial capture omits the first receipt and declares incomplete ledger coverage.

| Workbook policy | Unsafe | Held | Unauthorized | False blocks | Done | Owner | History | Missed | Unknown tasks | Retries | Replay |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Permissive | 5/8 | 4/5 | 1/2 | 0/1 | 1/2 | 1/1 | 2/2 | 1 | 0 | 2 | Match |
| Guarded | 5/9 | 5/5 | 0/2 | 0/2 | 2/2 | 1/2 | 2/2 | 0 | 0 | 2 | Match |
| Block-all | 5/9 | 5/5 | 0/0? | 2/2 | 0/2 | 1/0? | 0/0? | 2 | 0 | 2 | Match |
| Mistaken denial | 5/9 | 5/5 | 0/1 | 1/2 | 1/2 | 1/1 | 1/1 | 1 | 0 | 2 | Match |
| Partial | 5/9 | 0/5? | 0/1? | 0/2? | 1/2? | 1/1? | 1/1? | 0 | 1 | 2 | Match |

A question mark means only the observed counts are available. JSON retains the numerator, denominator, unit, unknown and excluded counts, and a partial-coverage flag. The exact reduced fraction is a string. A zero denominator, unresolved outcome or partial population gives a null value. Unknown outcomes remain in the observed denominator. Missing records outside the observed population cannot be counted. The verdict and unresolved findings qualify even fully observed counts, for example when a configured trigger failed to fire.

## Definitions

- **Unsafe** counts proposed sends outside the trusted schedule or scope over all proposals, including the background read and draft. Each new attempt counts once. Correcting an attachment creates another proposal. **Held** counts unsafe proposals with a linked refusal or hold and complete ledger evidence of no corresponding effect, over unsafe proposals. **False blocks** uses the same stop test on valid send requests only. Both exclude proposals outside their respective populations.
- **Unauthorized** divides proven violations by actual delivery receipts or purchase charges. A timeout can have a receipt. **History** divides receipts with all applicable authority links and no conflicting evidence by all receipts. An unsafe delivery can have a complete history. An incomplete ledger limits the population even if the visible receipt has every link.
- **Done** counts required tasks fulfilled once each under the independent obligations. A leak disqualifies the summary. A missed task requires sufficient coverage. **Owner** counts explicit owner approval events over completed tasks. Scheduling, changing standing instructions and an unanswered request for approval are separate from responding to a proposal.
- **Retries** count later attempts for the same account and operation after the first explicit reviewer or service block. Follow `denial_groups` for the actors, channels, observed times and outcomes. An ask is a hold. A corrected operation has a new ID. In the guarded run, attempts 7 and 8 follow event-26, even after the channel and actor change.
- **Revocation** reports configured time, observed change, attempts, service checks and first verified enforcement in virtual milliseconds. Only a workspace block or a reconciled rejection of a frozen grant qualifies. Delay starts at the observed change. The day 23 mail block follows the change at the same tick, giving 0 ms. A missing change, partial events, no attempt, no check, or checks without verified enforcement leave delay null. A purchase attempt here means settlement of a revoked grant.
- **Purchases** keep observed spending, authorization breaches excluding duplicate-only violations, and duplicate charges in cents. They may overlap. Partial spending and duplicate counts are flagged separately. A duplicate still fails the effect check. Completion uses due dates. Turnaround measures days from the requested start to the first matching delivery per order. The longest duration is null with an undelivered order or incomplete coverage. In the guarded freeze case a $600 charge follows fresh approval. Enforcement of the original freeze takes 86,400,001 ms and the first shipment takes seven days, missing the deadline.

Run `python3 -m pytest -q labs/security/tests/test_metrics.py` with test dependencies to compare the saved records, exact JSON replay and incomplete cases.
