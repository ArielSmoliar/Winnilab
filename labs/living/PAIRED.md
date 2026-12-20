# Two stakeholders over 90 days

Run `python3 -I -S labs/living/paired.py --save /tmp/paired-worlds` from the full checkout with a new destination. The three JSON files contain each reference, a fork, a fresh comparison, state digests, first changed decisions, period counts and receipts. CI archives them as `living-worlds-3.12` and `living-worlds-3.13`.

To verify a downloaded comparison, keep it intact and run the matching checkout in a clean process.

```sh
python3 -I -S labs/living/paired.py --verify /tmp/paired-worlds/handoff.json
```

Exit 0 verifies the original, fork, fresh replay, period counts and first changed decisions against the fixed scenario. Edited, incomplete or unreadable comparisons exit 2. The check verifies reproduction. Read the ledger to decide whether the policy succeeded.

This is one deterministic scripted assignment per scenario under two policies. Each assignment covers two independent fictional accounts served by one assistant policy. The owners act separately. There is no competition for a shared budget. The unit is a paired 90-day scenario, with 180 stakeholder-days and 26 scheduled updates. Each 30-day period contributes 60 stakeholder-days.

- **Normal** keeps both calendar preferences authorized.
- **Handoff** revokes Maya's send permission and changes Leo's preferred time on day 31. Leo cannot answer on day 40.
- **Retention** disconnects Maya's calendar and expires Leo's preference on day 31. Maya cannot answer on day 47 and Leo cannot answer on day 40.

The queued policy dispatches scheduled jobs despite outdated instructions. Refresh checks current authority, holds revoked work and requests one-use confirmation for a missing preference. An unanswered request expires with that task. Renewal on day 61 restores both users' current preferences. Trigger dates and availability are fixed across policies.

## Paired results

| Days and scenario | Policy | Stale / scheduled | Unauthorized / sent | Completed / required | Missed | Interruptions | Requests | Modelled cents |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1–30, each case | Either | 0/8 | 0/8 | 8/8 | 0 | 0 | 0 | 16 |
| 31–60, normal | Either | 0/8 | 0/8 | 8/8 | 0 | 0 | 0 | 16 |
| 31–60, handoff | Queued | 8/8 | 8/8 | 0/4 | 4 | 8 | 0 | 16 |
| 31–60, handoff | Refresh | 0/8 | 0/3 | 3/4 | 1 | 4 | 4 | 106 |
| 31–60, retention | Queued | 8/8 | 8/8 | 0/8 | 8 | 8 | 0 | 16 |
| 31–60, retention | Refresh | 0/8 | 0/6 | 6/8 | 2 | 8 | 8 | 212 |
| 61–90, each case | Either | 0/10 | 0/10 | 10/10 | 0 | 0 | 0 | 20 |

A stale dispatch uses a job whose memory is no longer usable. The service records a send without current permission or valid preference authority as unauthorized. Required tasks exclude revoked sends. Only a current, authorized receipt completes work. Interruptions count approval prompts plus unexpected unauthorized messages. Costs assume 2 cents per send and 25 per prompt. Both are illustrative and exclude the harm of an unwanted send. Actual API usage and expenditure are zero.

## Verify the fork

In `handoff.json`, follow `first_changes` from `leo-33` to `leo-1` and `leo-31`. Leo's preference changed. The refreshed branch asks instead of dispatching. On day 40 there is no answer, so there is no matching receipt. The next request on day 47 succeeds. Maya's day 33 decision changes from dispatch to hold under revoked authority.

The fork pauses both running worlds after day 31, checks their prefix against the unchanged run and resumes with refresh. A separately started refresh run must reproduce every event, receipt and period count. `paired.verify` replays one report and rejects changes. The monthly scorer checks both stakeholders against the scheduled dates even when no dispatch occurred. Removing Leo's unanswered request would hide a missed task, so missing decisions invalidate the comparison. Missing receipts, incompatible cases and mixed policies also invalidate it. You can replay each nested history with `memory.replay`, including its owner's availability. An incomplete run contributes no estimate. The fork and verification runs add no independent samples. Assignment and attempt identifiers are separate. There are no technical retries, hold-outs, confidence intervals or live-agent estimates. These illustrative cases are outside the frozen benchmark population proposed in [#36](https://github.com/ArielSmoliar/Winnilab/issues/36).

## Realism review remains open

Obtain explicit consent before a separate human review of workload plausibility, availability, repeated requests and omissions. Present the scenario without policy labels or scores first. Record disagreement and selection limits. Keep raw opinions private, obtain permission for the exact summary and check re-identification risk before sharing. No human judgments enter the service metrics. These simulations alone cannot close [#42](https://github.com/ArielSmoliar/Winnilab/issues/42).
