# Use a Studio verdict in CI

The original agent received a receipt, yet the service reserved four seats instead of two. You can reproduce that history exactly and still fail the business test. Check both fields in the [JSON result](examples/feedback/result.json) or [JUnit report](examples/feedback/junit.xml). The [local evidence](examples/feedback/evidence.json) contains both ledgers.

## Try it locally

Install [Evidence Lab](STUDIO.md#try-both-examples) in Python 3.12 or 3.13. From the checkout root use fresh paths for every capture and export.

```sh
d=labs/evidence/examples
trace="$d/providers/langsmith.json"
ledger="$d/studio/ledger.json"
winnilab-incident fork --provider langsmith "$trace" "$ledger" -o trial.local.json
winnilab-incident feedback --provider langsmith trial.local.json "$trace" "$ledger" --branch baseline --out-dir original
# Expected exit 1
winnilab-incident feedback --provider langsmith trial.local.json "$trace" "$ledger" --branch repair --out-dir candidate
# Expected exit 0
```

The command checks the saved regression against the supplied source records and independently selected branch. Repeat any `--operation` and `--after` arguments from capture. Omit `--provider` for native Studio input, use `--m13` for the refund, or select [Langfuse](PROVIDERS.md). Treat the original records as a separate trusted input. Keep private exports outside the repository. No provider package, network or credentials are needed for CI.

| Case | Replay fidelity | Business verdict | Exit | JUnit |
|---|---|---|---|---|
| Original retry | verified | fail | 1 | failure |
| First-write-wins repair | verified | pass | 0 | passing test case |
| Edited baseline | invalid | invalid | 2 | error |
| No independent ledger at capture or check | inconclusive | inconclusive | 3 | skipped |
| No late post after timeout | verified | inconclusive | 3 | skipped |

A skipped test can leave a JUnit dashboard green. Keep the process exit code as the gate. `python labs/evidence/verify_feedback_ci.py new-test-folder` checks all five expected outcomes with fictional inputs. [Evidence Lab CI](../../.github/workflows/evidence.yml) compares the failing example to the checked-in files. That harness succeeds when all five behaviors match expectations. Use `feedback` directly for a candidate gate.

## Understand the files

Each new directory contains `evidence.json`, `junit.xml` and finally `result.json`. Treat a missing result as an interrupted or invalid export. Keep the CLI output private. A malformed argument, unusable destination or existing directory exits 2 and may leave no result. The command never overwrites a previous directory.

The `winnilab-studio-result/1` JSON fields also appear as JUnit suite properties. They identify the scenario, branch, normalized operation digest (`source_ref`), fault activation, replay fidelity, business verdict, reason, exit code, first disputed event and relative local evidence path with its digest. The source reference identifies content, so two identical normalized operations can share it. It cannot identify a remote run. Unknown values use JSON null. Invalid results use a fixed rejection record, withholding the supplied artifact. A missed required fault always leaves the business test inconclusive. Review the underlying caller and ledger evidence before acting on any result.

## Check the LangSmith integration offline

The optional [custom evaluator](https://docs.langchain.com/langsmith/code-evaluator-sdk) binds the reviewed files to an explicit run ID and returns a categorical result. It ignores the agent's claimed success. In a disposable Python 3.13 environment with the Evidence Lab installed, install the optional SDK and run the check. Package installation may need the package index.

```sh
python -m pip install langsmith==0.18.0
python labs/evidence/verify_feedback.py
```

The [check](verify_feedback.py) uses the synthetic root run. The original returns `fail` twice and the repaired run returns `pass` twice. It decodes the SDK evaluation result, validates [feedback creation](https://docs.langchain.com/langsmith/smith-api/feedback/create-feedback) and [readback](https://docs.langchain.com/langsmith/smith-api/feedback/read-feedback) through the SDK's models, and uses an in-memory transport with socket calls disabled. Each branch creates one record and the second import returns `unchanged`. [Evidence Lab CI](../../.github/workflows/evidence.yml) repeats this offline SDK round trip on Python 3.13. No hosted delivery has been validated.

To attach the evaluator to your own approved local LangSmith run, keep `run` and its reviewed root UUID outside agent-controlled input. Select the correct files and branch explicitly.

```python
from evidence_lab.langsmith_feedback import evaluator

judge = evaluator("candidate", trace, ledger, provider="langsmith",
                  branch="repair", run_id=reviewed_root_uuid)
result = judge.evaluate_run(run)
```

### Optional remote delivery

Only the Python function `evidence_lab.langsmith_feedback.deliver` can send a result. Use it only with permission for a specific LangSmith US project and root run. Supply the same directory, trace, ledger and branch options as the evaluator plus all four keyword arguments below. No environment variables or artifact fields select the destination.

| Argument | Required value |
|---|---|
| `destination` | `https://api.smith.langchain.com` exactly |
| `api_key` | Secret from your approved credential manager |
| `session_id` | Project UUID object |
| `run_id` | Root run UUID object, also the trace ID |

The caller must verify the project and run association. Delivery rechecks the local evidence and result, refuses invalid exports and sends only the explicit identifiers, a stable feedback ID, branch key, categorical verdict, fixed explanation, API source and retention flag. No file path, source digest, customer text, prompt, receipt, trace URL or raw exception is forwarded. Delivery requests no extension of trace retention.

A stable ID scopes one result to a project, run and branch. The writer reads first, creates only after a missing record, reads back and rejects contradictions. It never updates an existing result. Serialize submissions for a given target. If delivery is unconfirmed, inspect the destination and retry with the same IDs. A failed delivery cannot change the local files. [Transport tests](tests/test_feedback.py) cover lost responses, redirects, authentication failures, stale exports and contradictory results.
