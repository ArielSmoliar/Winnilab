# M8 · Which fixes cover this refund window?

[Tutorial 10](../tutorials/10-evidence.md) · [Handoff](m8.json) · [Replay at 560 ms](m8-boundary.json)

The fictional caller and service records allow 241 original arrival times, 350 through 590 ms. Original and Shared both fail all 241 at the default settings. Here is how Reconcile changes when we vary one assumption.

| Deadline | Key lifetime | Pass | Fail | Failing arrivals | Latest return |
|---:|---:|---:|---:|---:|---:|
| 400 ms | 150 ms | 210 | 31 | 560–590 ms | 410 ms |
| 430 ms | 150 ms | 240 | 1 | 590 ms | 440 ms |
| 431 ms | 150 ms | 241 | 0 | — | 441 ms |
| 450 ms | 150 ms | 241 | 0 | — | 460 ms |
| 400 ms | 180 ms | 240 | 1 | 590 ms | 410 ms |
| 400 ms | 181 ms | 241 | 0 | — | 410 ms |

A key stops protecting the refund at the instant it expires. With a retry posting at 410 ms, the key must remain valid **through** 590 ms. Extending retention to 181 ms covers this interval without adding caller delay. It requires control over the service’s key lifetime.

Counts describe possible timings under fixed assumptions. No distribution of arrivals or production failure rate is inferred. The records do not identify the actual arrival time.
