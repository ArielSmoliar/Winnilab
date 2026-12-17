# Your first regression

Can you find the extra booking, replace a decision and verify the fix in under an hour? The starter runs an intentionally faulty local policy beside a known failing baseline. A passing trial requires every case to pass, including normal operation.

## Run the failing test

Use Python 3.13 from the root of a fresh [Winnilab checkout](https://github.com/ArielSmoliar/Winnilab). The install downloads packages. The examples run offline with fictional records and no API credentials.

```sh
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install . ./labs/bring
winnilab-start poppy my-trial
cd my-trial
python test_policy.py --report before.json
```

If you downloaded the starter, unpack it and use its directory instead of running `winnilab-start`. The CLI and download have the same three files. The CLI refuses to replace an existing folder.

Expect exit **1**. The local hotel booked twice when the confirmation disappeared. Six of seven local cases pass. Which decision created the extra $198 charge?

## Make one edit

In `policy.py` change `return "commit"` to `return "replay"` when the ledger already holds a booking. Keep `test_policy.py` unchanged.

```sh
python test_policy.py --report after.json
```

Expect exit **0**, one $198 charge and seven passing local cases. The built-in baseline should still fail. Revert the edit and confirm the failure returns. Restore the fix and run `python test_policy.py` without a report to repeat the check in CI.

Reports record local observations, including event details. Use a fresh filename for every export. A local JSON file cannot independently prove what implementation ran. To repeat the experiment, share reviewed code, the target and the Winnilab revision with a second contributor who can run the policy themselves.

## Choose a different target

From the repository root replace `poppy` in the starter command with the target below. For SDK tests replace `./labs/bring` in the install step with the corresponding quoted package path. Try the exercise before opening the hint in the generated README.

| Target | Package | Cases | Check |
| --- | --- | ---: | --- |
| `poppy` | `./labs/bring` | 7 | Reuse the stored hotel receipt after a timeout |
| `muse` | `./labs/bring` | 4 | Recheck permissions, calendar and budget at checkout in a fictional month |
| `adk` | `'./labs/bring[adk]'` | 8 | Run two local tools with Google ADK |
| `openai` | `'./labs/bring[openai]'` | 8 | Check retry keys with the OpenAI Agents SDK |
| `anthropic` | `'./labs/bring[anthropic]'` | 8 | Exercise Anthropic Messages tool use and responses |

## Bring a real decision

Edit the `OPTIONS` dictionary in `policy.py`. Use only trusted, reviewed code. Python callbacks run with your local permissions. Keep live clients, credentials and identifying data out of the trial.

- **Poppy** — Pass `enterprise`, `personal` or both. Use the [decision contract](PERSONAL.md) to translate a snapshot into a single action. The other side uses the reference policy by default. The harness checks selected application decisions, with no wire-level certification.
- **Muse-style** — Pass `decide`. Map the fictional morning and checkout states to your booking policy. Return `"book"`, `"ask"` or `"skip"`. This exercises your policy without Meta software.
- **SDKs** — Replace the example `agent` with a compatible ADK or OpenAI agent, or [Anthropic tool definitions](ANTHROPIC.md). Set `tools` in read, write order. Bind your own `retry_key` or `factory` function. See the [adapter and service contract](README.md). Decisions are scripted and production tools are replaced with simulated services.

## Run a one-hour contributor trial

Record the start time before installation. Aim to reproduce a failure by minute 15, identify the first wrong decision by minute 30, substitute a policy of your own by minute 45 and rerun every case by minute 60. Record actual times, help needed and unsupported behavior, including any missed targets. An automated test of the sample cannot establish this timing for a person.

Ask a teammate to repeat the run without seeing your expected result. Compare the first failed check and observed effects. [Report a fictional example](https://github.com/ArielSmoliar/Winnilab/issues/new?template=field-test.yml) with the target, revision, elapsed times and first blocker. Keep private reports and participant details out of public issues.
