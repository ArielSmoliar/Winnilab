# Independent adoption pilot

[Open the worksheet](https://arielsmoliar.github.io/Winnilab/demos/m15.html) · [Participant tutorial](../../docs/tutorials/20-pilot.md) · [Volunteer](https://github.com/ArielSmoliar/Winnilab/issues/new?template=adoption.yml) · [Example CI workflow](github-actions.yml)

[Review the M22 adoption funnel and later CI evidence](ADOPTION.md)

**Study open.** No independent team outcomes are bundled here. The browser starts with fictional records. It works offline and sends no form data. The first exercise intentionally misses the 15-minute setup target.

## Recruit and follow up

Invite three independent teams with applications that already existed before the trial. Sample applications and agents written for the pilot are ineligible. Keep the private roster, invitation dates, declines and follow-ups outside the checkout. Use one stable code of the form `T-1234` per independent team, even across multiple repositories. Avoid duplicate enrollment. Confirm an approved private channel before gathering records. If the teams cannot share records, leave the gate open.

Suggested invitation for an authorized organizer to send:

> Would your team try Winnilab with an existing reservation agent and fictional inputs? We want to learn where setup stalls, including attempts that never reach a result. If you add the test to CI, we’d like to check back after the next code change. Participation is voluntary. You choose whether anonymized totals may be shared. Please keep code and sensitive details private.

Start timing before installing Winnilab. Preserve unsuccessful, assisted and unsupported attempts. Count active minutes through the first ledger-backed pass or failure. Assistance minutes are a subset of elapsed minutes. A 15-minute miss stays a miss. Ask the team to separate adapter changes from production changes and log each incremental change once. Keep a private note about setup obstacles and any troubleshooting assistance. Include participants who stop before CI and those who never achieve a ledger result.

## Review the evidence privately

1. Confirm eligibility, assigned team code and permission directly. Keep one current worksheet per team outside Git. The public issue form only records interest.
2. Inspect the actual CI job with the participant. Confirm the test was checked in, ran against the existing application and used the declared configuration. For repeat use, verify that the second job followed a real code change on a newer commit in the same project. Confirm order from the repository history and CI logs. Different identifiers alone cannot establish this.
3. Check that every attempt is included. Retain blocked, failed and incomplete trials in the consented cohort. A team with no CI use may still qualify as a participant. Track declines and withdrawn permissions privately. Respect the participant’s retention agreement.
4. After review, fingerprint each eligible, consenting private worksheet from the Winnilab root. Use Python 3.12 or 3.13. The command emits one SHA-256 digest. It also validates structure.

```sh
python labs/pilot/audit.py --fingerprint /private/path/team.local.json
```

Keep a private JSON object mapping each reviewed team code to that digest. Start with `{}` and add entries of the form `"T-1234": "<64 lowercase hexadecimal digits>"`. Separate the register from the team's files. Store the reviewer, review date and rationale in private notes. Re-review changed records before replacing any digest. For withdrawn consent, remove the register entry and exclude or delete that participant's record according to your agreement.

```sh
python labs/pilot/audit.py --reviewed /private/path/review.local.json /private/path/teams/*.local.json
```

The tool rejects practice input, duplicate team codes, copied run references and stale or missing reviews. It excludes records with no permission or no existing agent. Output includes totals, time to first result, late or incomplete setups, incremental code changes, help and repeat use. A valid report exits 0. The preliminary `worksheet_threshold_met` requires three teams with attempts and two recorded returns. The worksheet alone leaves `adoption_target_met` false. Use [the separate review](ADOPTION.md) to establish it. Invalid input exits 2. A digest binds a review to one worksheet version. It cannot prove identity, consent or CI execution. Those checks require the organizer.

Before publishing, assess whether small counts or combinations could identify participants. Release only authorized aggregate results with the cohort definition and limitations. Avoid inferring outcomes for anyone who withheld consent. The adoption target requires three reviewed independent teams and repeat CI use by at least two. A simulated exercise never fulfills it.

## Verify the tooling

From the root with test dependencies and Chromium installed:

```sh
python -m pytest -q labs/pilot/tests
python labs/pilot/verify.py --browser
```

The verifier compares the standalone HTML with its source and checks the browser download against the audit schema. Use `--write` to refresh the reviewed page after editing its source.
