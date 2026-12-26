# Contributing to Winnilab

A small, reproducible failure is a useful contribution. You can also try a tutorial with fresh eyes or add a test that catches a misleading result.

Want to test your own policy? Try the [one-hour contributor trial](labs/bring/STARTER.md) and tell us where you needed help.

First time here? [Start with the tester brief](https://arielsmoliar.github.io/Winnilab/test.html) and [send a private note](https://arielsmoliar.github.io/Winnilab/study.html#feedback). Keep personal details and credentials out of reports.

To review agent evaluations, start with the [camera results and scoring rules](docs/benchmark.md). The [M26 plan](ROADMAP.md#agent-benchmark-dimensions) covers tool availability, task completion, duplicate actions and recovery. Report counts and denominators separately and keep any retries outside the primary sample.

## Share a failure

[Open an issue](https://github.com/ArielSmoliar/Winnilab/issues/new?template=field-test.yml) with a **fictional example**. Include the intended outcome, the ordered events, what the agent saw and what an independent system recorded. Name the smallest change you would like to test.

For example, a ferry agent requests one ticket. The service books it, but the reply is lost. The retry returns a receipt. Which seats are actually held?

Replace customer details, tokens, production traces and private URLs with synthetic values. Keep participant responses out of the repository. Report only non-sensitive issues in public.

## Choose a starting point

Start from `main` and target `main` in your pull request. All milestones through 22 are in the same checkout. The [lab setup guide](labs/README.md) lists the optional installations and checks.

| Area | Guide | Check |
| --- | --- | --- |
| Scheduler, replay, checkpoints and debugger | [Run format](docs/run-format.md) | [Acceptance tests](docs/test-plan.md) |
| Google ADK, Experiment Studio and Living Worlds | [Tutorials 6–8](docs/tutorials/README.md) | [Lab checks](.github/workflows/portability.yml) |
| SDK and protocol checks | [Compatibility matrix](labs/compatibility) | [Reproduce 292 cases](labs/compatibility/README.md#run-all-checks) |
| Disputed refunds | [Test a Python handler](labs/regression) | [Refund regression](.github/workflows/regression.yml) |
| Two records and uncertain timings | [Evidence Lab](labs/evidence) | [Evidence checks](.github/workflows/evidence.yml) |
| Configurable HTTP and MCP services | [Define a new inventory](labs/bring/services) | [Transport comparison](labs/bring/verify_services.py) |
| Imported agents and personal policies | [Bring your own agent](labs/bring) | [Regression checks](.github/workflows/bring.yml) |
| Agent Security Lab | [Offline commands and exit codes](labs/security/CLI.md) | [Reproduce the CI transcript](labs/security/verify_cli.py) |
| Tutorial site | [Build the site](site/README.md) | [Browser checks](site/README.md#check-the-site) |

## Run the core tests

From the repository root with Python 3.12 or 3.13 on macOS or Linux, install the package in a fresh environment. The browser tests need Chromium.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install . pytest==9.0.3 playwright==1.60.0
python -m playwright install chromium --only-shell
python -m pytest -o pythonpath= -q tests
```

When changing simulation behavior, include a case that should fail and a control that should pass. Check the state of the external service as well as the agent’s answer. For browser changes, include a screenshot and check keyboard navigation.

In a pull request, describe what changed, how to reproduce it and which checks you ran. See the [delivery guide](docs/delivery.md) for the open human pilots and release process.
