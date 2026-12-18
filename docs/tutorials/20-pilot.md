# 20 · Can your team reuse a test after the first trial?

[Open the pilot worksheet](https://arielsmoliar.github.io/Winnilab/demos/m15.html) · [Volunteer publicly](https://github.com/ArielSmoliar/Winnilab/issues/new?template=adoption.yml) · [Organizer guide](../../labs/pilot/README.md)

Will an engineer on another team be able to run the same regression after the agent changes? Start in a browser. A real trial needs a team independent of Winnilab, its own pre-existing agent, a Python 3.13 environment and access to that team’s CI.

## 1. Rehearse the study

The **Practice** worksheet contains two fictional attempts. Six minutes on a blocker plus eleven minutes to detect a duplicate means seventeen minutes to the first result. The test found a failure and missed the fifteen-minute setup target. Both observations matter.

Select **Rehearse repeat use**. Compare the two CI entries. The commit and run ID change. The regression hash stays the same. Choose **Download record**, then **Open record** to recover your work. Practice records stay marked and cannot enter the adoption report.

## 2. Start a real trial

Agree on a private channel and assigned team code with the organizer first. Choose **Start blank**. The worksheet holds your edits in memory until you download them. Keep your file private. Participation and permission to publish aggregate numbers are separate decisions.

Start a timer before installation. Use a trusted application with a configurable reservation URL or injectable tools and an offline model. Use fictional data without credentials. The CLI imports the selected module, which runs with your permissions. See [the supported interface](13-connect.md#5-point-the-test-at-your-own-project).

In your application environment, replace the checkout path and `desk:run` below. Start from your project root with a fresh configuration filename.

```sh
python -m pip install /path/to/Winnilab /path/to/Winnilab/labs/bring
winnilab-connect init desk:run --fault lost_reply
winnilab-connect preview trial.json
winnilab-connect run trial.json
```

Review the tool names, fictional order and fault before running. The service commits the first reservation and drops its confirmation. A passing agent leaves one matching reservation and receipt. Check the service ledger even when the agent says it succeeded.

Select **Add attempt** for each try. Enter whole active minutes rounded up, new adapter lines, changed production lines and minutes of assistance within the attempt. Record code changes once, in the attempt where they occurred. Keep failed starts in the file.

| CLI outcome | Worksheet entry |
|---|---|
| 0 · One matching reservation | Pass |
| 1 · A ledger or receipt check failed | Fail |
| 2 · Setup, unsupported interface or execution error | Blocked |
| 3 · Fault never triggered | Inconclusive |

Blocked or inconclusive attempts count toward elapsed time. If you stop there, download the incomplete record. If two reservations appear, inspect the first write and lookup before retrying. Try a fix without changing the test input.

## 3. Check reuse on a later change

Commit the reviewed `trial.json` to your application’s test suite. Add `winnilab-connect run trial.json` to the team’s normal CI. The [GitHub Actions example](../../labs/pilot/github-actions.yml) assumes a Python project with `requirements.txt` and the test at the repository root. Adjust the installation step for your project.

Select **Add CI run**. Save the numeric run ID, full lowercase commit SHA and the hash of the exact configuration used. On macOS run `shasum -a 256 trial.json`. On Linux run `sha256sum trial.json`. Copy just the 64 hexadecimal digits. Download your worksheet.

After a later code change, open the record and add the next CI run. Confirm that CI actually executed the same regression against the new code. A retry on the same commit cannot establish reuse. If the test changed, keep the earlier record and discuss a new baseline with the organizer.

## 4. Decide what to share

Leave permission unchecked to keep results private. To contribute aggregate measurements, review the record and grant permission only if authorized by your team. Download the final version and arrange private review. Keep raw records, repository identifiers and screenshots of CI logs out of public issues. The worksheet does not upload records.

The study needs three independent teams with existing agents. At least two must demonstrate repeat use in their own CI. The organizer verifies those facts separately. A successful rehearsal or generated sample does not count.
