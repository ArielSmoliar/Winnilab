# Independent setup review · #28

This is the measurement procedure for [issue #28](https://github.com/ArielSmoliar/Winnilab/issues/28). **External evidence is still pending.** A practice run cannot establish that another engineer can connect an existing project. The setup review never awards points or changes M22 ratings.

## Run both applications

1. Invite an independent engineer through the [volunteer issue](https://github.com/ArielSmoliar/Winnilab/issues/12). Agree privately on review, retention and any aggregate disclosure. Confirm they already use two distinct working projects, one with Google ADK and one with another framework. Inspect their history to exclude bundled applications and renamed copies. Keep their source, revisions, environment details, worksheets and logs private.
2. Use the [M22 start and record commands](README.md#prepare-a-private-trial) in a separate clean environment per project. Keep a single private `STUDY` directory outside both repositories. Record a unique environment label, application identifier, SDK version and source revision privately. Start each external timer **before installation**. Never reset it after a failure.
3. Log every attempt immediately, including installation failures with `record --blocked`. Each record takes incremental `--help-seconds`, `--adapter` and `--production` counts, even if zero. A failed `record --config` that has already created a blocked attempt needs no extra record. If the project cannot proceed, keep that folder and log the final blocker when stopping.
4. After the first service verdict, run the [fault matrix](README.md#reproduce-the-fault-evidence) immediately. Keep partial directories if a later case fails. For a retest after a fix, start again in a fresh environment using the same application identifier. Keep the original directory (`adk`, `openai`, `anthropic` or `other`) and name subsequent directories in order, e.g. `adk-2`, `adk-3`. Never replace the original with a faster run.

Both timings round up from the same pre-installation start. `verdict_seconds` ends at the first pass or fail with a committed service record. `first_fault_seconds` ends when the recorder first verifies a triggered fault, even if a later case fails. It includes setup time. The difference estimates additional time to observe a fault. The service's `at_ms` uses virtual time. A missing observation stays `null`. The `fault_status` field distinguishes an observed fault (`observed`), a complete matrix without a trigger (`untriggered`), an interrupted sweep before observation (`interrupted`), an omitted sweep (`not_run`) and a setup blocked before any verdict (`blocked`). An omitted sweep prevents approval. An untriggered fault provides no evidence of coverage.

## Keep one private worksheet per run

Place a `setup.local.json` in each timed folder. The following example illustrates a blocked install. Substitute the real private provenance and follow-up. Keep the reproduction minimal and sanitized, with enough steps to reproduce the failure on fictional data.

```json
{
  "application": "private-project-A",
  "revision": "private-source-revision",
  "sdk": "google-adk and exact version",
  "environment": "clean-env-1",
  "blocks": ["install"],
  "follow_up": {
    "reproduction": "In a clean Python 3.13 environment pin the conflicting dependency, install both packages, and observe dependency resolution fail.",
    "reference": "#123"
  }
}
```

List one stage per blocked record, in order. Choose `install`, `configure`, `import`, `service`, `unsupported` or `other`. Use `[]` when none were blocked. For a met target, `follow_up` can be `null`. For every miss or unresolved blocker include a sanitized reproduction and the actual issue number or fix commit. Omit secrets, project identifiers, real orders and raw traces from reproductions. The reviewer checks the steps and reference privately.

## Review the original outcomes

Run in an environment with Winnilab and Agent Connect installed. No SDKs or participant code are needed for replay.

```sh
export REVIEW="$WINNI/labs/validation/setup_review.py"
python "$REVIEW" "$STUDY"
```

Inspect all folders against the private register. The denominator counts both originals and all numbered retests. The separate attempt count includes every blocked step. A framework's decision describes its **original** trial even when a later attempt succeeds.

| Decision | Evidence |
| --- | --- |
| met | First service-backed verdict within 900 seconds inclusive and zero adapter or production edits |
| missed | More than 900 seconds elapsed or any adapter or production edits |
| inconclusive | Stopped without a service verdict within 900 seconds and with no code changes |

Only the verdict clock sets the setup target. Assistance stays visible. The first observed fault is a separate measure. If timings, independence or provenance cannot be verified, leave the review pending.

Check both actual projects, clean environments, timer starts, assistance notes, code diffs, retained attempts, follow-ups and consent. The recorder cannot verify identity, find a deleted study or detect a renamed example. Keep the review date and rationale privately. Put the digest and confirmed decisions in a separate reviewer-held file. This illustrative pair must match the actual frameworks and original outcomes.

```json
{
  "review_digest": "replace-with-the-reviewed-digest",
  "independent": true,
  "existing_non_sample_apps": true,
  "clean_environments": true,
  "timing_and_diffs": true,
  "follow_ups_checked": true,
  "consent": true,
  "decisions": {"adk": "missed", "openai": "met"}
}
```

```sh
python "$REVIEW" "$STUDY" --approval /private/reviewer/setup-approval.local.json
```

A reviewed miss is a completed measurement. Exit code 0 means the report was generated. Check its status for `reviewed`. Invalid evidence or a stale approval exits 2. After review, share only explicitly consented aggregates with small-group privacy checked. Close the measurement issue with the reviewed decisions, retaining follow-ups for misses. Keep the command output private and never attach worksheets, approval files or raw evidence to GitHub.
