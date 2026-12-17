# Milestone 9 · Bring your own agent

[Open the lab](https://arielsmoliar.github.io/Winnilab/demos/m9.html) · [Run it locally](../tutorials/11-bring.md) · [Check the source](../../labs/bring/verify_demo.py)

Each scenario runs twice, once with a baseline and once with a candidate. A failure means at least one of the default checks failed. Some controls intentionally fail to show that the checks can catch a real difference in simulated effects.

| Target | Scenarios | Baseline failures | Candidate failures |
| --- | ---: | ---: | ---: |
| Poppy decisions | 7 | 6 | 0 |
| Muse-style month | 4 | 3 | 0 |
| Google ADK | 8 | 3 | 0 |
| OpenAI Agents SDK | 8 | 3 | 0 |
| Anthropic Messages | 8 | 3 | 0 |
| Total | 35 | 18 | 0 |

- **Poppy** · A missing confirmation causes two $198 bookings. Returning the original receipt leaves one. Changed terms, expiry, pending outcomes, refusals and withdrawal test separate application rules. The seventh case is a normal booking.
- **Muse-style** · Permission changes at noon on day 15. Checking again avoids a $15 charge, reducing monthly spending from $114 to $99. Calendar changes and a reduced spending limit have their own cases. The unchanged month controls for unnecessary refusals.
- **SDKs** · Two inventories × four delivery conditions. Losing a reply duplicates a ferry booking or strands the workshop reservation without a receipt. A late request duplicates the ferry booking after the retry succeeds. The one-place workshop rejects that late write. Losing a request before delivery and ordinary delivery are controls.

These are synthetic examples. Policies, approvals and model turns are scripted. The three installed SDKs execute their own call paths. The tests do not measure live model quality, run Meta software or establish Poppy interoperability. These 70 runs are separate from the [earlier 292-case matrix](../../labs/compatibility/README.md).

## Reproduce

Follow the [lab setup](../../labs/bring/README.md). Run `python labs/bring/verify_demo.py` to recompute all examples offline. Use [the exported case](m9.json) for the double-booking regression. Independent contributor trials remain open.
