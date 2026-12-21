# Can a batch stop without buying twice?

Run the [scripted pilot](README.md) for the 60 expected policy outcomes. Use this exercise to see what happens when a provider has a budget or a missing capability. The CLI uses a local fixture at **one simulated cent per turn**. It spends no money.

## Rehearse in a fresh folder

From the repository root on macOS or Linux, use Python 3.12 or 3.13 and a local filesystem. With no arguments the pilot only previews the plan. Save the printed commitment separately from the private journal. Use a new folder for each prompt group.

```sh
export PYTHONPATH=src
mkdir -p .work
python3 -S -m labs.benchmark.pilot
python3 -S -m labs.benchmark.pilot plan .work/limited --metered \
  --max-calls 360 --max-cents 360 --ceiling-cents 1 > .work/preview.json
cat .work/preview.json
seal=$(python3 -c 'import json; print(json.load(open(".work/preview.json"))["commitment"])')
python3 -S -m labs.benchmark.pilot run .work/limited --metered --commitment "$seal"
```

Expect exit **1**. In this exercise the two fixture configurations use the same single-worker decisions. Four assignments require concurrent refund workers and are unsupported. Their original slots remain visible. For the default seed the other 56 complete, reserving 188 turns. Execution completion includes wrong outcomes. The scripted pilot separately exercises both worker policies. Try a new plan with a single cent and verify the provider stops before a second call.

After an interruption run `resume` with the original commitment. It skips every attempted assignment, including failures and ambiguous writes. A timeout or a rate limit stops that pass. Reusing the same plan cannot increase either limit. `verify` reconstructs the service replies and ledger with no provider or network. It writes an optional redacted snapshot into a new directory.

```sh
python3 -S -m labs.benchmark.pilot resume .work/limited --metered --commitment "$seal"
python3 -S -m labs.benchmark.pilot verify .work/limited --metered --commitment "$seal" --export .work/status
wc -l .work/status/rows.jsonl
cat .work/status/summary.json
```

Exit 0 means all primaries completed. Exit 1 means gaps remain. Exit 2 indicates invalid input or evidence. The above commands keep returning 1 because unsupported assignments remain unsupported. Reconciliation uses planned = missing + stopped + complete and started = stopped + complete. A budget stop during a turn counts as stopped. Unstarted work after exhaustion stays missing. A provider without a response can still bill the reservation. Confirmed spend on verified completions is a lower bound. Reservations across all attempts are the conservative upper bound.

## File contract

The private `dispatch.json` contains a sealed schedule with matched seeds, two configuration pins, randomized order, separate session and attempt identities, the prompt group, digests of the compiled cases and holdout, and the budget. The public seed reproduces development controls only. Keep the directory private. The commitment checks a plan against the retained original. The journal needs trusted, durable local storage. Editing or restoring an older journal can compromise accounting. Never dispatch from an imported directory.

The export contains one row per original slot in schedule order. It excludes raw replies, scenario assignments, provider settings, private task IDs and seeds. Here is the first example row.

```json
{"adapter":"python","arm":"reference","calls_reserved":4,"confirmed_cost_cents":4,"outcome":"missing","slot":0,"state":"complete"}
```

Here the fixture answered but failed to complete the purchase. The slot still counts in the outcome denominator. Review any export for disclosure before sharing.

## Boundary for a future approved run

The CLI has no registered live provider. Passing `--live` cannot select a provider from evidence. The [Python interface](dispatch.py) accepts two operator-supplied, trusted, stateless adapters. Each must make at most one bounded request per turn, disable SDK retries, and enforce its own price and time ceilings. The 1,000 ms service deadline is simulated time. Configure a separate provider wall timeout.

1. After separate approval, pin the two configurations, exact protocol, isolated session behavior, prompt group, model and SDK revisions and provider ceilings. Use `dispatch.prepare` with a fresh private seed, explicit `live=True`, positive integer `max_calls`, `max_cents` and `ceiling` per call. Review `dispatch.preview`. Retain the commitment returned by `dispatch.create` outside the work folder.
2. A second explicit `live=True` and the matching trusted `providers` mapping are required by `dispatch.run`. Only a copy of the prompt, visible tools and reply history crosses the boundary. The provider returns an action and billed integer cents. Choose a listed operation with the assigned task arguments supplied by the evaluator, or finish with `confirmed`, `stop` or `escalate`. Up to six turns are allowed. These constrained choices test the batch mechanism. Broader agent qualifications remain separate.
3. Exclusive intent and a full ceiling reservation precede each request. The POSIX lock prevents concurrent dispatch. Unknown charges or a charge above the ceiling block further dispatch for reconciliation. Check provider billing independently. A fresh attempt after an uncertain commit is prohibited.
4. A reviewed first-turn `NoResponseBeforeDispatch` with no answer and zero service actions can receive one explicitly authorized diagnostic via `diagnostic_slot`. No automatic retries run. The diagnostic has a new session and attempt linked to the original, shares the original limits and appears under its original row. Its costs are separate and it can never replace a primary.

Run `python3 -m pytest -q labs/benchmark/pilot/test_dispatch.py` for local fakes covering cancellation, provider rate limits, billing disputes, quarantine, diagnostics, budget exhaustion and offline replay.
