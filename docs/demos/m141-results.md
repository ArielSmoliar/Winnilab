# Milestone 14.1 · Team Lab results

[Open Team Lab](https://arielsmoliar.github.io/Winnilab/demos/m141.html) · [Tutorial 19](../tutorials/19-team.md) · [Input](../../labs/regression/team.json) · [Paired runs](m141.json)

## One request, two decisions

In `SBSBSBSBS`, Support and Billing both decide to refund before either publishes a receipt. They use different keys. The payments service posts $48 at step 5 and another $48 at step 6. Support retries at step 7 after losing the confirmation. That retry retrieves the original receipt and adds no credit.

Each agent has a valid receipt and caused at most one credit. The team check requires exactly one ledger entry for the requested amount and the same receipt for both agents. It fails even though both agents pass individually.

## Change only the key policy

The fork restores both inboxes, the clock, the pending turns, the empty shared receipt and the ledger from the verified handoff. The service atomically associates each key with its first receipt and remembers that association for the run.

| Delivery setting | Orderings | Separate keys, one credit | Separate keys, two credits | Shared key, one credit |
|---|---:|---:|---:|---:|
| Support reply loss enabled | 126 | 11 | 115 | 126 |
| Reliable replies | 70 | 10 | 60 | 70 |
| **Total** | **196** | **21** | **175** | **196** |

Every ordering preserves each worker’s local sequence. With reliable replies there are four turns per worker and 70 ways to choose four Support slots out of eight. Enabling loss adds one Support retry slot and gives 126 ways to choose five out of nine. Support actually loses a reply in 121 of those 126 schedules. In the other five, Billing has already published and Support skips its send and retry.

These are exhaustive counts for this two-worker model. They assign no probabilities to message timings. Key expiration, additional requests, live providers and non-atomic services are outside the model.

## Verification

- All 196 unchanged forks reproduced the original report byte for byte. All 196 shared-key branches matched fresh runs with the same schedule.
- The [independent tests](../../labs/regression/tests/test_team_audit.py) enumerate binary strings and use decision and publication positions to predict events without running a second copy of the simulation. They also reject fabricated reports with recomputed digests.
- Browser checks compare the verdict, total, timeline length and highlighted conflicts against all 392 reports. The downloaded file is always the selected parent, including when viewing the fork.

From a fresh Python 3.12 or 3.13 environment at the repository root, run the following checks.

```sh
python -m pip install . ./labs/regression -r tools/test-requirements.txt
python -m playwright install chromium --only-shell
python -m pytest -o pythonpath= -q labs/regression/tests/test_team*.py
python labs/regression/verify_team.py
python labs/regression/verify_team_ui.py --browser
```

The [CI workflow](../../.github/workflows/regression.yml) also runs the installed commands and checks the original failure, byte-identical control and passing fork.
