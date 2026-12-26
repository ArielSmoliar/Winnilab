# Winnilab tutorials

**First time working with agents?** [Build your first agent](https://arielsmoliar.github.io/Winnilab/build.html) before choosing a tutorial. You’ll make decisions in a simulated camera shop, test the results, and get a Python example you can change.

Continue with [Connect your agent to an LLM](https://arielsmoliar.github.io/Winnilab/llm.html). Run the LLM in your browser. Try a request, review the suggested camera and test your original budget and checkout rules. Allow about 400 MB for the initial download.

Then [test your agent in Winnilab](https://arielsmoliar.github.io/Winnilab/llm.html#test). Use a live or recorded LLM answer. Check the match and the budget, spot a second purchase and replay the failure with your original rule. The guided test uses the same fictional store as [the camera connector](../../labs/bring/SHOPPING.md).

[Deploy your agent](https://arielsmoliar.github.io/Winnilab/deploy.html). Take your passing shopper to a public URL, verify a simulated order and learn to update or unpublish it. [Open the live example](https://arielsmoliar.github.io/Winnilab/shopper.html).

After launch, [monitor and improve your shopper](https://arielsmoliar.github.io/Winnilab/monitor.html). Ask for feedback, pick one change, verify the checkout rules and compare two versions. The practice path uses fictional replies and needs no deployment.

Have a task of your own? [Bring your own workflow](https://arielsmoliar.github.io/Winnilab/workflow.html) starts with plain English. Try the Refunds example to see how a lost reply can lead to paying twice. Review the steps, run the simulation, then compare a retry with checking the record first.

New to multi-agent systems? [Swarm Lab](https://arielsmoliar.github.io/Winnilab/swarm.html) introduces roles, delegation, parallel tasks and shared memory. Start with the four-agent customer support team. Follow one case from arrival to final answer, then change one rule. For a larger test, choose the enterprise invoice workload and check where work queues up.

Already have an agent? [Production trace import](https://arielsmoliar.github.io/Winnilab/trace.html) shows how to bring in a recorded run, check overlapping calls and replay events. Try the built-in support example first, then use your own sanitized export. Compare two timing assumptions before drawing conclusions about a slow call.

For coding teams, the independent [PR Review Lab](https://arielsmoliar.github.io/Winnilab/pr-review.html) walks through a swarm’s review queue. Choose a team and workload, measure a baseline, change the handoff and review order, then inspect individual PRs and export the comparison.

Start in the [playground](https://arielsmoliar.github.io/Winnilab/). [Try the camera](https://arielsmoliar.github.io/Winnilab/#checkout) or [use Python](https://arielsmoliar.github.io/Winnilab/#python). Then [inspect the Agent Security Lab preview](https://arielsmoliar.github.io/Winnilab/agent-security.html) and [compare seven configurations](../benchmark.md).

Maya received one hotel confirmation. The hotel held two rooms. Follow the same incident from a paper investigation through a controlled experiment.

[Search all 27 browser tutorials](https://arielsmoliar.github.io/Winnilab/#tutorials) without installing Python, or use the full guides below.

## Available now

| Tutorial | What you’ll do | What you need |
|---|---|---|
| [1 · Investigate a double booking](01-investigate.md) | Work backward from two hotel records to the earliest handoff you would change. | Five minutes and a browser |
| [2 · Test a retry policy](02-retry-policy.md) | Run six cases and find the one that breaks a seemingly successful recovery. | Ten minutes and Python 3 |
| [3 · Replay a failure](03-replay.md) | Generate a run and inspect the timeline, ledger and receipt | Five minutes, Python 3.12+ and a browser |
| [4 · Fork and compare](04-compare.md) | Test a control, preserve a booking key and reopen a child | Ten minutes, Python 3.12+ and a browser |
| [5 · Verify an offline handoff](05-offline.md) | Install [Winnilab 0.1.0](https://github.com/ArielSmoliar/Winnilab/releases/tag/v0.1.0), export a child and verify its bytes | A browser, Python 3.12 or 3.13 and the wheel |
| [6 · Port a Google ADK agent](06-port-agent.md) | Swap inventories, inject a lost confirmation and verify the retry against both services | A browser for the preview, Python 3.13 and Git for the live lab |
| [7 · Capture a timing regression](07-regression.md) | Compare three architectures, find a delayed duplicate and test a change | A browser for the offline grid, Python 3.13 and Git for fresh runs |
| [8 · Simulate a month of delegated bookings](08-living-worlds.md) | Lose a permission alert and compare how the personal and enterprise agents respond | A browser for the offline month, Python 3.13 and Git for fresh runs |
| [9 · Turn a disputed refund into a regression test](09-regression.md) | Diagnose an extra refund and run your own retry handler | A browser for the saved cases and Python 3.12 or 3.13 for the local lab |
| [10 · Check a fix across uncertain timings](10-evidence.md) | Load caller and ledger records, find the first duplicate and verify a fix | A browser and optionally Python 3.12 or 3.13 |
| [11 · Test your own agent](11-bring.md) | Export a scenario, map two tools or replace a personal or enterprise policy | Browser and optionally Python 3.13 |
| [12 · Check a fix against the whole suite](12-suite.md) | Diagnose a partial repair and compare two local policies | Browser and optionally Python 3.13 |
| [13 · Connect an existing reservation agent](13-connect.md) | Run a local application against a simulated ferry and inspect the ledger | Browser for the demo, Python 3.13 for fresh SDK runs |
| [14 · Build a simulated inventory](14-services.md) | Compare HTTP and MCP, configure tools and verify the final stock | Browser for the demo, Python 3.13 for local runs |
| [15 · Give a coding agent a reproducible test](15-runner.md) | Save a lost-reply regression and compare CLI and MCP verdicts | Browser or Python 3.13 |
| [16 · Trace a $420 charge back sixteen days](16-living.md) | Compare a checkpoint fork to a fresh policy and test a population | Browser or Python 3.13 |
| [17 · Did the timeout hide a second refund?](17-incident.md) | Reconstruct a duplicate, remove evidence and simulate a repair | Browser or Python 3.12 or 3.13 |
| [18 · Which retry took the extra camera?](18-forks.md) | Restore an inventory checkpoint, compare policies and build a custom demo | Browser or Python 3.13 |
| [19 · How did two passing agents refund twice?](19-team.md) | Inspect conflicting decisions and replay the handoff across message orderings | Browser or Python 3.12 or 3.13 |
| [20 · Can your team reuse a regression?](20-pilot.md) | Practice a setup trial and record repeat CI use privately | Browser |
| [21 · Share a fix with a teammate](21-workspace.md) | Save both versions, reopen them and check a regression | Browser or Python 3.13 |
| [22 · Did the traveler approve $62?](22-interop.md) | Compare changed terms, withdrawal, approval and retry evidence | Browser or Python 3.12 or 3.13 |
| [23 · Can Checkout still spend $48?](23-governance.md) | Recheck the full chain of authority at settlement | Browser or Python 3.12 or 3.13 |
| [24 · What did a budget freeze cost?](24-enterprise.md) | Simulate a month of procurement, finance and inventory | Browser or Python 3.12 or 3.13 |
| [25 · Can a retry book a second seat?](25-reliability.md) | Compare two reservation agents and keep the fix in CI | Browser or Python 3.13 |
| [26 · Did the fault actually fire?](26-validation.md) | Rehearse an independent trial and trace an inconclusive result | Browser or Python 3.13 |
| [27 · Can Finance send the update safely?](27-agent-security.md) | Inspect the proposal, stop a leak, verify a repair and trace a late purchase | Browser and optional Python 3.12 or 3.13 with the M24 checkout |

All examples use fictional data. Tutorial 27 has a [live walkthrough](https://arielsmoliar.github.io/Winnilab/agent-security.html) and a [standalone debugger](../demos/m24-debugger.html).

## Adding a tutorial

Publish a walkthrough alongside each user-facing milestone. Start with a question, state the prerequisites, link a small synthetic input, and give the reader one change to try. Show the expected result and how to investigate a different one. Verify every step from a clean checkout before marking the tutorial available here and in the [roadmap](../../ROADMAP.md).
