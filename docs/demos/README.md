# Winnilab product demos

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
| 2 · Fork and compare | Rewind to day 4, run an unchanged control and preserve the booking key in a second branch | Side-by-side histories, one corrected room, unchanged parent and an explicit recording mismatch |
| 3 · Release v0.1 | Install on a clean machine and reopen a shared case offline | Verified package, checksums, independent reproduction and supported platforms |

To regenerate the first demo after reviewing a change, run these commands from the repository root.

```sh
export PYTHONPATH=src
python3 tools/verify_m1.py --write
python3 tools/export_demo.py --write
```

Omit `--write` to check for stale artifacts. Only the reviewed synthetic example belongs in the repository.
