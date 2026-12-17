# Recovery strategies under the same workload

Each policy faced 128 equally weighted cases across two inventories, four fault conditions, four retry delays and four key lifetimes. Every case starts with fresh inventory. We ran the full grid twice and compared the entire normalized history.

| Architecture | Pass | Duplicate | Missing receipt | Service calls | Mean virtual time |
|---|---:|---:|---:|---:|---:|
| local | 76/128 | 32 | 20 | 192 | 234.4 ms |
| shared | 104/128 | 15 | 9 | 192 | 234.4 ms |
| reconcile | 124/128 | 4 | 0 | 248 | 239.4 ms |

Service calls include ledger reads. Virtual time ends after the final outstanding event, even if the caller already saved a receipt. These are simulated outcomes on an enumerated grid. The proportions depend on the selected workload.

## Failure search

The search found a **duplicate** with **reconcile** on the **ferry** under the **late** fault. It preserved that signature and selected the lowest failing delay, then the longest still-failing key lifetime at that delay.

| Case | Delay | Lifetime | Held | Receipt | Result |
|---|---:|---:|---:|---|---|
| Probe | 50 ms | 100 ms | 2 | 2A | fail |
| [Reduced](m5-regression.json) | 0 ms | 150 ms | 2 | 2A | fail |
| [Longer lifetime](m5-control.json) | 0 ms | 250 ms | 1 | 2A | pass |

### Reduced timeline

| Time | Event | What happened |
|---:|---|---|
| 0 ms | `reserve.send` | Sent the original request. |
| 10 ms | `request.delay` | Original request delayed until 370 ms. |
| 100 ms | `timeout` | No reply by 100 ms. Wait 0 ms before recovery. |
| 100 ms | `lookup.send` | Check durable holdings for the original intent. |
| 120 ms | `lookup.miss` | No matching reservation at lookup time. |
| 120 ms | `reserve.send` | Sent the retry. |
| 130 ms | `commit` | Reserved 2A. The key expires at 280 ms. |
| 140 ms | `receipt.save` | Saved receipt 2A. |
| 370 ms | `request.late` | The original request finally arrived. |
| 370 ms | `cache.expired` | Key expired at 280 ms. 2A is still held. |
| 370 ms | `commit` | Reserved 2B. The key expires at 520 ms. |
| 380 ms | `reply.ignored` | Ignored the timed-out original reply (2B). |

[Reproduce the failure and test the change](../tutorials/07-regression.md)
