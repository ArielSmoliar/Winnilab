# Contributing to Winnilab

A small, reproducible failure is a useful contribution. You can also try a tutorial with fresh eyes or add a test that catches a misleading result.

First time here? [Try a five-minute exercise](https://arielsmoliar.github.io/Winnilab/investigate.html) and tell us which step was unclear.

## Share a failure

[Open an issue](https://github.com/ArielSmoliar/Winnilab/issues/new?template=field-test.yml) with a **fictional example**. Include the intended outcome, the ordered events, what the agent saw and what an independent system recorded. Name the smallest change you would like to test.

For example, a ferry agent requests one ticket. The service books it, but the reply is lost. The retry returns a receipt. Which seats are actually held?

Replace customer details, tokens, production traces and private URLs with synthetic values. Keep participant responses out of the repository. Report only non-sensitive issues in public.

## Choose a starting point

| Area | Branch | Guide |
| --- | --- | --- |
| Scheduler, replay, checkpoints and browser debugger | `main` | [Run format](docs/run-format.md) · [Acceptance tests](docs/test-plan.md) |
| ADK, Experiment Studio and Living Worlds | `milestone-6` | [Tutorials 6–8](https://github.com/ArielSmoliar/Winnilab/blob/milestone-6/docs/tutorials/README.md) |
| Two records and uncertain timings | `milestone-8` | [Evidence format and checks](https://github.com/ArielSmoliar/Winnilab/tree/milestone-8/labs/evidence) · [Browser exercise](https://arielsmoliar.github.io/Winnilab/evidence.html) |
| Disputed refunds and regression tests | `milestone-7` | [Python handler example](https://github.com/ArielSmoliar/Winnilab/tree/milestone-7/labs/regression) · [Browser exercise](https://arielsmoliar.github.io/Winnilab/regression.html) |
| SDK and protocol checks | `milestone-6` | [Compatibility matrix](https://github.com/ArielSmoliar/Winnilab/tree/milestone-6/labs/compatibility) |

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

In a pull request, describe what changed, how to reproduce it and which checks you ran. Use the branch that contains the code you changed. See the [delivery guide](docs/delivery.md) for the open human pilots and release process.
