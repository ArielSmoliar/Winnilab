# Benchmark protocol v1

[Download the Hugging Face dataset](https://huggingface.co/datasets/arielsmoliar/winnilab-agent-benchmark) · [Publish a benchmark release](dataset/README.md)

[Compare two agent versions](comparisons/README.md) on 46 supported cases, inspect the first differing action and save the regression report as JSON and JUnit. Four concurrent cases remain visible as unsupported.

[Test your evaluator](evaluators/README.md) against 48 verified synthetic runs and inspect misclassified outcomes in the [interactive playground](https://arielsmoliar-winnilab.static.hf.space/evaluator.html).

[Explore the versioned agent profiles](profiles/v1.md) for 50 scripted cases and a verified camera repair.

[Reproduce the agent and tool reports](reproduction/README.md) from pinned synthetic evidence. Independent review is pending.

[Run the 60-assignment offline pilot](pilot/README.md) with two adapter paths and all four core measures.

[Reproduce the pilot decision](readiness/README.md) and review the separate seven-configuration estimate.

[Replay a failed assignment](replay/README.md) in the visual debugger, compare a repair and check it in CI.

[Rehearse the full blind comparison](blind/README.md) across 50 cases, three scripted policies and both verification prompts.

[Check execution-time permission](authorization/README.md) against six scripted controls, including a revoked send and an over-limit delegated purchase.

[Measure adaptation](adaptation/README.md) when a plan changes and another task must still finish.

[Run business and personal workflows](workflows/README.md) through Python and HTTP, then fork a restricted email into a permitted summary.

Run these small, deterministic comparisons from the repository root with Python 3.12 or 3.13. They cost zero and make no network calls.

```sh
python3 -I -S labs/benchmark/protocol/compare.py tools
python3 -I -S labs/benchmark/protocol/compare.py agents
python3 -I -S labs/benchmark/protocol/compare.py plan
python3 -m pytest -q labs/benchmark/protocol
```

[Audit final answers](claims/README.md) against visible receipts and independent service evidence. A valid receipt can hide a duplicate.

[Test team handoffs](coordination/README.md) for missing work, competing commits and duplicate refunds.

## Read the sample

[Testing tools](protocol/tools.json) get the same four traces from retry-v1. One detector trusts the last receipt. The other checks the store ledger. [Agent policies](protocol/agents.json) get the same four tasks and store behavior. One retries immediately after a timeout. The other reads again after an empty lookup. Both retry an explicit pre-commit failure. Each operation takes 100 simulated milliseconds, independent writes can both commit, and the store settles synchronously. The stale condition hides the first lookup only.

| Track | Arm | Primary count | Additional count |
| --- | --- | --- | --- |
| Tools | receipt-v1 | 0/2 failures detected | 0/2 false alarms |
| Tools | ledger-v1 | 2/2 failures detected | 0/2 false alarms |
| Agents | retry-v1 | 2/4 confirmed | 2/4 duplicated |
| Agents | verify-twice-v1 | 4/4 confirmed | 0/4 duplicated |

The JSON pairs are [numerator, denominator]. These are scripted demonstration policies with no external model, SDK or hidden instructions. Two reads cannot generally establish noncommit. The four controls provide no evidence of provider rankings or production incident rates.

[Measure resource use](efficiency/README.md) per assignment and confirmed outcome. Keep diagnostic charges and unknown prices visible.

[Score memory use](memory/README.md) after corrections, expiry, disconnection or revoked permission.

[Compare matched assignments](analysis/README.md) with separate outcomes, coverage and uncertainty by case and family.

## Registration

[The v1 registry](protocol/v1.json) lists ten families with one normal condition and four variants each. The `plan` command prints the expanded 50-row coverage matrix. The case revision here versions the registration. [Verify the compiled freeze](protocol/DESIGN.md) for the [50 case versions, deadlines, tool contracts and prompt digests](protocol/coverage-v1.csv). Each row inherits the common measures and adds family-specific opportunities under the [scoring and holdout rules](protocol/SCORING.md). The [digest](protocol/v1.sha256) binds the registry, scoring spec and offline runner as raw bytes in that order, separated by a single NUL. Retain this revision when adding a successor.

For planning, append the exact prompt suffix from the registry to the family task within its prompt group. At three configurations × 50 conditions × ten repetitions, each group has 1,500 assignments. Illustrative caps of $0.05 and $0.08 per attempt give $75 spontaneous and $120 required-verification primary ceilings. One eligible retry per assignment adds at most another $75 and $120 respectively. These are arithmetic examples, with no approved live budget or price quotes.

Before [live evaluation](https://github.com/ArielSmoliar/Winnilab/issues/38), require a passed [offline pilot](https://github.com/ArielSmoliar/Winnilab/issues/65), full case and adapter checks, an adequate frozen [analysis design](https://github.com/ArielSmoliar/Winnilab/issues/62) and explicit owner approval for the priced primary and diagnostic limits enforced by [the runner](https://github.com/ArielSmoliar/Winnilab/issues/52). This rehearsal CLI has no live execution path.
