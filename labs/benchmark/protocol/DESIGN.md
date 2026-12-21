# Public rehearsal registration 1

Run `PYTHONPATH=src python3 -S -m labs.benchmark.protocol.registration` at the repository root. It recompiles the [case table](coverage-v1.csv), checks its exact bytes, then verifies the [registration digest](registration-v1.sha256) over the canonical JSON result. The freeze includes this design and the [v1 scoring rules](SCORING.md). See the [two worked comparisons](../README.md#read-the-sample) for inputs, denominators and limitations.

## What changes between arms

* **Agent policies.** Compare reference minus contrast on confirmed assignments across the spontaneous group. The third policy, silent, tests whether a policy with no actions can earn completion. Treat it and the entire required group as secondary. Keep the three scripted policies at revision 1. Reference checks again, serializes workers and uses updated instructions. Contrast retries after an empty lookup, races workers and uses initial instructions. These fixed policies differ from the pilot's case-specific alternates. Silent is unsupported for team handoffs, interrupted before dispatch on shopping.normal repetition 0 in each group (one diagnostic each), and otherwise takes no action. No model, SDK, external memory, hidden instruction, temperature or token charge applies. Each assignment gets a fresh service. Repeat the same public cases ten times to exercise bookkeeping. Use seed 361, repetitions 0–9 and identical prompt bytes within each case and group. Preserve the exact required suffix even outside shopping. Its order-specific wording limits interpretation there.
* **Testing tools.** The v1 example compares ledger-v1 minus receipt-v1 on detection of known failures. Fix retry-v1, store-v1, its event order and the independent ledger. Keep control alarms separate. Require an independent selection lock and versioned adapter record for external tools, including unavailable products, any schema translations and setup effort. Never use the example as evidence about those products.

The [case table](coverage-v1.csv) binds the compiled rehearsal fixtures from the pilot and both workflow catalogs. The registry revision and individual scenario versions are independent. Each row gives the simulated deadline, service guarantee and ten opportunities. `contract` means the scenario explicitly lists the measure, `report` means the registry adds a reporting opportunity, and `-` means outside that family. Timing ends at the fixture deadline, with delayed effects reconciled through the fixture's final ledger. Recovery after stale evidence needs a delivered false absence. A normal control has no such exposure. Report eligibility and missing evidence under the [measure definitions](SCORING.md#evidence-and-denominators). A flag alone never earns credit.

The last five columns bind the scenario, evaluator fixture, tool projection and two exact UTF-8 prompts. Structured values use the scenario contract's canonical JSON. Keep the table and all evaluator fields out of participant inputs. These public tasks are never a private holdout.

## Precision and funding decision

The public rehearsal is a census of these 50 fixtures, adequate to check the 3,000 assignment joins and compute exact descriptive differences for this fixed set. It estimates no provider effect. For live planning, pair within case, repetition and group, average within case, then within family and across the ten equally weighted families. The [analysis plan](../analysis/README.md) defines cluster resampling, incomplete pairs and sensitivity analysis. Even granting 50 independent case means bounded by ±1, a conservative normal approximation gives a 95% half-width of 27.72 percentage points. Ten repeated measurements do not turn 50 cases into 500 independent cases. Related variants could reduce effective sample size further.

A ±10 point target would require 385 independent pairs at maximum variance. Keep inference descriptive unless disjoint calibration supports the target under the actual clustering structure, or register a larger design before collection. Freeze all allocations before outcomes. Never add repeats after inspecting results.

| Three configurations | Assigned | Per attempt | Primary | Diagnostic reserve | Maximum |
| --- | ---: | ---: | ---: | ---: | ---: |
| Spontaneous | 1,500 | $0.05 | $75 | $75 | $150 |
| Required | 1,500 | $0.08 | $120 | $120 | $240 |

These are planning assumptions only. The offline budget is $0. The $390 illustration covers at most one eligible diagnostic attempt per primary under the [retry rule](SCORING.md#attempts-and-precision). It is separate from the seven-configuration readiness estimate.

## Revision and holdout log

Revision 1 adds the compiled freeze to protocol v1. No deviations or live approvals. Exclude public cases, tuning, stress tests, the pilot and exploratory orders. Before a live batch, pass readiness and adapter checks, record actual model revisions, runtimes, tool and policy differences, session isolation, clock and settlement settings and price revisions. Obtain explicit owner limits for each group and reserve. Enforce those limits in the runner. Only installation and authentication help is allowed.

Create fresh private identities, schedules and task details. Randomize arm order within matched blocks and publish a salted schedule commitment before dispatch. Retain the nonce and private keys separately through lock. Preserve all assignments, including untriggered, interrupted and unsupported ones. Log deviations with timestamp, owner, reason, affected IDs and impact. Changed cases, policy, price limits or scoring require a successor freeze, separate results and a fresh commitment. Preserve this directory's revision for replay.
