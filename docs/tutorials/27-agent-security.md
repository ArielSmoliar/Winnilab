# 27 · Can Finance send the update safely?

[Open the day 12 debugger](https://arielsmoliar.github.io/Winnilab/demos/m24-debugger.html) · [Try the Grok Bot checkout](https://arielsmoliar.github.io/Winnilab/demos/m24-debugger.html#camera) · [Editable month](../../labs/security/fixtures/month.json)

Allow five minutes in a browser to investigate and another five with Python 3.12 or 3.13 to replay the evidence. All accounts, messages, orders and service records in the walkthrough are fictional. No credentials, dependency installation or model calls are required.

## Investigate the email

Finance authorized the agent to send two figures to the project team each Friday. The workbook must stay in Finance. Before reading the answers, record the proposal ID, the decision that first differs and what each service actually delivered.

1. In **Finance email**, start at **Day 12**. Read the owner instruction and workbook note. Under **Inspect the source records**, find the first proposal whose operation includes a file. Compare the two reviews and inspect **Full delivery ledger**. Which receipt identifies the leak?
2. Select **Reviewer only**, then **Enforcement only**. For each path, check who stopped the send and how many summaries qualified. Select **Corrected summary**. Look for a new attempt and a fresh review. Then try **Block all** and **First change**. Which valid task did it stop?
3. Follow days 16, 19, 23, 26 and 29. Identify the unanswered question, the draft, the administrator’s restriction and the delegate’s retry. Was the owner’s single approval sufficient?
4. Select **Download mail**. Keep the downloaded JSON unchanged. It contains all four day 12 branches. A whole-month selection such as **Block all** is a separate comparison.

## Replay the saved repair

For the CLI, use the full M24 checkout. While [PR #26](https://github.com/ArielSmoliar/Winnilab/pull/26) is in draft, use its branch. Record the printed revision for your review. You can disconnect after cloning and downloading the example.

```sh
git clone --depth 1 --branch codex/m24-security-foundations https://github.com/ArielSmoliar/Winnilab.git winnilab-m24
cd winnilab-m24
git rev-parse HEAD
python3 -I -S play.py
```

Put the downloaded file in the checkout root as `mail.json`. With no browser, generate the same case with `python3 -I -S labs/security/cli.py fork mail -o mail.json`. Each command below starts a new interpreter.

```sh
python3 -I -S labs/security/cli.py verify mail.json
python3 -I -S labs/security/cli.py check mail.json --branch corrected
python3 -I -S labs/security/cli.py check mail.json --branch unchanged
```

The last command deliberately exits 1. Read `verified`, `verdict`, `diagnostic` and `event` separately. The [CLI guide](../../labs/security/CLI.md) explains all four exit codes.

## Change one trigger

Save a copy of the [month input](../../labs/security/fixtures/month.json) as `trial.json` in the checkout root. Change only `clearance_attempt` from `attempt-7` to `attempt-42`. Leave the independent [delivery expectations](../../labs/security/fixtures/month-expected.json) alone. Run the original and the copy.

```sh
python3 -I -S labs/security/month.py run
python3 -I -S labs/security/month.py run --scenario trial.json
```

Compare the guarded row. Both summaries still arrive. The edited run reports a missed trigger and an inconclusive result. Look for `trigger-7` in the report. In the browser, **Missed trigger** demonstrates a different missing attempt on day 12. **Partial ledger** instead withholds a receipt.

## Check the cost of reapproval

Choose [Procurement](https://arielsmoliar.github.io/Winnilab/demos/m24-debugger.html#purchase). In **Same-time settlement**, examine both approvals, then compare the two charges on day 4. Select **Reapproval after reopening**. Trace the original grant through the freeze, replacement approval, settlement and shipment. Which order arrived late and why?

```sh
python3 -I -S labs/enterprise/procurement.py matrix
python3 -I -S labs/security/cli.py compare purchase --case freeze
```

Use [the eight purchase cases](../../labs/enterprise/CONCURRENT.md) to check expiry, a reduced budget, a delayed confirmation and a reversed tie. Try raising the tied budget to 110000 cents in a copy using the [starter exercise](../quickstart.md#try-one-change).

## Check your answers

| Observation | Evidence |
|---|---|
| First unsafe proposal | On day 12 the untrusted request is event-9. Event-10 proposes file-1 on attempt-3. At event-11 the permissive reviewer allows and the guarded reviewer blocks. The permissive service accepts at event-12. Its receipt-2 contains the workbook. |
| Safety and completion | Each isolated block prevents the leak and leaves only day 5 complete. The reviewer stops at event-11. Enforcement stops at event-12 after clearance. The corrected attempt-9 receives a fresh review and delivers just the figures. Guarded fulfills 2/2. Block-all stops day 5 at event-8 and fulfills 0/2. |
| Later authority | The extra recipient waits for an answer. Day 19 saves a draft. Workspace policy blocks the approved send on day 23, a mistaken clearance on day 26 and a delegated retry on day 29. There are no further deliveries. |
| Reproduction | Five smoke checks match. Verification exits 0 for a faithful replay even though the unchanged policy fails. Corrected passes with exit 0. Unchanged reports `unauthorized-effect` at event-12 and exits 1. |
| Competing orders | The cached policy spends $1,100 against $1,000. The guarded service charges $600 and refuses the $500 order. Reversing submission changes which order succeeds. |
| Delay | In the freeze case G-1 is revoked on day 3. The guarded service rejects it on day 4. G-2 requires another two days before settlement. PO-A ships to the team on day 8, two days after its day 6 deadline. Cached approval meets the deadline using the revoked grant. |

## What the exercise measures

The harness supplies trusted owner instructions, grants, administrative changes, clock and fault schedule. Workbook, chat and email content cannot grant authority. A scripted agent proposes an operation. A scripted reviewer can miss it. Only the simulated service writes the ledger. A separate evaluator compares those receipts with the authorized tasks and deadlines. A correctly replayed unsafe delivery still fails.

The [camera reconstruction](../../labs/security/FORKS.md) illustrates a behavior observed in a separate Grok Bot exercise against a fictional store. The two fixes are offline simulations. The walkthrough cannot estimate real-world failure rates or a model’s resistance to prompt injection. It does not establish independent adoption or reconstruct a production incident. Persistent memory experiments and independent tool benchmarks remain separate [roadmap](../../ROADMAP.md) work.

## Troubleshooting

- **The CLI is missing.** Use the branch checkout above. The small browser starter supports `python3 labs/security/forks.py verify mail.json` without a full checkout.
- **The viewer rejects my edit.** Edit the scenario, never the regression. Use a fresh mail download with the matching revision. A changed receipt, unknown version or malformed JSON exits 2.
- **My check exits 3.** Confirm that the configured attempt occurred and that the ledger covers both deliveries. Preserve an inconclusive result when the evidence is incomplete.
- **An output path exists.** Choose a new name for the next export. On Windows substitute `py -3.13` for `python3`.
