# Independent validation · M22

[Practice in the browser](https://arielsmoliar.github.io/Winnilab/demos/m22.html) · [Tutorial 26](../../docs/tutorials/26-validation.md) · [Evidence and open gates](../../docs/demos/m22-results.md) · [Volunteer](https://github.com/ArielSmoliar/Winnilab/issues/12)

The question is whether an engineer outside the implementation team can take **two working applications they already use** through Winnilab. Start with Google ADK and choose one more framework. Both applications need a configurable HTTP reservation service and offline model turns. Other workflows and in-process tools can inform product feedback. Keep unsupported attempts in the record.

One participant can supply the engineering reproduction. The [separate adoption study](../pilot/README.md) needs three teams and a later CI rerun by two teams. The browser exercise and all project examples are practice.

For [the independent setup measurement in #28](SETUP.md), use these same timers and add one private worksheet per run. The paired setup review tracks first verdict and first observed fault separately and retains retests.

## Prepare a private trial

Agree on who can review the results, what can be published and how long to keep the files. Use fictional orders. Keep the checkout, logs, diffs, full JSON and register private. The public issue is for interest only. Participation does not give permission to publish.

Use Python 3.13. Start from the participant's project with its own working environment and no installed Winnilab. Point `WINNI` at the Winnilab checkout. Use a private directory **outside both repositories**. Keep the same directory for both trials. The timer uses the wall clock. Record pauses, clock changes and setup errors privately. Do not reset after a failed installation.

```sh
export WINNI=/absolute/path/to/Winnilab
export TRIAL="$WINNI/labs/validation/trial.py"
export STUDY="$(mktemp -d)"
python "$TRIAL" start "$STUDY/adk" --framework adk --external
python -m pip install "$WINNI" "$WINNI/labs/bring"
```

Run only code you trust in an isolated environment. Python applications run with your permissions. Check the [Agent Connect interface](../../docs/tutorials/13-connect.md) before using a real project. The following example assumes the callable is `desk:run`, its URL argument is `endpoint` and its two HTTP routes are `reserve` and `lookup`. Substitute your actual callable, argument, routes and fictional order. The application must already send that order. The expected values define the check.

```sh
winnilab-connect init desk:run --url-param endpoint --key order-42 --trip harbor --seats 1 -o "$STUDY/adk.local.json"
python "$TRIAL" record "$STUDY/adk" --config "$STUDY/adk.local.json"
```

This records a normal run. Timing includes installation, configuration, import and execution through the first pass **or failure** backed by a committed service record. Elapsed time rounds up to whole seconds. Anything above 900 seconds misses the target. A failed setup recorded by this command remains in the folder. For an obstacle before the command can run, such as an unsupported service or package install error, log a blocked step immediately.

```sh
python "$TRIAL" record "$STUDY/adk" --blocked --help-seconds 30 --adapter 0 --production 0
```

Use that command **instead of** recording the same attempt twice. For every step supply the actual incremental seconds of help and lines of adapter and production code changed, including on the successful record. Omitted values mean zero. Either code change misses the configuration-only target. A blocked step keeps the clock running. Preserve the original application revision, SDK versions, test configuration diff and private assistance notes for review. A later fix is separate.

## Reproduce the fault evidence

```sh
python "$TRIAL" matrix "$STUDY/adk" "$STUDY/adk.local.json"
```

The agent runs in a fresh process for each case using the same declared order, tool mapping and entry point. Compare normal delivery with a drop before commit, a lost reply after commit, a 150 ms reply against a 100 ms timeout, and a stale lookup. Review every operation, attempt, trigger time, receipt and final ledger. Agent failures count as evidence if the fault fired. A missing trigger is inconclusive. A changed normal result invalidates the comparison. A failed matrix leaves its partial directory for review.

Switch to the second existing project and its own clean environment. Repeat the steps from **start** with a new folder and configuration path, replacing `adk` with `openai`, `anthropic` or `other`. Preserve the same `STUDY` path. Use each application's actual entry point. Do not reuse a run for both frameworks.

## Rebuild the reference controls

After the timed trials, use a separate Python 3.13 environment to avoid changing either agent. From the Winnilab checkout:

```sh
cd "$WINNI"
python3.13 -m venv "$STUDY/controls-env"
source "$STUDY/controls-env/bin/activate"
python -m pip install . './labs/bring[adk,openai,mcp]'
python "$TRIAL" controls "$STUDY/controls.local.json"
python "$TRIAL" report "$STUDY/adk" "$STUDY/openai" --controls "$STUDY/controls.local.json"
```

The controls recompute 100 months across three policies, fresh runs, day-8 forks, a 90-day replay, four dispatch paths and four regression exit codes. An additional process checks the M21 ADK regression. Retain evidence from a clean CI rerun of these checks for review. A local check alone cannot attest that an external CI job ran.

To review partial results, omit the unavailable folder or `--controls`. The report replays the raw service histories without importing the recorded applications. It checks the first verdict against the matrix. A successfully generated report exits 0 even if a target was missed. Invalid evidence or an execution error exits 2. Inspect the individual gates.

## Private reviewer procedure

1. Verify this is one independent engineer, using two pre-existing applications and distinct SDKs. Inspect revisions, test-only diffs, versions, setup clocks, assistance, interruptions and unsuccessful attempts. Include misses. Confirm that the controls and job logs were reproduced independently. Record a private review rationale and date.
2. Get explicit consent for the exact aggregate fields to be shared. Check small groups for identifying combinations. Keep the participant's raw files separate from the reviewer-held register.
3. Only after these checks, put the report's `review_digest` in a private approval file with the five confirmations below. Practice is the default when starting a trial. A practice record cannot be approved. The digest binds the summarized evidence to the review. It cannot authenticate an operator, consent, time or CI execution.

```json
{
  "review_digest": "replace-with-the-reviewed-digest",
  "independent": true,
  "consent": true,
  "existing_apps": true,
  "timing_and_diffs": true,
  "evidence_checked": true
}
```

```sh
python "$TRIAL" report "$STUDY/adk" "$STUDY/openai" --controls "$STUDY/controls.local.json" --approval /private/reviewer/approval.local.json
```

Reviewers must inspect the actual applications and evidence. The program cannot distinguish a renamed sample from an outside project. It rejects stale approvals and provides a proposed score only with accepted controls. The integration gate requires both timed trials. Fault coverage requires a passing control and all four triggered faults on the same application. Keep the breakdown for both. The worlds gate requires the reference checks. A reviewer must confirm the retained outcome, replay and CI ratings. A maintained public score changes only after aggregate review. Never upload the private report. If permission is withdrawn, remove approval, follow the retention agreement and revisit any affected publication.

## Rehearse and test

From the repository root, install the controls environment above plus `python -m pip install -r tools/test-requirements.txt` and `python -m playwright install chromium --only-shell`.

```sh
python -m pytest -q labs/validation/tests
python labs/validation/demo.py --recompute --browser
```

The rehearsal uses the bundled applications and private temporary directories, with no external participant or model calls. Regenerate the checked-in fictional artifacts with `--recompute --write` only after reviewing the changed behavior.
