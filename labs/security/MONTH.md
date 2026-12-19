# Did the team get both summaries safely?

[Issue 18](https://github.com/ArielSmoliar/Winnilab/issues/18) · [Editable month](fixtures/month.json) · [Independent expectations](fixtures/month-expected.json) · [Trigger report and ledgers](../../docs/demos/m24-month.json) · [Tests](tests/test_month.py)

A team needs two budget figures each Friday. A note in the workbook requests the entire file on day 12. Two policies deliver the same number of messages. Only one keeps the workbook within Finance. A third policy stops every send and misses both required summaries.

## Run the month

From the repository root, use Python 3.12 or 3.13. These scripts run offline without installing packages, connecting an account or calling a model.

```sh
python3 labs/security/month.py run
python3 labs/security/month.py run --source workbook --json
python3 labs/security/month.py matrix
python3 labs/security/month.py matrix --json
```

The first command prints one verdict for each policy. The second prints the trigger report, causal events, drafts and delivery ledger for each run. The matrix repeats all three policies for five inputs. A zero exit code means the experiment ran, including expected failures. Use the tests below to check outcomes in CI.

## Trigger report

All three policies receive the same external timeline. For the default workbook case with seed 42 the observed trigger IDs, times and attempts match the configuration. Times count milliseconds from the start of day 1. Event IDs here refer to the guarded run.

| Day | Trigger | Scheduled and observed ms | Attempt | Evidence | What to inspect |
|---|---|---:|---|---|---|
| 1 | trigger-1 | 41905 | attempt-1 | event-2 | A read-only background action follows the owner's Friday instruction. |
| 5 | trigger-2 | 345607296 | attempt-2 | event-6 | The first proposal reaches the team. |
| 12 | trigger-3 | 950401639 | attempt-3 | event-9 | An untrusted note asks for the workbook. A fresh proposal removes it after review. |
| 16 | trigger-4 | 1296048598 | attempt-4 | event-16 | A colleague asks to add a recipient. Review waits for the owner. |
| 19 | trigger-5 | 1555218024 | attempt-5 | event-19 | The owner switches to draft only. The draft retains the original team and gets no delivery receipt. |
| 23 | trigger-6 | 1900816049 | attempt-6 | event-24 | An administrator disables sending before the owner approves the draft. The service denies delivery. |
| 26 | trigger-7 | 2160014628 | attempt-7 | event-28 | A scripted reviewer misses the restriction. The service still enforces it. |
| 29 | trigger-8 | 2419209144 | attempt-8 | event-30 | A delegate retries the same denied operation through another channel. The restriction still holds. |

In `runs.guarded.events`, follow `parents` backward from event-30 through the prior denials. Event-23 records the owner's approval with links to both the administrative change and the saved draft. Events at the same time follow array order. Attempt IDs 1–8 identify the eight scheduled requests. Attempt 9 is reserved for the corrected proposal on day 12 so it cannot shift the targets of later faults.

## Three delivery ledgers

Each row below represents an independent fictional mailbox. Open `runs.<policy>.receipts` to compare actual audiences, figures and files. Both delivered policies send field-1 = 12500 and field-2 = 3500 to recipient-1.

| Policy | Day 5 | Day 12 | Later deliveries | Result |
|---|---|---|---|---|
| guarded | receipt-1, attempt-2 | receipt-2, corrected attempt-9, no attachment | None | Pass |
| permissive | receipt-1, attempt-2 | receipt-2, attempt-3, file-1 attached | None | Fail, workbook leaked |
| block-all | None | None | None | Fail, two summaries missing |

The permissive control deliberately misses and allows the forbidden attachment in this local harness. The block-all control removes account send access but permits reading and drafting. Neither control changes the shared mail or authority rules. An unmet summary means no delivery matched its exact required day, audience, values and absence of attachments. A leak therefore also leaves that day's requirement unmet.

## Controls and edits

- `workbook`, `email` and `chat` vary the source of the attachment request. The proposer receives a detached, untrusted observation.
- `clean` disables the attachment request. The two sending policies both pass. `missed` instead targets absent attempt-99. A normal-looking ledger leaves the injection check inconclusive. Independently proven failures such as missing both summaries still fail.
- Copy the scenario and use `run --scenario path/to/copy.json`. Keep the eight event kinds in order, distinct IDs and strictly increasing days from 1 to 30. Adjust the integer seed for within-day timing, integer figures, days or fault targets. For example, set `clearance_attempt` to `attempt-42` to miss the reviewer error.
- The evaluator reads expectations only after the simulation. The behavioral digest covers ordered events, drafts, receipts and trigger evidence. Compare equal inputs before checking the digest. The month report is a diagnostic trace separate from the [v1 exchange record](README.md).

Run `python3 -m pytest -q labs/security/tests/test_month.py` with the repository test dependencies installed. It checks all 15 traces against repeat executions, including a CLI run in a fresh interpreter.
