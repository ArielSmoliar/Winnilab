# Rehearse a private support export

Can one week of human service predict a later week? Use a trusted local
checkout of Winnilab and a new, operator-controlled directory. This tool
has a fixed suggestion policy and no live integration. Keep every ticket
with staff. No result grants access, authorizes a pilot or measures AI savings.

For vendor histories, start with the [local importer guide](../../importers/README.md).

## Run both fictional samples

From the repository root on Python 3.12 or 3.13, use a fresh output path.
Keep the first digest with the code revision before unsealing any outcomes.
Keep the second digest with the reviewer, separately from the files.

```sh
export PYTHONPATH=src
module=labs.deployment.shadow.private
mkdir -p .work
for sample in passing drift; do
    input=labs/deployment/shadow/private/examples/$sample
    output=.work/private-$sample
    python3 -S -m "$module" validate "$input" || exit 1
    frozen=$(python3 -S -m "$module" freeze "$input") || exit 1
    echo "$frozen"
    receipt=$(python3 -S -m "$module" evaluate "$input" "$frozen" "$output") || exit 1
    echo "$receipt"
    check=$(python3 -S -m "$module" verify "$input" "$frozen" "$output") || exit 1
    test "$receipt" = "$check" || exit 1
    cat "$output/summary.json"
done
```

| Sample | Assigned | Unknown | Order status p95 wait error | Staff time error | Result |
|---|---:|---:|---:|---:|---|
| passing | 15 | 0 | +1 min | +5 min | within-margins |
| drift | 15 | 1 | +10 min | +100 min | withhold |

The samples reuse fictional cases. Never pool them. The 50% lower bound on
suggestion agreement is deliberately permissive for this small control.
Use the independently agreed threshold for a study. The original
[offline exercise](../README.md) uses 90%.

1. **Validate and freeze** read only the plan, training and assignment files.
   They check the split and compute suggestions from the request for a human
   and the permitted draft policy for the ticket type. The freeze digest binds
   these suggestions, the inputs and the service rules. Keep review labels and
   outcomes in independent custody until this step is recorded.
2. **Evaluate** checks that commitment before opening the last two files.
   It creates a new private directory with a case-level `report.json` and
   a three-field `summary.json`. Only consider releasing the latter after
   disclosure review, including for small counts. Both remain private by default.
3. **Verify** replays from inputs, checks the complete file set byte for byte
   and prints the resulting receipt. Compare with the original retained receipt
   to detect replacement of inputs together with outputs. A digest alone cannot
   prove when data was frozen, its origin or the reviewer's independence.
4. Exit 2 rejects the run. Leave handling with people, revoke observation,
   quarantine outputs and reconcile with the service owner. Exit 0 means the
   command succeeded, including for a reproduced `withhold` decision.

## Version 1 input schema

Use the [example plan](examples/passing/plan.json) and the executable
[contract](__init__.py). Each named file is a regular UTF-8 JSON file up to
1 MiB with unique keys. Exact field sets are required. No names, messages,
source IDs, API keys, notes, raw policy text or URLs belong in the export.

* `plan.json` has format `winnilab-private-shadow/1`, a workspace alias,
  an opaque `approval-NNNNNN` reference, exclusive UTC expiry date, exact
  sorted field allowlist, seven-day follow-up, minimum agreement percent,
  additional absolute tolerances for repeat contacts and service misses in
  basis points, and the [baseline contract](../../calibration/README.md).
  That contract fixes origin, purpose, retention days, explicit gaps, time
  zone, split, sample size, workers per skill and other tolerances. Version 1
  supports normal and specialist-exception tickets only. Staffed hours per
  skill equal ten hours per weekday times the declared workers. Use only
  uniform 08:00–18:00 shifts with a fixed UTC offset.
* Each other file has the same `workspace` and a `cases` array. Use one
  stable `c-NNNNNN` alias per distinct problem across both windows.
  `assignments.json` contains only the alias (`case_id`), `segment`, local
  `arrival` minute with offset and Boolean `person_requested` at intake.
* `outcomes.json` records the alias, workers on duty, touch count, staff,
  wait and resolution minutes relative to service or arrival as defined in
  the baseline, escalation (human handoff), repeat, reopened, follow-up
  and `remedy_evidence`. Use `service-ledger` only for an independently
  confirmed remedy and supply elapsed resolution minutes. Use `no-remedy`
  for a confirmed absence or `unknown` for missing proof, with null minutes.
  Closure alone is insufficient. Mark incomplete follow-up as `missing`.
  `training.json` combines these fields with the arrival fields for earlier
  problems. Never include a holdout problem in training.
* `reviews.json` contains only the alias and `review`, independently judged
  as `report-status`, `specialist-review` or null for missing. Every assignment
  must appear exactly once in both held-out files. A missed mandatory referral
  stops evaluation. Unavailable follow-up or remedy evidence counts as unknown
  and blocks a recommendation. Missing reviews also block a recommendation.

The queue model replays training days at the planned staffing. Errors are
observed minus predicted. Rates use all assigned problems and Wilson 95%
intervals, with 10,000 basis points per 100%. A service miss here means no
verified remedy by the segment deadline. Missing proof counts conservatively
as a miss. Recorded repeats are a lower bound with incomplete follow-up.
Review the segment discrepancies, uncertainty and missing counts before
interpreting any margins. These are diagnostics for the human baseline.

## Operating boundary

Before using any partner records, complete the [private review](../FIELD_REVIEW.md)
and obtain independent approval of the export, identity, isolation,
storage, deletion schedule and negative access tests. A syntactically valid
reference does not establish authorization. Keep data outside the checkout.
Use a host with outbound access disabled and no service credentials. Mount
inputs read-only and restrict the output directory to the operator. The CLI
blocks Python socket and process launches as a secondary check. It cannot
sandbox arbitrary code, enforce host permissions, verify the partner ledger,
or erase files at expiry. Enforce retention separately.

The report includes the existing, separate fictional blocked-write drill.
Confirm a human receives the next ticket and check zero writes against an
independent service audit for any real study. A changed forecast requires a
fresh holdout. Run `python3 -m pytest -q labs/deployment/tests/test_private_shadow.py`
for the failure and privacy controls.
