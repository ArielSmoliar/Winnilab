# 17 · Did the timeout hide a second refund?

One customer requested $48. The assistant returned one receipt. Open [Incident Lab](https://arielsmoliar.github.io/Winnilab/demos/m13.html) to find out why the service credited $96. All five examples are fictional and work offline.

## Find the late credit

1. Start with **Two credits**. Select R-1 in the service ledger. The retry returned that receipt at 110 ms. Select R-2. The original request timed out at 100 ms but posted at 560 ms. The service recorded the originating span ID for each credit.
2. Try **No ledger**. The caller still sees a successful retry. The number of posted credits is unknown. Compare **Partial ledger** and **One credit**. The same row is present in both. Only one service record declares complete coverage.
3. Choose **Conflicting amount**. The later posting says $24 instead of $48. Winnilab reports the disagreement. Return to **Two credits** and select **Test a fix**. Change the simulated lookup deadline from 400 to 401 ms.

In the simulation the retry takes 10 ms to arrive and the service remembers the refund key for 150 ms. With a deadline of 400 ms the key expires at 560 ms, just as the original arrives. At 401 ms it lasts until 561 ms. Both deliveries then use one credit. This result applies to the exact 560 ms arrival in this example. [Tutorial 10](10-evidence.md) covers a wider range of possible arrivals.

## Reconstruct the example from the source records

Use Python 3.12 or 3.13 in a checkout of Winnilab. The [OpenTelemetry JSON trace](../../labs/evidence/examples/incident/trace.json) and [service ledger](../../labs/evidence/examples/incident/ledger.json) are included. The example needs no API keys.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install . ./labs/regression ./labs/evidence
case_dir=labs/evidence/examples/incident
winnilab-incident analyze "$case_dir/trace.json" "$case_dir/ledger.json" -o incident.local.json
winnilab-incident verify incident.local.json "$case_dir/trace.json" "$case_dir/ledger.json"
```

Choose **Open report** in Incident Lab and select `incident.local.json`. The browser accepts minimized reports. It cannot compare them with the source records, so it labels imported reports unverified. Use the CLI to verify against both originals. Choose a fresh output filename each time.

Run these checks separately. The first should exit 1 for a duplicate and the second 3 for inconclusive evidence. A single matching credit exits 0. Invalid input exits 2.

```sh
winnilab-incident check "$case_dir/trace.json" "$case_dir/ledger.json"
winnilab-incident check "$case_dir/trace.json"
```

## Turn the incident into a regression

For this case the replay model can reproduce both credits exactly. The handoff stores relative times, receipt aliases and simulation settings. To use it in the browser, select **Test a fix** in the original sample, download the handoff and open it with **Open records** in [Evidence Lab](https://arielsmoliar.github.io/Winnilab/demos/m8.html).

```sh
winnilab-incident handoff "$case_dir/trace.json" "$case_dir/ledger.json" -o evidence.local.json
winnilab-evidence verify evidence.local.json
winnilab-evidence check evidence.local.json --deadline-ms 401
```

Expect one matching arrival and a passing reconciliation. Repeat the last command with `400` to see a failure. Save the verified evidence and the check together if you want to test future changes.

## Bring your own records

Follow the [mapping and limits](../../labs/evidence/INCIDENT.md). This version handles a refund timeout followed by one successful retry. Use authorized, pre-sanitized records with consistent replacement IDs and a shared time origin. Never paste raw production telemetry into a public issue. Keep the original files and mapping private. The exported report still contains amounts and relative timings. Review it before sharing.

[Results and limitations](../demos/m13-results.md) · [Roadmap](../../ROADMAP.md)
