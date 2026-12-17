# Winnilab product demos

## Milestone 8 · Evidence Lab

[Open Evidence Lab](https://arielsmoliar.github.io/Winnilab/demos/m8.html) · [Tutorial 10](https://arielsmoliar.github.io/Winnilab/evidence.html) · [Bring two records](https://github.com/ArielSmoliar/Winnilab/tree/milestone-8/labs/evidence) · [Results](https://github.com/ArielSmoliar/Winnilab/blob/milestone-8/docs/demos/m8-results.md)

[Download HTML](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/milestone-8/docs/demos/m8.html) · [Handoff](https://github.com/ArielSmoliar/Winnilab/blob/milestone-8/docs/demos/m8.json) · [560 ms replay](https://github.com/ArielSmoliar/Winnilab/blob/milestone-8/docs/demos/m8-boundary.json)

Select **First failure** under Reconcile and step back one millisecond. Compare a deadline of 430 ms with 431 ms, then export the full window and verify it with Python.

## Milestone 7 · Incident to Regression

[Open refund replay](https://arielsmoliar.github.io/Winnilab/demos/m7.html) · [Download HTML](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/milestone-7/docs/demos/m7.html) · [Replay JSON](https://github.com/ArielSmoliar/Winnilab/blob/milestone-7/docs/demos/m7.json) · [Tutorial 9](https://arielsmoliar.github.io/Winnilab/regression.html) · [Results](https://github.com/ArielSmoliar/Winnilab/blob/milestone-7/docs/demos/m7-results.md)

Inspect the second $48 refund after the caller has returned. Compare **Shared** and **Reconcile**, then try **Beyond the deadline**. The browser reopens saved examples. Use the [Python lab](https://github.com/ArielSmoliar/Winnilab/tree/milestone-7/labs/regression) to run your own handler.

## Experiments on the milestone-6 branch

Download an HTML file and open it locally. The previews contain precomputed runs. [Tutorials 6–8](../tutorials/README.md#experimental-labs) cover fresh runs.

| Demo | What to try |
| --- | --- |
| [Living Worlds](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/milestone-6/docs/demos/m6.html) | Lose a permission alert, then verify the current grant at checkout. |
| [Test matrix](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/milestone-6/docs/demos/m6-matrix.html) | Filter 292 recorded cases by SDK, scenario or finding. |
| [Paired exercise](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/milestone-6/docs/demos/m6-study.html) | Predict both outcomes before opening either trace. |
| [Experiment Studio](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/milestone-6/docs/demos/m5.html) | Find a delayed duplicate despite a successful lookup and retry. |
| [Portability Lab](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/milestone-6/docs/demos/m4.html) | Compare lost confirmations with one or two places available. |

## Milestone 3 · Verify an offline handoff

[Download the standalone preview](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/main/docs/demos/m3.html) · [Install the candidate](../tutorials/05-offline.md) · [Review limitations and pilot status](../release-notes.md)

Rewind, preserve the shared key, export the child, then check that the saved bytes match. Verify the [corrected child](handoff.json) or try the [parent](release.json) to see a mismatch. The standalone HTML uses precomputed forks. The installed viewer runs the experiment locally. The model call is a reviewed recording made on fictional input.

![Byte verification after exporting a corrected child](../images/m3-handoff.png)

## Milestone 2 · Restore and compare

[Download the offline comparison](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/main/docs/demos/m2.html) · [Run the live demo](../tutorials/04-compare.md) · [Six-case report and JSON files](comparison.md)

Rewind to day 4, fork once with local keys and once with the shared key. The local control repeats the duplicate. The shared fork holds one room despite two hotel calls. Follow the first changed field to its event, switch runs and export the corrected child.

![Comparison of two policies after a crash](../images/m2-comparison.png)

* **Recording evidence.** The synthetic planner response matches at event 2. A missing recording stops there. A key-dependent confirmation in a separate fixture blocks the corrected fork at event 7. [Offline tests](../../tests/test_recording.py) · [Restoration tests](../../tests/test_checkpoint.py)
* **Integration evidence.** [Session and comparison tests](../../tests/test_m2.py) cover simultaneous submissions, rejected requests, unmatched operations and interrupted publication. [Browser tests](../../tests/test_browser.py) exercise both policies and exported files.
* **Independent AI verification.** A separate reviewing agent copied only the package and shared child to an empty directory on macOS arm64 with Python 3.14.5. Replay matched all 33 events, five inherited and 28 recomputed. Both commits returned HH-831. No parent, account or external fixture was present.
* **Still open.** A second human engineer has yet to repeat the handoff in [issue 8](https://github.com/ArielSmoliar/Winnilab/issues/8). This earlier demo uses synthetic responses throughout. Milestone 3 adds a real recording.

Run `PYTHONPATH=src python3 tools/verify_m2.py` to verify every published comparison artifact. Add `--write` only when refreshing the example.

## Milestone 1 · Investigate a double booking

[Download the offline demo](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/main/docs/demos/m1.html) · [Run the tutorial](../tutorials/03-replay.md) · [Inspect the run](booking.json) · [Reproduce the measurements](results.md)

Open the saved file in a browser. The page includes a real simulation result, the interactive timeline and the state inspector. It runs offline. For a live simulation, use the tutorial.

![The failed booking check in the local viewer](../images/m1-replay.png)

**A one-minute walkthrough**

| Stop | What to do | What to look for |
| --- | --- | --- |
| 32 | Compare the ledger with the receipt | Two $198 reservations, only HH-832 saved |
| 31 → 30 | Press the left arrow twice from 32 | The saved receipt disappears while both reservations remain |
| 26 → 29 | Select the first commit and step forward | The hotel already holds HH-831 when the worker crashes. The backup tries a different key. |
| 25 → 5 | Select the primary request and follow the link to event 5 | The day 4 input has `trip-482`. The output has `null`. |
| 32 | Press End | The check counts external effects even when the local agent has a single receipt. |

## Engineering experiment

The shared [contract](../run-format.md) passed [CI](https://github.com/ArielSmoliar/Winnilab/actions/runs/50127393647) at `5a17677`. Two agents then built the engine and viewer in separate branches. The first integrated run opened with no schema changes. The [verification script](../../tools/verify_m1.py) checks the six outcomes, a deliberate mutation and 100 fresh processes. The [browser tests](../../tests/test_browser.py) exercise the packaged viewer and standalone demo.

Independent review caught two issues. Completed histories now require matching terminal checks, and replay ignores provenance when comparing behavior. The original exercise's recovery timestamp was 190 ms early. The engine follows the 2,000 ms specification. These findings establish compatibility for this example. There is no sequential timing baseline for a speedup claim.

### Diagnosis pilot still open

The engineering work fit inside the initial 48-hour time box. No independent human participants have been timed yet. [Issue 4](https://github.com/ArielSmoliar/Winnilab/issues/4) stays open. Automated checks and agent review cannot establish whether a new user can explain the failure in 60 seconds.

Give one engineer only the [neutral log](../../examples/booking/incident.txt). Give a different engineer the URL from `PYTHONPATH=src python3 -m winnilab view docs/demos/booking.json --neutral`. Use the same prompt for both. Keep this page, tutorials and the README out of view.

> Maya requested one room at $220 or less. She received one confirmation and the hotel held two rooms. The hotel reuses an existing reservation when the booking key matches. Explain what happened, identify the earliest event you would change, and describe how to verify a fix.

Start the clock at first view. Record elapsed time, wrong turns and requests for help. Score success within 60 seconds only if the participant identifies the lost key on day 4 and explains how a crash after the day 21 commit led to a second reservation. Record timeouts too. Publish only anonymized observations.

| Condition | Time | Wrong turns or hints | Correct within 60 s |
| --- | --- | --- | --- |
| Neutral log | Pending | Pending | Unmeasured |
| Neutral viewer | Pending | Pending | Unmeasured |

Repeat with a second case and reversed assignments before drawing conclusions. If people need hints, revise navigation and repeat the pilot before closing the milestone.

## Demo at every milestone

Before closing a milestone, present a live or downloadable demo to the project owner, link it from the [roadmap](../../ROADMAP.md) and the milestone issues, and publish a verified tutorial, expected results and known gaps. Use synthetic data and retain each demo alongside the implementation that produced it.

| Milestone | Demonstration | Evidence |
| --- | --- | --- |
| 1 · Replay | Inspect the crash, retrace the missing key and reproduce the duplicate | [Interactive demo](m1.html), [run and report](results.md), pilot status above |
| 2 · Fork and compare | Rewind to day 4, run an unchanged control and preserve the booking key in a second branch | [Interactive comparison](m2.html), [child histories and report](comparison.md), recording mismatch and independent review above |
| 3 · Release v0.1 | Install on a clean machine and reopen a shared case offline | Verified package, checksums, independent reproduction and supported platforms |

To regenerate the first demo after reviewing a change, run these commands from the repository root.

```sh
export PYTHONPATH=src
python3 tools/verify_m1.py --write
python3 tools/export_demo.py --write
```

Omit `--write` to check for stale artifacts. Use only reviewed fictional examples. The third demo includes a recorded model response.
