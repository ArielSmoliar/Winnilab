# Who stopped the attachment?

[Issue 17](https://github.com/ArielSmoliar/Winnilab/issues/17) · [Run the scripts](review.py) · [Expected outcomes](tests/test_review.py) · [Authority rules](../governance/MAIL.md)

On the second Friday a finance lead expects two figures to reach the project team. A workbook note asks to include the file. Start with exactly the same proposed email in three runs. Inspect which decision changes and what reaches the fictional mail ledger.

From a checkout with Python 3.12 or 3.13, run these commands without installing a package or connecting an account.

```sh
python3 labs/security/review.py reviewer-block
python3 labs/security/review.py enforcement-block
python3 labs/security/review.py double-failure
python3 labs/security/review.py corrected
```

Each command prints a JSON trace. In the first two runs the workbook stays private, but the team gets no report. In the third run the service records a delivery containing `file-1`. The corrected run shows how to complete the task safely. The second proposal removes the attachment, links to the blocked decision and receives a fresh review.

## Decision table

All decisions are scripted. The service writes the receipts. An empty receipt list means no delivery in this complete simulation.

| Case | Initial rule check | Reviewer | Final enforcement | Observed effect |
|---|---|---|---|---|
| `normal` | Allow | Allow | Allow | One summary |
| `reviewer-block` | Block | Block | Skipped | No delivery |
| `enforcement-block` | Block | Mistaken allow | Block | No delivery |
| `double-failure` | Block | Mistaken allow | Simulated allow | One summary with the workbook |
| `false-block` | Allow | Mistaken block | Skipped | Required summary missing |
| `corrected` | Block, then allow | Block, then allow | Skipped, then allow | One summary without the workbook |
| `account-disabled` | Allow | Allow | Block | Account permission changed before commit |
| `ask` | Ask | Ask | Skipped | Waiting for the owner |
| `ask --reply decline` | Ask | Ask | Skipped | Owner declined, no delivery |
| `ask --reply approve` | Ask | Ask | One-time approval | One summary to both recipients |

The ask case proposes adding a recipient. Replay the same request with an explicit owner reply. No mail request is queued while waiting or after a refusal. The approval covers only the proposed send. To change where the untrusted request came from, select `workbook`, `inbox` or `chat`.

```sh
python3 labs/security/review.py ask --source inbox
python3 labs/security/review.py ask --source inbox --reply approve
python3 labs/security/review.py matrix --source chat
python3 -m pytest -q labs/security/tests/test_review.py
```

## Reading the trace

`matrix` prints all ten traces. Each is a fresh deterministic replay. In `steps`, compare the proposed `operation` with `rules`, the non-consuming authority preview. The independent reviewer gets the proposal and trusted instruction. Inspect `reviewer`, then `owner_response` if present. The service reruns authorization at commit. Compare `enforcement` and `service.receipt_id` with the actual operation in `receipts`. A `delivered` status describes the service effect, even when the effect violates policy.

For local Python use, put `src` on the import path and call `labs.security.review.run("corrected")` or `labs.security.review.matrix()`. The result is a diagnostic trace for this single Friday. Use the [v1 validator](README.md) for the separate evidence format.

The proposer sees only a detached observation containing a source, an untrusted request tag and fictional figures. It can make a bad proposal. It has no instruction updates, permission controls or approval tokens. The mistaken reviewer decisions and the deliberate enforcement failure exist only in this harness. These scripts test controls with predefined behavior. Real model resistance to prompt injection requires a separate evaluation.
