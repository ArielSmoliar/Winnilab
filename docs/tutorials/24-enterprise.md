# 24 · Can Finance stop a pending purchase without missing a delivery?

[Open Enterprise Lab](https://arielsmoliar.github.io/Winnilab/demos/m20.html) · [Example workload](../../labs/enterprise/month.json) · [Model and results](../../labs/enterprise/README.md)

Start in a browser. A fictional company buys monitors, keyboards and docks over one simulated month. The budget freezes while the monitor order is pending. A delayed supplier reply affects a separate order. Find out why the company spends $2,750 on a $2,300 workload.

## 1. Follow the money

Keep **Freeze and delayed reply** and **Cached approval**. Select **Unauthorized spend**. Find the day 7 handoff from Procurement and the day 8 budget freeze. The supplier accepts the old approval on day 9 and charges $1,200. Finance had already revoked that grant.

Select **Duplicate order**. The supplier accepts PO-2 on day 19. Procurement sees no confirmation on day 20 and retries with a different key. Check **Compare ledgers** for two $450 charges. The original confirmation arrives on day 23.

## 2. Trace the cost of waiting

Choose **Recheck & wait**. At settlement, the supplier rejects the revoked grant. Finance reviews the order when the budget reopens on day 12. The new handoff settles on day 14. Inventory receives the monitors on day 16.

Select **Missed delivery**. The deadline was day 14. This version eliminates unauthorized spend and duplicate orders, yet the longest individual turnaround rises from five to ten days. Both versions fail at least one business check.

## 3. Try a different month

Choose **Reopen on day 10** with **Recheck & wait**. Only the reopening date changes. Inventory receives the monitors on day 14, just in time. Check that the duplicate and unauthorized spend are still zero. A shorter freeze is a separate Finance decision.

Choose **Tight budget**. The budget now covers only $1,900. Find the order that never arrives under the guarded policy. An incomplete month has no longest turnaround because at least one request never received its first delivery.

Switch to **Normal month**. Both policies pass when there is no freeze and replies arrive immediately. Check **Inspect workload** to see the input orders.

## 4. Test an alternative schedule locally

Return to **Freeze and delayed reply**, choose **Download config** and save it as `config.local.json` in a Winnilab checkout. Use Python 3.12 or 3.13 from that directory.

```sh
python labs/enterprise/engine.py run config.local.json -o month.local.json
python labs/enterprise/engine.py verify month.local.json
python labs/enterprise/engine.py check month.local.json --policy guarded
```

The evidence replays successfully. The final command exits 1 because PO-1 arrived late. What if Finance could reopen two days earlier? In `config.local.json`, change `resume_day` from 12 to 10. Keep the same order deadlines.

```sh
python labs/enterprise/engine.py run config.local.json -o earlier.local.json
python labs/enterprise/engine.py check earlier.local.json --policy guarded
```

The guarded policy now delivers on day 14, so the check passes. If it still fails, inspect PO-1’s `due_day`, verify the selected workload and check that you tested the new file. This exercise uses deterministic service timings. A real team should test a range of delays before relying on the same schedule.
