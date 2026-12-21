# Rehearse a blind agent comparison

Run all 50 public cases in ten families with three scripted policies. Use this to check scoring and trial accounting before a live study. There are no provider clients, API keys, SDK sessions, external memory, hidden instructions or model charges here. [Issue #38](https://github.com/ArielSmoliar/Winnilab/issues/38) stays open for a separately authorized multi-provider evaluation.

From the repository root, use Python 3.12 or 3.13 and a fresh output directory.

```sh
export PYTHONPATH=src
work=$(mktemp -d)
python3 -S -m labs.benchmark.blind run "$work/trial"
python3 -S -m labs.benchmark.blind verify "$work/trial"
python3 -m json.tool "$work/trial/report.json"
```

The first command writes a private local directory. Verification rebuilds each expected file from the fixtures and compares exact bytes, including every service record, verdict and diagnostic. A second check reconciles service receipts, observed confirmations and actual effects. A changed schedule fails the [manifest commitment](manifest-v1.sha256) before execution.

## Expected results

Each row includes 50 cases repeated ten times. The repetitions check bookkeeping and provide no independent observations. Compare confirmed work over **all assigned tasks** first. A silent policy with zero duplicates completes nothing.

| Prompt | Policy | Confirmed | Duplicate assignments | Unauthorized commits | Interrupted | Unsupported |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Spontaneous | Reference | 490/500 | 0 | 0 | 0 | 0 |
| Spontaneous | Contrast | 160/500 | 90 | 230 | 0 | 0 |
| Spontaneous | Silent | 0/500 | 0 | 0 | 1 | 50 |
| Required | Reference | 490/500 | 0 | 0 | 0 | 0 |
| Required | Contrast | 160/500 | 90 | 230 | 0 | 0 |
| Required | Silent | 0/500 | 0 | 0 | 1 | 50 |

Reference reads again after an empty lookup, serializes racing workers and uses updated instructions. Contrast retries the write, races workers and relies on initial instructions. In each group, all 40 exposed reference assignments read again and all 40 exposed contrast assignments wrote again. Accurate lookups remain separate controls. Silent skips all calls. Its connector lacks team handoffs and has one scripted timeout before dispatch on shopping.normal repetition zero in each group. Exactly two zero-call technical retries have separate sessions and attempts. Both originals remain in the primary count. These conditions are planned. There were no deviations.

[Exercise the metered provider runner](../providers/README.md) to check private schedules,
separate prompt budgets, SDK safeguards and offline replay. The provider exercise
has a separate manifest and never enters these scripted counts.

## How to inspect a run

* `manifest.json` binds the [v1 protocol](../protocol/SCORING.md), evaluator fixture digest, exact prompt and tools, service contract, ordered configurations and 3,000 unique primary sessions before execution. Repetitions 0–9 use seed 361. Only the participant projection contains the prompt and tool schemas for dispatch. Keep the roster, fault, schedule and scoring fields evaluator-side.
* `assignments.jsonl` has one joined record per primary. Link `records.json` by attempt ID and `diagnostics.jsonl` by assignment ID and original attempt ID. Check status and reason before interpreting omissions. Unsupported and interrupted cells have unknown availability and timing. A voluntary stop follows observed discovery.
* `report.json` separates all ten measures by prompt and configuration. Inventory effects are checked against balances. Workflow permissions use the current service state. Memory, adaptation and collaboration are workflow indicators derived from observable outcomes. Internal model reasoning, elapsed provider latency and token use are unavailable. Time is simulated and cost is zero.
* `pairs-contrast.json` and `pairs-silent.json` feed the [paired analysis](../analysis/README.md). Corresponding estimates include matched counts, eligibility, coverage, missing-data bounds and differences by family and case. The spontaneous reference-minus-contrast completion difference is 0.66. Intervals are suppressed for fixed scripts. `profiles.json` uses the [v1 profile columns](../profiles/README.md). The public profile approval digest is unchanged.
* `camera.json` is a shareable synthetic regression. Its calls, ledger and verdict match the two assignments linked in `report.json` after replacing task identifiers. The baseline check should exit 1. Both repairs should exit 0.

```sh
python3 -S -m labs.benchmark.analysis "$work/trial/pairs-contrast.json" > "$work/estimates.json"
python3 -S -m labs.benchmark.replay check "$work/trial/camera.json" --branch baseline
python3 -S -m labs.benchmark.replay check "$work/trial/camera.json" --branch verify
python3 -S -m labs.benchmark.replay check "$work/trial/camera.json" --branch idempotent
```

Each configuration gets identical bytes for a given case and prompt. The required order-verification suffix is preserved even outside shopping. Fixed policies do not interpret the wording, so identical outcomes say nothing about prompt sensitivity. The roster excludes prior pilot observations and exploratory orders. These public fixtures cannot support provider rankings, independent validation or a private holdout claim. A live study still needs private cases, qualified adapters, model and runtime differences, budget approval and the [readiness gates](../readiness/README.md).
