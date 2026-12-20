# Review repeat use after the pilot

[Volunteer privately after signup](https://github.com/ArielSmoliar/Winnilab/issues/12) · [Worksheet and consent](README.md) · [Study requirements](https://github.com/ArielSmoliar/Winnilab/issues/30)

The worksheet records the first result and two CI references. Use this second review to check what happened between them and whether a later application or policy change actually ran the saved regression. A setup score, a worksheet and a CI rerun alone cannot establish adoption.

## Organizer

Agree on a private channel, consent for these aggregates, a retention date and how to withdraw. Keep all files outside the repository. Assign one code per independent team. Verify the agent predates enrollment. Use the original attempt history, including help, blocked attempts and abandoned trials. Never change practice records into real records.

Wrap each exported worksheet in one private JSON object. Replace the empty `worksheet` object below with the complete worksheet. This example shows the shape for a team with two reviewed jobs. Elapsed minutes run continuously from the first pre-install start and include waiting. Round up to whole minutes. Record each active setup attempt separately, rounded up. A first failure cannot predate the earliest possible ledger result. For jobs in the same minute, confirm order from the original timestamps and commit ancestry before recording a return.

```json
{
  "version": "winnilab-adoption/1",
  "worksheet": {},
  "minutes": {"failure": 8, "export": 10, "first_ci": 14, "later_ci": 2880},
  "status": "returned",
  "reason": null,
  "change": "policy"
}
```

- Record the first ledger-confirmed reproduced failure, export of its regression, first completed CI check of that test and later reuse. Confirm the exported digest, first job, project and service result with the team. A normal pass can precede the failure. An inconclusive fault does not establish reproduction. Use `null` for every unreached stage, including all stages for a team stuck at installation.
- Choose `pending` while following up. For `blocked` or `abandoned` record one primary reason from `install`, `adapter`, `reproduce`, `export`, `ci`, `reuse`, `time` or `other`. Keep details private. Otherwise set the reason to `null`.
- Use `returned` only for two completed jobs on distinct commits running the same saved regression. Record `application` or `policy` as the change. Otherwise use `null` for change. Record retries, unrelated commits and skipped tests separately in private notes. Keep only qualifying jobs in the worksheet. Preserve the original evidence.
- A blank worksheet can count toward eligibility. Three distinct teams must start setup. A blocked first attempt counts as a start.

## Independent CI reviewer

Ask a person independent of the implementation and participating team to check both jobs privately. Compare commit ancestry, the relevant diff, separate job IDs and timestamps, the regression bytes and digest, and actual execution against the same existing agent. Check the later job was triggered by that change. Decline review if evidence is missing. Keep disputes and limitations in private notes. Do not replace original failures with later successes.

The organizer runs this command on each exact entry they inspected.

```sh
python3 labs/pilot/adoption.py --fingerprint /private/path/entries/team.json
```

Only after inspecting both executions, the independent reviewer records a separate decision on each confirmed return.

```sh
python3 labs/pilot/adoption.py --confirm-return /private/path/entries/team.json
```

Maintain separate private JSON objects mapping team codes to the printed hashes, following the [worksheet register format](README.md). The organizer covers every eligible, consenting entry. The second reviewer covers only confirmed returns. Keep the records of who reviewed what and when separately. The two commands produce different digests. A copied organizer register cannot confirm a return. If you used the earlier preview, recheck each return before creating the independent register. Digests detect edited entries. They cannot authenticate the reviewer, prove consent or verify a real deployment.

```sh
python3 labs/pilot/adoption.py --reviewed /private/path/organizer.json \
  --independent /private/path/independent.json /private/path/entries/*.json
```

Omit `--independent` for an interim report with zero verified returns. Missing organizer reviews, stale approvals, practice entries or repeated jobs stop the audit with exit 2. A valid aggregate exits 0 regardless of the outcome. Require three starts and two independently confirmed returning teams for `adoption_target_met`. The median and time bands cover only teams reaching first CI. Attempt outcomes include earlier blockers. Stop reasons count one per stopped team and rank fixes by affected teams, breaking ties alphabetically.

Withdrawals require removing both approvals and regenerating totals. Honor agreed deletion dates. Before publishing, obtain consent for the precise aggregate, suppress identifying small cells and combinations, and check the suggested fix list against actual blockers. Keep names, codes, links, timestamps, logs, customer data and unreviewed claims out of public reports. No participant results are included here.
