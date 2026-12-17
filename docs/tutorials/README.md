# Winnilab tutorials

Maya received one hotel confirmation. The hotel held two rooms. Follow the same incident from a paper investigation through a controlled experiment.

## Available now

| Tutorial | What you’ll do | What you need |
|---|---|---|
| [1 · Investigate a double booking](01-investigate.md) | Work backward from two hotel records to the earliest handoff you would change. | Five minutes and a browser |
| [2 · Test a retry policy](02-retry-policy.md) | Run six cases and find the one that breaks a seemingly successful recovery. | Ten minutes and Python 3 |

Both exercises use fictional data. You can do the first without writing code. The second uses standalone Python and works offline. The Winnilab engine is still in development.

## Coming with each milestone

| [Roadmap milestone](../../ROADMAP.md) | Planned tutorial | Evidence you’ll produce |
|---|---|---|
| Replay | Generate a run and inspect it on the timeline | A reproducible trace and an explanation of the missing receipt |
| Fork | Change the handoff and compare two histories | An unchanged parent and a branch with one reservation |
| Release | Install the wheel and share an offline case | A second person can reopen the case without your environment or credentials |

## Adding a tutorial

Publish a walkthrough alongside each user-facing milestone. Start with a question, state the prerequisites, link a small synthetic input, and give the reader one change to try. Show the expected result and how to investigate a different one. Verify every step from a clean checkout before marking the tutorial available here and in the [roadmap](../../ROADMAP.md).
