# 10 · Would the fix work if the timestamp were wrong?

[Open Evidence Lab](https://arielsmoliar.github.io/Winnilab/demos/m8.html) · [Download the offline demo](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/milestone-8/docs/demos/m8.html) · [Compare results](../demos/m8-results.md)

A customer asks for $48. Their agent reports success at 110 ms. The refund ledger shows $96. The service knows the original request arrived **between 350 and 590 ms**. Picking 370 ms makes reconciliation look safe. Can you find a timing that changes the decision?

You need a browser for the first three steps. All data is fictional. For the independent check, use Git and Python 3.12 or 3.13.

## 1. Establish what you know

The demo loads the [caller](../../labs/evidence/examples/caller.json) and [ledger](../../labs/evidence/examples/ledger.json) records. To load them yourself, download both sample files from the sidebar and choose **Open records**. Select the two files together.

The caller times out at 100 ms. A retry posts at 110 ms. The original posts later under a different key. **Original** produces two refunds at every one of the 241 possible arrival times. **Shared** retries with the same key, but the service forgets it after 150 ms, before even the earliest possible arrival.

## 2. Inspect the first failure

Choose **Reconcile**, then **First failure · 560 ms**. The ledger lookup found nothing at 400 ms. The retry posted at 410 ms. Its key expired exactly when the original arrived at 560 ms. Look at **$96 posted**, then step back one millisecond using the minus button. At 559 ms the key still works and the total drops to $48.

![Evidence Lab shows 31 failing arrivals and the two refunds at 560 ms.](../images/m8-evidence.png)

## 3. Compare two fixes

Keep the arrival window fixed. Try **Set deadline to 450 ms**. All 241 timings now pass. The latest response rises from 410 to 460 ms. Enter **430** for Deadline and find the last remaining failure. At **431**, it disappears.

Choose **Reset**. Leave the deadline at 400 ms and change **Key lifetime** to **181**. All 241 timings pass and the latest return stays at 410 ms. This option depends on whether your team controls service retention. The result applies only to these bounds and assumptions. The 31 failures represent possible timings, not a measured failure rate.

## 4. Reproduce it independently

Reset, choose **Export evidence**, then open the exported file in a new copy of the demo. The browser recomputes and checks the report. For a second implementation, install the simulator from the lab branch.

```sh
git clone --branch milestone-8 https://github.com/ArielSmoliar/Winnilab.git
cd Winnilab
python3 -m venv .venv
. .venv/bin/activate
python -m pip install . ./labs/regression ./labs/evidence
winnilab-evidence analyze labs/evidence/examples/caller.json labs/evidence/examples/ledger.json -o evidence.local.json
winnilab-evidence verify evidence.local.json
```

Use the path to your browser export in place of `evidence.local.json` to check it too. A successful verification means the same conclusion was reached, even when the policy failed.

```sh
winnilab-evidence extract evidence.local.json -o boundary.local.json
winnilab-regression replay boundary.local.json
winnilab-evidence check evidence.local.json --deadline-ms 430
```

The replay matches a failing run at 560 ms. The last command deliberately exits 1 because a 430 ms deadline still fails at 590 ms. Now try the two passing changes separately.

```sh
winnilab-evidence check evidence.local.json --deadline-ms 431
winnilab-evidence check evidence.local.json --ttl-ms 181
python labs/evidence/example.py
```

To test a contradiction, change the ID in a copy of just one sample file. Open both records together. Expect **Inconclusive** and `ledger.id`. Check the two sources before proposing a fix.

See the [format and independent exercise](../../labs/evidence/README.md) before preparing a different case. Use fictional examples for [public feedback](https://github.com/ArielSmoliar/Winnilab/issues/new?template=field-test.yml).
