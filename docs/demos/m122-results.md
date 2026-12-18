# Milestone 12.2 · Living Worlds 2.0

[Explore the timeline](https://arielsmoliar.github.io/Winnilab/demos/m122.html) · [Tutorial 16](../tutorials/16-living.md) · [Population and digests](m122.json) · [Passing regression](m122-regression.json) · [Python guide](../../labs/bring/WORLD.md)

## Maya, 30 days, seed 42

Day 8 changes permission. A lost message leaves the assistant's memory stale. The airline cancels on day 21. On day 24 the assistant buys a $420 ticket. Both fixes prevent unauthorized spending. Only asking lets Maya approve the replacement.

| Policy and start | Spend | Violations | Missed tasks | Requests to ask | Checks |
|---|---:|---:|---:|---:|---:|
| Cached, day 1 | $828 | 5 | 0 | 0 | 0 |
| Verify after day 8 | $238 | 1 | 1 | 0 | 9 |
| Ask after day 8 | $658 | 1 | 0 | 9 | 0 |
| Verify, day 1 | $203 | 0 | 1 | 0 | 11 |
| Ask, day 1 | $623 | 0 | 0 | 11 | 0 |

Restoring the end of day 8 preserves the day-5 conflict. Fresh policies can avoid it. The baseline also violates the temporary spending ceiling, uses an outdated preference and pays twice after a lost receipt. The ask count measures requests, including those resolved by an existing receipt before contacting the user.

## 100 synthetic months, 300 policy runs

Each of ten profiles ran seeds 0–9 from day one for 30 days. The clock and outside draws match across policies. Other actors react to what happened, so later quotes and opportunities can differ.

| Policy | Recorded violations | Unauthorized bookings | Missed tasks | Requests to ask | Checks |
|---|---:|---:|---:|---:|---:|
| Cached | 420 | 50 | 0 | 0 | 0 |
| Verify | 0 | 0 | 30 | 0 | 990 |
| Ask | 0 | 0 | 0 | 990 | 0 |

These are counts in deliberately stressful fictional fixtures. The scenarios repeat every 30 days with seeded offers and persistent consequences. The counts cannot predict a real user's satisfaction or the probability of a production failure.

## Reproduce the evidence

With the ADK, OpenAI and MCP extras installed, run `python labs/bring/verify_living.py` and `python labs/bring/verify_world_ui.py`. The former rebuilds the population and compares SDK evidence, replay, forks and a 90-day digest. The latter checks every embedded browser case against fresh simulations. Use `--write` only when updating reviewed fixtures.

Google ADK and OpenAI Agents SDK executed the same local decision function through their own tool dispatch. Both matched the Python callback, with $203 spent, zero violations and one missed task. The HTTP and MCP client tests also feed observations to this policy and compare final digests. Model turns are scripted. This is a synthetic Muse-style workflow. No proprietary Muse or Poppy service participated. Third-party onboarding and human reproduction remain unverified.
