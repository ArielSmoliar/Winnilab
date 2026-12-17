# Does a shared booking key actually prevent the duplicate?

Keep the crash and prices identical. First restore the original policy to check that replay is faithful. Then change one decision and compare the hotel ledger with the saved receipt.

**Try the [offline demo](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/main/docs/demos/m2.html)** by opening the downloaded HTML in your browser. The page contains two precomputed forks and supports navigation, comparison and export. The live viewer below runs the simulator on demand.

## 1. Generate the parent

Use a fresh checkout, Python 3.12 or newer, a browser and a macOS or Linux shell. No provider credentials or network access are needed after cloning.

```sh
git clone https://github.com/ArielSmoliar/Winnilab.git
cd Winnilab
export PYTHONPATH=src
python3 -m winnilab run examples/booking/scenario.json --recordings examples/booking/recordings.json -o parent.local.json
python3 -m winnilab replay parent.local.json
python3 -m winnilab view parent.local.json
```

The first command after setup returns **1** because the booking check failed. The file is complete. Replay prints `match: fail` and returns 0. Open the full loopback URL, including its private session fragment. Leave the server running.

Event **2** plays a synthetic planner decision. Adding it moves the handoff from event 5 in the [first demo](03-replay.md) to event **6** in this 33-event history. Only recorded parent runs with compatible components and a validated checkpoint can fork.

## 2. Compare the two branches in the browser

1. Click **Rewind to day 4**. At event 6 the inspector shows the original handoff. The saved checkpoint is immediately before it.
2. Choose **Local · Use worker keys** and **Fork & compare**. In the saved demo choose **Compare saved fork**. The control should say **Identical behavior**. It fails the business check again.
3. Select **Parent**, rewind and choose **Shared · Preserve intent key**. Fork again. The first change is `output.key` from `null` to `"trip-482"`. Follow the field link to inspect the original event.
4. Switch to **Child**. Compare the two hotel commits at events 27 and 31. Both return HH-831. The backup still retries after the crash, but the hotel recognizes the same key and returns the existing reservation. Only one $198 room is held.
5. Select **Export child**. The child includes the five inherited events, synthetic recording, checkpoint, recomputed suffix and parent digest. Stop the local server with **Ctrl+C**.

![Winnilab comparing the failing parent and corrected branch](../images/m2-comparison.png)

## 3. Verify with the CLI

```sh
python3 -m winnilab fork parent.local.json --policy local -o control.local.json
python3 -m winnilab compare parent.local.json control.local.json
python3 -m winnilab fork parent.local.json --policy shared -o fixed.local.json
python3 -m winnilab compare parent.local.json fixed.local.json
python3 -m winnilab replay fixed.local.json
```

Expect exit code 1 on the control fork, then `equal: true` in its JSON comparison. The corrected fork returns 0. Both comparisons have empty unmatched lists. The unchanged child has the same behavioral digest as the parent and a different integrity digest because it records lineage. The corrected digest matches a fresh simulation with the shared policy. [See all six measured cases](../demos/comparison.md).

To verify portability, give another engineer only the exported JSON and a checkout of Winnilab. From the repository root run `PYTHONPATH=src python3 -m winnilab replay /path/to/winnilab-shared.json` using the saved path. Expect `match: pass` and the corrected behavioral digest in the report. No parent or separate recording file is needed.

## 4. See when a fork must stop

A separate synthetic fixture adds a model call after the handoff. Its recorded input expects a missing key. Try the same correction.

```sh
python3 -m winnilab run examples/booking/scenario.json --recordings tests/fixtures/confirm-key.json -o confirmation.local.json
python3 -m winnilab fork confirmation.local.json --policy shared -o blocked.local.json
```

The first command reproduces a failure. The fork stops with code 2 at **Event 7 recording mismatch at request.key**. No child is written. A different model request requires its own recording. Winnilab never contacts a provider or guesses that answer.

**Troubleshooting.** If Fork is missing, open the parent generated with `--recordings` and rewind to the checkpoint. The neutral exercise, incompatible runs, earlier v1 runs and exported children are inspection-only. Choose fresh output names on repeat runs.

[All tutorials](README.md) · [Verification notes](../demos/README.md) · [Run format](../run-format.md)
