# Optional Winnilab labs

[Try the twenty-seven browser tutorials](https://arielsmoliar.github.io/Winnilab/#tutorials) with fictional data, or run a lab locally to change the inputs. All milestones through 22 are in the default checkout. The [core package](../README.md#run-it-locally) installs without the labs or their SDKs.

**[Agent Security Lab](https://arielsmoliar.github.io/Winnilab/grok-bot.html)** · [Follow Tutorial 27](../docs/tutorials/27-agent-security.md) or [verify a downloaded regression](security/CLI.md). The browser preview is public. The [full CLI](security/CLI.md) is available on main.

**[Start with the M24 preview](../docs/quickstart.md)** · Compare email controls and competing purchases in the [browser](https://arielsmoliar.github.io/Winnilab/play.html) or run `python3 play.py` from the checkout. No package installation required.

## Pick an experiment

Use a fresh virtual environment from the repository root. Python 3.13 works for every row. The two refund labs also run on Python 3.12. Each install command includes the local packages it needs.

| Question | Walkthrough | Install |
| --- | --- | --- |
| Am I testing a detector or comparing agents? | [26 · Benchmark protocol](benchmark/README.md) | Python 3.12 or 3.13, standard library only |
| Can a blocked email still leave a task unfinished? | [24 · Agent Security Lab](security/DEBUGGER.md) | Browser or Python 3.12 or 3.13, standard library only |
| Did the fault fire, and can someone else reproduce it? | [22 · Independent validation](../docs/tutorials/26-validation.md) | [Start the timer before installation](validation/README.md) |
| Can I fork my agent’s retry and keep the fix in CI? | [21 · Reliability Studio](../docs/tutorials/25-reliability.md) | `python -m pip install . './labs/bring[adk]'` |
| Does a Google ADK agent recover when a confirmation gets lost? | [4 · Portability](../docs/tutorials/06-port-agent.md) | `python -m pip install . ./labs/portability` |
| When does a retry create a duplicate reservation? | [5 · Experiment Studio](../docs/tutorials/07-regression.md) | `python -m pip install . ./labs/portability ./labs/studio` |
| What happens when a personal agent misses a permission change? | [6 · Living Worlds](../docs/tutorials/08-living-worlds.md) | `python -m pip install . ./labs/portability ./labs/worlds` |
| Which SDKs and protocol rules are tested? | [6 · Compatibility](compatibility/README.md#run-all-checks) | [Install the pinned test tools and run 292 cases](compatibility/README.md#run-all-checks) |
| Can my Python handler prevent a second refund? | [7 · Incident to Regression](../docs/tutorials/09-regression.md) | `python -m pip install . ./labs/regression` |
| Does the fix work for every plausible timestamp? | [8 · Evidence Lab](../docs/tutorials/10-evidence.md) | `python -m pip install . ./labs/regression ./labs/evidence` |
| Can my agent recover without an extra charge? | [9 · Bring your own agent](../docs/tutorials/11-bring.md) | [Pick a target and SDK extras](bring/README.md) |
| Does the fix pass the whole suite? | [10 · Regression Studio](../docs/tutorials/12-suite.md) | [Choose a starter](bring/STARTER.md) |
| Can my own app recover a lost receipt? | [11 · Agent Connect](../docs/tutorials/13-connect.md) | `python -m pip install . './labs/bring[adk]'` |
| Do HTTP and MCP record the same stock changes? | [12 · Service Lab](../docs/tutorials/14-services.md) | `python -m pip install . './labs/bring[mcp]'` |
| Can my coding agent save a regression? | [12.1 · Test Runner](../docs/tutorials/15-runner.md) | `python -m pip install . './labs/bring[mcp]'` |
| Why did a stale permission cause a purchase weeks later? | [12.2 · Living Worlds](../docs/tutorials/16-living.md) | `python -m pip install . ./labs/bring` |
| Did a timed-out request still post a refund? | [13 · Incident Lab](../docs/tutorials/17-incident.md) | `python -m pip install . ./labs/regression ./labs/evidence` |
| Can I repair one order without repeating its checkout? | [14 · Fork Lab](../docs/tutorials/18-forks.md) | `python -m pip install . ./labs/bring` |
| Can two passing agents issue a duplicate refund? | [14.1 · Team Lab](../docs/tutorials/19-team.md) | `python -m pip install . ./labs/regression` |
| Can our team repeat a regression in CI? | [15 · Adoption pilot](../docs/tutorials/20-pilot.md) | Browser and [pilot guide](pilot/README.md) |
| How can an engineer share a fix with a product manager? | [16 · Workspace](../docs/tutorials/21-workspace.md) | `python -m pip install . ./labs/bring` |
| Can a push succeed while a driver misses the deadline? | [Insurance replay](../docs/demos/insurance.html) | [Python 3.12 or 3.13](notifications/README.md), no install |
| Did the traveler approve $62? | [18 · Poppy Lab](../docs/tutorials/22-interop.md) | [Python 3.12 or 3.13](interop/README.md) |
| Can Checkout still spend $48? | [19 · Delegation Lab](../docs/tutorials/23-governance.md) | [Python 3.12 or 3.13](governance/README.md) |
| What did a budget freeze cost? | [20 · Enterprise Lab](../docs/tutorials/24-enterprise.md) | [Python 3.12 or 3.13](enterprise/README.md) |

## Try Evidence Lab

A customer requested $48. The agent reports success, but the ledger shows $96. From the repository root, use the two fictional records to check 241 possible arrival times.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install . ./labs/regression ./labs/evidence
winnilab-evidence analyze labs/evidence/examples/caller.json labs/evidence/examples/ledger.json -o evidence.local.json
winnilab-evidence verify evidence.local.json
winnilab-evidence check evidence.local.json --deadline-ms 431
```

The final check should pass. Try `--deadline-ms 430` to see the last failing deadline. [Inspect the first duplicate in your browser](https://arielsmoliar.github.io/Winnilab/demos/m8.html) or [verify the evidence format](evidence/README.md).

## Contribute a check

Use fictional inputs. Include a case that reproduces the failure and one that prevents it. See the [contributor guide](../CONTRIBUTING.md) for the test commands and the [roadmap](../ROADMAP.md) for open trials.
