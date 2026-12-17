# 9 · Turn a disputed refund into a regression test

[Open the exercise](https://arielsmoliar.github.io/Winnilab/demos/m7.html) · [Download the offline HTML](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/milestone-7/docs/demos/m7.html) · [Results](../demos/m7-results.md)

**Question** — An agent reports one $48 refund. Could the payments service have posted $96? Allow five minutes for the browser exercise. The local walkthrough adds a Python test you can run before merging a change.

![Refund replay with the late second payment and a single refund under reconciliation](../images/m7-regression.png)

## 1. Inspect both records

1. Start with **Late delivery**, 370 ms arrival and 150 ms key lifetime. In **Original**, the request times out at 100 ms. The handler retries with a different key and returns receipt R-1 at 110 ms.
2. Select the last commit in the original timeline. The first request arrived after the handler returned. The service posted R-2 at 370 ms. A receipt-only assertion would have missed it.
3. Select **Shared**. The retry used the original key, but the service forgot that key at 260 ms. Change **Key lifetime** to 300 ms. Now the service reuses R-1 at 370 ms and the ledger contains $48.
4. Select **Reset**, then **Reconcile**. The handler waits for 400 ms on the virtual clock and reads the service ledger. It avoids a second send at a cost of 290 ms in extra response time.
5. Change arrival to 560 ms, keeping the lifetime at 150 ms. The lookup at 400 ms finds nothing. A retry posts at 410 ms. Its key expires exactly when the original arrives. The same fix now fails. Try **No fault**, **Dropped request** and **Lost reply** as controls.
6. Select **Reset** and **Original**, then **Export JSON**. Change a setting and use **Open JSON** to restore the saved run. The browser compares the export with its embedded runs locally.

## 2. Match the original failure

Use Python 3.12 or 3.13 on macOS or Linux. These commands use the checked-in example. You can substitute your original browser export for `docs/demos/m7.json`.

```sh
git clone --branch milestone-7 https://github.com/ArielSmoliar/Winnilab.git
cd Winnilab
python3 -m venv .venv
. .venv/bin/activate
python -m pip install . ./labs/regression
winnilab-regression capture labs/regression/refund.json --observed labs/regression/observed.json -o reproduced.local.json
cmp reproduced.local.json docs/demos/m7.json
winnilab-regression replay reproduced.local.json --extract case.local.json
```

The separate [service observation](../../labs/regression/observed.json) is fictional. The simulator must reproduce both records, the receipt and the return time before it can save the failure. **Replay matched · FAIL** means the archived failure reproduced exactly. To avoid replacing evidence, choose fresh output names on subsequent runs.

## 3. Gate the change

Run each command separately. The first two intentionally exit 1. The last exits 0.

```sh
winnilab-regression check case.local.json --handler original
winnilab-regression check case.local.json --handler shared
winnilab-regression check case.local.json --handler reconcile
```

The behavioral test checks the settled amount, count and receipt identity after all pending requests have run. A new implementation can change the event sequence. Exit 2 means the check could not run or evidence disagreed. Treat it as inconclusive. Add `--json` for machine-readable results.

## 4. Bring your own recovery function

```sh
python labs/regression/example.py
```

This runs a separate application function with a simulated service and checks an unchanged control, a candidate, normal completion, a dropped request and the 560 ms limit. Replace the application function with a trusted import using the [adapter example](../../labs/regression/README.md#use-a-handler-you-own). Keep the independent service evidence fixed. The [CI workflow](../../.github/workflows/regression.yml) checks the failing and passing exits on both supported Python versions.

The browser uses saved runs. The Python checks execute code locally. The timing windows demonstrate one service model and give no production-specific retry recommendation.
