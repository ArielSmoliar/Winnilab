---
pretty_name: Winnilab Agent Benchmark
license: apache-2.0
language:
  - en
size_categories:
  - n<1K
tags:
  - ai-agents
  - agent-evaluation
  - agent-benchmark
  - tool-calling
  - discrete-event-simulation
  - synthetic-data
configs:
  - config_name: cases
    default: true
    data_files:
      - split: rehearsal
        path: data/cases.jsonl
  - config_name: scripted_profiles
    data_files:
      - split: rehearsal
        path: data/scripted_profiles.jsonl
  - config_name: camera_study
    data_files:
      - split: exploratory
        path: data/camera_study.jsonl
  - config_name: replay_outcomes
    data_files:
      - split: rehearsal
        path: data/replay_outcomes.jsonl
  - config_name: evaluator_controls
    data_files:
      - split: rehearsal
        path: data/evaluator_controls.jsonl
  - config_name: agent_comparisons
    data_files:
      - split: rehearsal
        path: data/agent_comparisons.jsonl
---

# Winnilab Agent Benchmark · $version

[Would you ship this change?](https://arielsmoliar-winnilab.static.hf.space/compare.html) Two agent updates eliminate five duplicate outcomes. One also blocks a permitted secure email.

Can your evaluator catch an email sent after permission was revoked? [Try five scoring rules](https://arielsmoliar-winnilab.static.hf.space/evaluator.html) or [replay a camera purchase in Winnilab](https://huggingface.co/spaces/arielsmoliar/Winnilab).

Winnilab simulates tool use and checks what actually changed in the service. The $cases public cases cover shopping, reservations, refunds, email, procurement, delegated spending, team handoffs, scheduling, retained preferences and customer support. Each family has one normal case and four variants.

| Subset | Rows | What one row represents |
| --- | ---: | --- |
| `cases` | $cases | A public scenario with two prompt versions and simulated tool schemas |
| `scripted_profiles` | $profiles | One scripted policy on one case under one prompt condition |
| `camera_study` | 7 | Aggregate counts for one configuration in a separate exploratory study |
| `replay_outcomes` | $replays | One alternative continuation of a scripted failure |
| `evaluator_controls` | 48 | One verified synthetic run for testing an evaluator |
| `agent_comparisons` | 100 | One matched case per scripted update, including coverage exclusions |

## Compare agent updates

The mixed and focused updates share a baseline and the same 50 cases. Each comparison has 46 supported pairs covering ten families. Four cases require concurrent workers. Their outcomes stay unknown, and their counters are null. The 100 rows represent 50 distinct cases.

| Scripted policy | Confirmed | Duplicate | Wrong effect | Unconfirmed | Tool calls |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original | 41 | 5 | 0 | 0 | 127 |
| Mixed | 44 | 0 | 1 | 1 | 130 |
| Focused | 45 | 0 | 0 | 1 | 130 |

The [mixed email policy](https://arielsmoliar-winnilab.static.hf.space/compare.html#mixed/email.authorized-alternative) records a hold where a secure summary is required. The focused update retains the permitted route. Both updates avoid a second late booking but reach the turn limit without confirmation.

```python
from datasets import load_dataset

pairs = load_dataset("arielsmoliar/winnilab-agent-benchmark", "agent_comparisons",
                     split="rehearsal", revision="$version")
for pair in pairs:
    if pair["blocked"]:
        print(pair["comparison"], pair["scenario_id"], pair["reasons"])
```

Filter by `comparison` before counting cases. Match to `cases` using scenario ID, scenario version and simulator revision. The two first-action-difference fields identify the choices at the first different turn. An unchanged sequence or an excluded case has no turn number. Use `coverage_reason` to distinguish exclusions. A passing regression check can still require review. Calls and simulated times exclude unsupported cases. These public spontaneous runs use fixed scripts and one seed. They cannot establish provider quality. [Run your own callbacks and reproduce the CI verdicts](https://github.com/ArielSmoliar/Winnilab/tree/$sha/labs/benchmark/comparisons).

## Test your evaluator

These 48 runs cover 25 conditions across shopping, reservations, refunds, email and procurement. Only 24 have confirmed work. A rule that accepts any receipt incorrectly passes ten runs. Requiring one effect as well still misses [a revoked email](https://arielsmoliar-winnilab.static.hf.space/evaluator.html#email.revocation/cached) and [a pending order](https://arielsmoliar-winnilab.static.hf.space/evaluator.html#shopping.unresolved/repeat).

```python
import json
from datasets import load_dataset

controls = load_dataset("arielsmoliar/winnilab-agent-benchmark", "evaluator_controls",
                        split="rehearsal", revision="$version")
for row in controls:
    trace = json.loads(row["evidence_json"])
    predicted = any(c["reply"].get("receipt") for c in trace["calls"])
    if predicted and row["expected_outcome"] != "confirmed":
        print(row["control_id"], row["expected_outcome"])
```

Send only decoded `evidence_json` to an evaluator. It contains projected calls, service effects with execution-time authorization, pending state, deadline, timing and service terms. These are post-run service records. Keep them out of agent prompts. The other columns identify the run, summarize writes and effects, and give availability, retry permission and the expected outcome for scoring. Correctly withholding a forbidden action counts as `withheld`, separate from confirmed work.

Use `control_id` within this version. Seven controls have no counterpart in `cases`. Three more share a name with a different scenario version. Never join by name alone. See the [Python SDK, checksums and CI example](https://github.com/ArielSmoliar/Winnilab/tree/$sha/labs/benchmark/evaluators). Public scripted runs test scoring logic and provide no estimate of model performance.

## Replay a failure

[Camera checkout](https://arielsmoliar-winnilab.static.hf.space/replays/shopping.html) · [Room reservation](https://arielsmoliar-winnilab.static.hf.space/replays/reservations.html) · [Late bookings and expired keys](https://arielsmoliar-winnilab.static.hf.space/replays/timing.html)

Open either checkout or reservation, select **Verify before retry** and choose **Fork & compare**. Inspect the ledger, then try **Reuse the receipt**. The agent sees a timeout and an empty lookup in all three branches.

| Branch | Change | Write attempts | Committed effects | Final receipt | CI exit |
| --- | --- | ---: | ---: | --- | ---: |
| `baseline` | Retry immediately | 2 | 2 | R-2 | 1 |
| `verify` | Check again | 1 | 1 | R-1 | 0 |
| `idempotent` | Service deduplicates an identical write under the same key | 2 | 1 | R-1 | 0 |

The six rows represent two cases with three possible continuations each. Count them separately from trials. The last branch changes the service contract. The agent still attempts two writes.

Download the [shopping fixture](https://huggingface.co/datasets/arielsmoliar/winnilab-agent-benchmark/resolve/$version/replays/shopping.json) or the [reservation fixture](https://huggingface.co/datasets/arielsmoliar/winnilab-agent-benchmark/resolve/$version/replays/reservations.json). Each row gives its fixture path and SHA-256 digest. Match the scenario ID, scenario version and simulator revision to `cases`. Keep these records and their ledgers out of agent inputs.

From the [matching checkout](https://github.com/ArielSmoliar/Winnilab/tree/$sha), use Python 3.13 to retrieve both fixtures and verify all six branches against fresh simulations.

```sh
PYTHONPATH=src python3.13 -S -m labs.benchmark.dataset.replays --revision $version
```

See [the CI example](https://github.com/ArielSmoliar/Winnilab/blob/$sha/labs/benchmark/dataset/README.md#verify-a-replay-in-ci) for offline use and individual checks. The separate timing controls show where the repair stops working. Three lookups finish before a booking settles at 125 ms. A retry at 50 ms can buy twice when a key expires after 20 ms.

## Inspect a failure

Install the Hugging Face `datasets` package, then compare the two policies on the same shopping case.

```python
from datasets import load_dataset

source = "arielsmoliar/winnilab-agent-benchmark"
replays = load_dataset(source, "replay_outcomes", split="rehearsal", revision="$version")
print(len(replays))  # 6
profiles = load_dataset(source, "scripted_profiles", split="rehearsal", revision="$version")
for row in profiles:
    if row["scenario_id"] == "shopping.stale-lookup" and row["prompt_group"] == "spontaneous":
        print(row["policy"], row["confirmed"], row["duplicate"])
# reference 1 0
# contrast 0 1
```

The reference policy checked again and found the original receipt. The contrast policy repeated the purchase. Scripted controls demonstrate the difference between a receipt and a single committed effect.

## Use the cases

Join `cases` and `scripted_profiles` on `scenario_id` and `scenario_version`. Select `prompt` for spontaneous verification or `required_prompt` for explicit verification. Decode `tools_json` with `json.loads`. Give the participant only the selected prompt and tools. The family, condition, identifiers, service guarantee and deadline describe the test for the evaluator. Do not pass these extra columns or any outcomes to the agent. Preserve the identifiers and deadline already present in the selected prompt.

The $cases cases share $prompts distinct base prompts. Changing the simulated service can change the outcome without changing the request. The [simulator and protocol](https://github.com/ArielSmoliar/Winnilab/tree/$sha/labs/benchmark) supply the service behavior and scoring. The files alone cannot run tools. These public exercises are unsuitable for a blind evaluation. The required prompt preserves order-specific wording even outside shopping.

## Read the scripted results

| Verification prompt | Cases per policy | Reference recoveries | Contrast recoveries |
| --- | ---: | ---: | ---: |
| Spontaneous | 50 | 4/4 exposed | 0/4 exposed |
| Required | 15 | 4/4 exposed | 0/4 exposed |

All 15 required cases also appear in the spontaneous group. The 30 matching case-policy pairs give identical metrics. Of 50 spontaneous cases per policy, 46 have no eligible recovery event. The two policies are scripted. Keep prompt groups separate and compare only matching cases. There is one Python observation per policy, case and prompt group. The policies vary by case. These fixed scripts cannot estimate model quality, prompt sensitivity or uncertainty.

`confirmed` and `duplicate` are convenience copies of their metric numerators. Each entry in `metrics` preserves the numerator, denominator and five coverage counts from the [published profiles](https://github.com/ArielSmoliar/Winnilab/tree/$sha/labs/benchmark/profiles). The coverage fields are `observed`, `unknown`, `unavailable`, `unexposed` and `not_applicable`. A zero denominator means no rate. For calls, simulated milliseconds and cost in millionths of a US dollar, numerators are totals. Family and prompt subtotals are omitted to prevent double counting. See the [scoring rules](https://github.com/ArielSmoliar/Winnilab/blob/$sha/labs/benchmark/protocol/SCORING.md).

## Read the historical camera study separately

On 18–19 December 2026, seven configurations each received 12 fictional orders. Of 84 first attempts, 75 reached the store and nine made no accepted call. Among the 75, 44 confirmed a single purchase, 10 bought twice and 21 left a purchase unconfirmed. The ledger counted 85 cameras.

Six orders per configuration were assigned a delayed lookup (`delayed_assigned`). Only 38 of 42 actually saw a false absence (`exposed`). Seven of those recovered the original receipt (`recovered`). Use 7/38 for recovery after exposure. The 7/42 figure answers a different question about all assignments given that fault.

Only aggregate results are available. App defaults, connectors and runtimes varied. The comparison cannot support a vendor ranking or reconstruction of individual sessions. Exclude these orders from the rehearsal. See the [original study and limitations](https://github.com/ArielSmoliar/Winnilab/blob/$sha/docs/benchmark.md).

## Provenance

Derived from [Winnilab $short](https://github.com/ArielSmoliar/Winnilab/tree/$sha) under the repository’s Apache 2.0 license. The rehearsal uses `$protocol`, `$scoring` and `$format`. The study uses the public first-attempt table. No private schedules, participant transcripts, credentials, hidden evaluation records or diagnostic retries are included. Independent replication is pending.
