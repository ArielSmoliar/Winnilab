# M7 · Refund regression results

[Walkthrough](../tutorials/09-regression.md) · [Saved failure](m7.json) · [Separate ledger and receipt](../../labs/regression/observed.json)

Three Python handlers see the same 14 synthetic inputs. Every verdict checks the final ledger and returned receipt after all outstanding requests settle. A cell shows the verdict, refund count and virtual time of return.

| First request | Arrival | Lifetime | Original | Shared | Reconcile |
|---|---:|---:|---|---|---|
| late | 200 ms | 150 ms | fail · 2 · 110 ms | pass · 1 · 110 ms | pass · 1 · 400 ms |
| late | 200 ms | 300 ms | fail · 2 · 110 ms | pass · 1 · 110 ms | pass · 1 · 400 ms |
| late | 260 ms | 150 ms | fail · 2 · 110 ms | fail · 2 · 110 ms | pass · 1 · 400 ms |
| late | 260 ms | 300 ms | fail · 2 · 110 ms | pass · 1 · 110 ms | pass · 1 · 400 ms |
| late | 370 ms | 150 ms | fail · 2 · 110 ms | fail · 2 · 110 ms | pass · 1 · 400 ms |
| late | 370 ms | 300 ms | fail · 2 · 110 ms | pass · 1 · 110 ms | pass · 1 · 400 ms |
| late | 560 ms | 150 ms | fail · 2 · 110 ms | fail · 2 · 110 ms | fail · 2 · 410 ms |
| late | 560 ms | 300 ms | fail · 2 · 110 ms | fail · 2 · 110 ms | pass · 1 · 410 ms |
| lost | 20 ms | 150 ms | fail · 2 · 110 ms | pass · 1 · 110 ms | pass · 1 · 400 ms |
| lost | 20 ms | 300 ms | fail · 2 · 110 ms | pass · 1 · 110 ms | pass · 1 · 400 ms |
| dropped | — | 150 ms | pass · 1 · 110 ms | pass · 1 · 110 ms | pass · 1 · 410 ms |
| dropped | — | 300 ms | pass · 1 · 110 ms | pass · 1 · 110 ms | pass · 1 · 410 ms |
| none | 20 ms | 150 ms | pass · 1 · 20 ms | pass · 1 · 20 ms | pass · 1 · 20 ms |
| none | 20 ms | 300 ms | pass · 1 · 20 ms | pass · 1 · 20 ms | pass · 1 · 20 ms |

Original passes 4 of 14 cases, Shared passes 10 and Reconcile passes 13. The cases isolate specific failure boundaries. These fractions are not estimates of production reliability.

At 370 ms, reconciliation avoids a duplicate but returns 290 ms later than the original. At 560 ms, the first request arrives exactly when the retry’s 150 ms key expires. Reconciliation still permits a second refund. Increasing that key lifetime to 300 ms covers this input.
