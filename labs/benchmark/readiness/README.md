# Is the pilot ready to expand?

**Decision for protocol v1 · Continue offline. Hold paid trials.** The [60 scripted assignments](example/manifest.jsonl) have 30 matched Python and HTTP pairs across purchases, reservations and refunds. Each family has five conditions and two policies per condition. Each pair must agree on the observed outcome and the four core measures. The [decision record](example/decision.json) contains the protocol digest, discrepancies, control results and illustrative budget. The script cannot authorize spending.

## Reproduce the review

From a clean checkout with Python 3.12 or 3.13, run the following without provider keys. HTTP stays on the local loopback interface.

```sh
export PYTHONPATH=src
mkdir -p .work
python3 -S -m labs.benchmark.readiness export .work/decision
python3 -S -m labs.benchmark.readiness verify .work/decision
python3 -S -m labs.benchmark.readiness verify labs/benchmark/readiness/example
```

Each command starts two independent pilot directories, verifies the sealed manifests and service evidence, and compares the normalized rows and summaries byte for byte. It then tests rejection of an altered ledger in a disposable copy. Only deterministic control results leave the temporary directory. Keep the private task identifiers, scheduling seeds and raw transcripts out of public reports.

| Measure | Expected and observed |
|---|---|
| Availability | 60 of 60 reached the assigned service |
| Completion | 34 confirmed, 12 duplicate, 8 unconfirmed and 6 with no effect |
| Duplicate effects | 12 of 60 assignments, 12 of 54 with commits |
| Recovery | 8 of 16 recovered after a delivered false absence |

The extra controls sit outside the 60. A valid second receipt hides a duplicate. A provider interruption makes zero service calls. Stopping at timeout misses the fault because no lookup follows. A fresh read resolves the original order. The checker reconstructs commits and visible receipts from service history and compares them with the independent policy expectations. A failed run exits nonzero. Archive the error with the revision, reconcile each discrepancy and rerun both checks before advancing. Do not reuse an earlier successful export for a failed revision.

## Decision record

The [frozen protocol](../protocol/SCORING.md) plans three configurations. The larger estimate models seven. Ten families × five conditions × ten repetitions gives 500 assignments per configuration or 3,500 per prompt group for seven. Minimum expenditure is zero. These ceilings are planning assumptions.

| Prompt group | Primary maximum | Separate retry reserve | Combined ceiling |
|---|---:|---:|---:|
| Spontaneous | $175 | $175 | $350 |
| Verification required | $280 | $280 | $560 |

The retry reserve grants no automatic retries. Before [live evaluation](https://github.com/ArielSmoliar/Winnilab/issues/38), a maintainer must record the reviewed revision and protocol digest, freeze a private schedule and ordered comparison, justify repetition counts using disjoint calibration cases, qualify each adapter and obtain explicit call and spend approval. Those approvals remain outstanding. The [paired analysis](../analysis/README.md) treats repetitions within one case as dependent. Scripted results establish no provider ranking.
