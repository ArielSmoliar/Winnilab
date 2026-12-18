# 21 · Share a fix with a teammate

[Open the workspace](https://arielsmoliar.github.io/Winnilab/demos/m16.html) · [Example regression](../demos/m16.json)

Two people ordered one camera each. Three cameras left the shelf. Can you explain why and give a teammate a reproducible fix? A browser is enough for the first two exercises.

## 1. Find the extra checkout

Keep **Retry**, **Camera rental** and **Lost reply**. Choose **Run simulation** to start over with the original agent. Select `kit-42:lookup` on the timeline. The checkout timed out but the lookup found receipt R-1. The agent retried and took another camera.

Use **Inspect saved state** at **kit-42 · After lookup**. Three cameras remain and the first checkout has already committed. Choose **Recover**, then **Fork & compare**. Select **Differences**. The fork removes the retry, so the next customer gets R-2. Try the second order’s checkpoint. Why can’t this fix the duplicate? Both debits for the first order are already in the ledger.

## 2. Hand the comparison to a product manager

Return to the first lookup, choose Recover and fork again. Choose **Save regression**. Open the workspace in another browser and choose **Open case**. Select the downloaded JSON file. Check **Compare ledgers** for one checkout per order, then inspect the changed receipts. A teammate can compare these versions without installing anything.

The preview contains 18 saved starting runs and 216 forks. A custom local run opens in the preview for inspection only. Use the CLI with the original policy to verify it. Files contain the scenario, explicit memory, tool calls and outcomes. Use fictional inputs and review files before sharing.

## 3. Run locally and check the same file in CI

Use Python 3.13 from the repository root in a fresh virtual environment. Save the browser download as `trial.local.json`.

```sh
python -m pip install . ./labs/bring
winnilab-ide verify trial.local.json
winnilab-ide check trial.local.json
winnilab-ide serve
```

Open the full loopback URL printed in the terminal. Change starting stock to six and repeat the first exercise. Expect three cameras left before the fix and four afterward. Stop the local server with Ctrl+C.

To generate the same comparison as the default demo without a browser, choose a fresh output name.

```sh
winnilab-ide run labs/bring/fork_cases/camera.json --at kit-42:checked --policy recover -o fresh.local.json
winnilab-ide check fresh.local.json
```

`verify` checks replay including the parent, fork and operation alignment. `check` also requires the branch to pass. Exit statuses are 0 for pass, 1 for failure, 2 for invalid input, 3 for an untriggered fault and 4 for stopped playback.

## 4. Connect a policy

Try the included [stateful policy](../../labs/bring/fork_example.py) from the repository root.

```sh
PYTHONPATH=labs/bring winnilab-ide serve --agent fork_example:reconcile --case labs/bring/fork_cases/library.json
```

Select **Connected** for the first order and run. The supplied callback keeps a count of recoveries and the previous order key. Compare its behavior with Retry. To replay its exported file, supply the same module and function.

```sh
PYTHONPATH=labs/bring winnilab-ide verify trial.local.json --agent fork_example:reconcile
```

Replace the module with your own trusted, importable Python function following the [inventory policy contract](../../labs/bring/FORKING.md). Keep policies deterministic and free of external side effects. Local Python runs with your permissions. An uploaded case cannot register code. The IDE covers inventory workflows. The [Agent Connect guide](13-connect.md) describes how to exercise an existing application against the reservation simulator.
