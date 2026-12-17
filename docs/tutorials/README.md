# Winnilab tutorials

Maya received one hotel confirmation. The hotel held two rooms. Follow the same incident from a paper investigation through a controlled experiment.

[Try the browser exercises](https://arielsmoliar.github.io/Winnilab/#tutorials) without installing Python, or use the full guides below.

## Available now

| Tutorial | What you’ll do | What you need |
|---|---|---|
| [1 · Investigate a double booking](01-investigate.md) | Work backward from two hotel records to the earliest handoff you would change. | Five minutes and a browser |
| [2 · Test a retry policy](02-retry-policy.md) | Run six cases and find the one that breaks a seemingly successful recovery. | Ten minutes and Python 3 |
| [3 · Replay a failure](03-replay.md) | Generate a run and inspect the timeline, ledger and receipt | Five minutes, Python 3.12+ and a browser |
| [4 · Fork and compare](04-compare.md) | Test a control, preserve a booking key and reopen a child | Ten minutes, Python 3.12+ and a browser |
| [5 · Verify an offline handoff](05-offline.md) | Install the candidate, export a child and verify its bytes | A browser, Python 3.12 or 3.13 and the wheel |

## Evidence Lab

[10 · Check a fix across uncertain timings](https://github.com/ArielSmoliar/Winnilab/blob/milestone-8/docs/tutorials/10-evidence.md) · [Open the interactive comparison](https://arielsmoliar.github.io/Winnilab/demos/m8.html). Recompute the exported report with Python on `milestone-8`.

## Incident to Regression

[9 · Turn a disputed refund into a regression test](https://github.com/ArielSmoliar/Winnilab/blob/milestone-7/docs/tutorials/09-regression.md) · [Open the interactive comparison](https://arielsmoliar.github.io/Winnilab/demos/m7.html). The `milestone-7` branch has the local Python handler example and independent ledger fixture.

## Experimental labs

These tutorials use the [milestone-6 branch](https://github.com/ArielSmoliar/Winnilab/tree/milestone-6). Each includes an offline browser demo and instructions for running fresh simulations with Python 3.13.

| Tutorial | What you’ll do | Download |
|---|---|---|
| [6 · Port a Google ADK agent](https://github.com/ArielSmoliar/Winnilab/blob/milestone-6/docs/tutorials/06-port-agent.md) | Swap a ferry for a workshop and inspect how retries affect capacity. | [Portability Lab](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/milestone-6/docs/demos/m4.html) |
| [7 · Find a timing regression](https://github.com/ArielSmoliar/Winnilab/blob/milestone-6/docs/tutorials/07-regression.md) | Reduce a failure and compare retry strategies. | [Experiment Studio](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/milestone-6/docs/demos/m5.html) |
| [8 · Simulate delegated bookings](https://github.com/ArielSmoliar/Winnilab/blob/milestone-6/docs/tutorials/08-living-worlds.md) | Change an alert and verify the downstream decision. | [Living Worlds](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/milestone-6/docs/demos/m6.html) |

All examples use fictional data. [See the SDK and protocol checks](https://github.com/ArielSmoliar/Winnilab/tree/milestone-6/labs/compatibility).

## Adding a tutorial

Publish a walkthrough alongside each user-facing milestone. Start with a question, state the prerequisites, link a small synthetic input, and give the reader one change to try. Show the expected result and how to investigate a different one. Verify every step from a clean checkout before marking the tutorial available here and in the [roadmap](../../ROADMAP.md).
