# Winnilab Experiment Studio

Compare three ways to recover a timed-out request. Find the race that books a second seat **after** the caller has saved a valid receipt, minimize the failing timings and replay a one-case regression.

[Interactive offline demo](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/milestone-6/docs/demos/m5.html) · [Install and run](../../docs/tutorials/07-regression.md) · [Sweep evidence](../../docs/demos/m5-results.md) · [Reduced case](../../docs/demos/m5-regression.json)

![Recovery map and trace](../../docs/images/m5-studio.png)

## Experiment contract

Each of the three policies is tested against the same Cartesian product. The caller has one reservation intent, a 100 ms timeout and at most one retry. Ordinary transit takes 10 ms per direction. Local sends a new retry key. Shared reuses the original key. Reconcile pays for a 20 ms ledger read and sends a shared-key retry only on a miss.

| Axis | Supported choices |
|---|---|
| Inventory | Two ferry seats or one workshop place |
| First request or reply | Normal, lost request, lost reply or original request arriving at 370 ms |
| Wait after timeout | 0, 50, 150 or 350 ms |
| Key lifetime after commit | 100, 150, 250 or 500 ms |

The service forgets a response at the exact lifetime boundary. The durable allocation survives. A cache hit never extends the lifetime. Timing, the short-lived cache and the lookup are modeled in [simulation.py](src/winnilab_studio/simulation.py). The underlying inventory implementations and virtual clock are unchanged. Each cell starts fresh and drains all outstanding events. Calls count arrivals at the service, including reads. A valid outcome needs exactly one matching receipt and holding.

The [search](src/winnilab_studio/experiment.py) fixes the service, architecture, fault and failure class, then reduces to the earliest delay and greatest still-failing lifetime at that delay. It checks discrete candidates directly, with at most 384 distinct simulated cases per sweep including reduction probes. Only requested points contribute to metrics.

## Verify

After following the [installation steps](../../docs/tutorials/07-regression.md#install-and-execute-fresh-runs), run these from the repository root.

```sh
python -m pip install pytest==9.0.3 playwright==1.60.0
python -m playwright install chromium --only-shell
python -m pytest -q -o pythonpath= labs/studio/tests
python labs/studio/verify_demo.py
winnilab-studio replay docs/demos/m5-regression.json
winnilab-studio check docs/demos/m5-regression.json --ttl 250
```

The verifier repeats every case, checks the generated files and fails on drift. Run it with `--write` only to refresh reviewed outputs after reinstalling the local packages.

An export is one `winnilab-studio/1` JSON case. SHA-256 covers the canonical result excluding `digest`. Replay recomputes all events and compares the digest. The browser matches unmodified files byte for byte against the available traces. Checksums do not establish authorship. The CLI never evaluates embedded code or reads a path from a trace.

Both optional labs install together to share the service models and local web transport. The portability lab runs Google ADK. Experiment Studio uses deterministic scripts throughout. Its finite workload cannot estimate production incident rates, network latency or model quality.
