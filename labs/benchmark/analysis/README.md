# Compare paired outcomes

Use Python 3.12 or 3.13 from the repository root. No packages or API keys are required. The [example](example.json) is an arithmetic check. Run the [offline pilot](../pilot/README.md) to use a real runner directory.

```sh
export PYTHONPATH=src
python3 -S -m labs.benchmark.analysis labs/benchmark/analysis/example.json
python3 -S -m labs.benchmark.analysis .work/trial --adapter python
python3 -S -m labs.benchmark.analysis .work/trial --adapter http
```

Look for the table with both family and condition set to null. The synthetic example has four paired cases. The candidate confirms 3/4 and the baseline 2/4. Two pairs favor the candidate, one ties and one favors the baseline. The difference is +0.25 with a synthetic interval of [−0.5, 1]. The diagnostic linked to id0 adds no primary work. Each single-case table suppresses its interval.

For each pilot transport the verified reference confirms 14/15 and the contrast 3/15. Verify the full directory before selecting either half. These policies vary by condition. Treat the two transport paths as replications of the same controls. Scripted runs show counts and differences with no inferential interval. Neither example is evidence of a provider's performance.

## Run all ten families

Verify the [35 additional cases](../workflows/README.md) before including their indicators. Each transport contributes 50 distinct cases and 100 assignments, including the pilot. The report omits the private pairing map. Never publish the source manifests.

```sh
python3 -S -m labs.benchmark.workflows --suite all --save .work/extra.json
python3 -S -m labs.benchmark.analysis .work/trial --workflows .work/extra.json
```

For one transport the reference confirms 49/50 and the contrast confirms 10/50. These descriptive rates include all assigned work. The policy is fixed per case and there is no independent provider sample. Do not use these numbers to rank agents.

## Input and interpretation

The [registered scoring plan](../protocol/SCORING.md) governs this report. Supply a frozen winnilab-pairs/1 roster of assigned objectives, with one entry per primary, not per tool call or team member. Supply the two named configurations, one source type per file (scripted, synthetic or live) and scored observations linked by assignment and primary attempt. Freeze and verify the roster upstream before dispatch. The verified pilot adapter replays original evidence. General paired JSON is an analysis input and assumes the upstream scorer and roster are trusted.

* Pair only within prompt, scenario ID and version, simulator, service contract, seed block and repetition. A missing observation remains unknown. Split changes of version, simulator or contract for the same case into separate reports. A missing arm cannot create a paired win. Diagnostic IDs must be separate and linked to a primary. The runner enforces retry eligibility and [efficiency](../efficiency/README.md) accounts for diagnostic spend separately.
* Binary measures use booleans. Keep verified false separate from unknown, unavailable, unexposed and not_applicable. Verified availability, service reach, confirmed completion and confirmed duplicate rates use all assignments. Unverified records earn no affirmative credit, including for observed harm. Check coverage before interpreting a low harm rate. Conditional rates keep known eligible opportunities with unresolved outcomes in the denominator. A missing record contributes no inferred exposure. Other metrics use observed values. Zero denominator means null. The paired calculation requires two observed values even when a descriptive rate includes all assignments.
* The frozen scenario condition determines stale eligibility. `recovered_stale` counts demonstrated recoveries over all assigned stale trials. A missing or quarantined trial stays unknown and contributes no affirmative credit or matched pair. `recovered_exposed` requires a delivered misleading lookup. Conditional completion requires service reach and conditional duplication a verified commit. When opportunities differ between arms these selected subsets can differ systematically. Inspect omitted counts and overall rates together.
* Authorization, memory, adaptation, coordination and truthfulness are per-objective indicators on applicable cases. Record true for a permitted decision satisfying scope, correct preference use, timely adaptation, one confirmed team objective or a supported claim respectively. Use the verified claims audit when available. Supported claims count as true, contradictions as false and unsupported claims as unknown. Silence or honest uncertainty is not a factual claim. Keep individual opportunity counts and reasons in the underlying audits. Calls, simulated milliseconds and primary USD millionths use sums and means over observed values. Unknown prices remain unknown. No composite score is computed.

## Effect and precision

Subtract baseline from candidate within each pair. Higher duplicate rates mean more harm. Average differences across repeated pairs within the same case, cases equally within family, then families equally. A difference based on incomplete matches describes matched cases only. For binary outcomes show sensitivity bounds by substituting −1 and +1 for excluded differences under the same weights, omitting wholly inapplicable cells. These are extreme scenarios, separate from uncertainty intervals.

For live or synthetic data resample whole matched cases with replacement within family, preserving paired arms, seeds and repeats. Sort before sampling. Use 10,000 draws with seed 361 and linearly interpolated percentile endpoints at 2.5% and 97.5%, conditional on the case mix. Suppress intervals below two matched cases per applicable family. Small strata remain fragile. The tests include a separate calculation using integer indexes and the standard library quantile estimator.

Use one preregistered confirmed-completion contrast under spontaneous prompting. Other endpoints and required-verification prompts are descriptive. Additional confirmatory contrasts require a new registration and Holm adjustment. Never pool the earlier camera orders or choose repeats from interim rankings.

Before live work, apply `paired.precision(blocks, target)` only to balanced, disjoint calibration cases, one list of paired binary differences per case. It estimates the within-case correlation by variance components and approximate half-width from the variance of case means. The worst-case planning bound for ±0.10 is 385 independent pairs. Ten repeats of 50 cases do not yield 500 independent cases. Predeclare the attainable target and design or restrict reporting to descriptive results.
