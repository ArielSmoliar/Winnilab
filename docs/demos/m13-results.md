# Milestone 13 · Incident Lab

[Open the demo](https://arielsmoliar.github.io/Winnilab/demos/m13.html) · [Tutorial 17](../tutorials/17-incident.md) · [Source records](../../labs/evidence/examples/incident) · [Reconstruction](m13-incident.json)

## What happened?

The original refund timed out at 100 ms. At 110 ms the retry posted $48 and returned the receipt labeled R-1. The original request posted a separate $48 at 560 ms. The service ledger lists the original first, so matching rows by position would reverse the evidence. Winnilab checks the trace and refund operation, links each row by the originating span ID and presents credits in posting order.

| Evidence supplied | Verdict | Reason |
|---|---|---|
| Complete, both credits | Duplicate | Two distinct receipts for one request |
| Complete, retry only | Single | One matching credit, complete coverage asserted |
| Partial, retry only | Inconclusive | Late postings may be missing |
| Trace alone | Inconclusive | The caller cannot establish service effects |
| Original credited $24 | Inconclusive | The amount differs from the requested $48 |

[All five minimized reports](m13.json) use aliases and relative times. The test suite checks that unrelated fields, raw identifiers, names, absolute timestamps and synthetic privacy markers stay out of exports and errors. This does not guarantee anonymity. The operation amount and timing are intentionally visible.

## What would change?

The [Evidence Lab handoff](m13-handoff.json) reproduces the two postings in the retry-first model. The [alternative simulations](m13-fixes.json) use reconciliation, a 10 ms retry flight and a 150 ms key lifetime.

| Lookup deadline | Retry posted | Key expires | Credits | Outcome |
|---|---|---|---|---|
| 399 ms | 409 ms | 559 ms | $96 | Fail |
| 400 ms | 410 ms | 560 ms | $96 | Fail |
| 401 ms | 411 ms | 561 ms | $48 | Pass |

Expiry at the exact arrival millisecond permits another posting. The 401 ms result is specific to the measured example. A later original could defeat it. These alternatives are simulations, separate from the observed records.

## Verification

The [fixture verifier](../../labs/evidence/verify_incident.py) rebuilds the reports, compares the original behavior with the replay model and runs all three alternatives. The [SDK example](../../labs/evidence/otel_example.py) produces equivalent client spans in memory with fresh identifiers. The [independent test cases](../../labs/evidence/tests/test_incident_audit.py) exercise different amounts, timestamps, record ordering, mismatched identities, contradictory status codes and edited reports.

This is a bounded [OTLP JSON profile](../../labs/evidence/INCIDENT.md). It does not establish service completeness, authenticate records, ingest arbitrary logs or infer missing transaction IDs. All records here are fictional. Independent production reproduction remains open.
