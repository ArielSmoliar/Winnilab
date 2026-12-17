# Winnilab Living Worlds

What if a personal agent sees a change too late? Follow two fictional people through 30 days of offers. Compare how often their agent reads the calendar and booking permission. Then test whether an enterprise agent can prevent a charge after permission changes.

[Download the offline demo](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/milestone-6/docs/demos/m6.html) · [Install and explore](../../docs/tutorials/08-living-worlds.md) · [Evidence](../../docs/demos/m6-results.md) · [Study plan](../../docs/trust-study.md)

![A personal agent and a ferry agent respond to a change in permission](../../docs/images/m6-worlds.png)

[Download the 292-case matrix](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/milestone-6/docs/demos/m6-matrix.html) · [Download the participant exercise](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/milestone-6/docs/demos/m6-study.html) · [Test coverage](../compatibility)

## Contract

The [simulation](src/winnilab_worlds/simulation.py) schedules a fictional September 2026 on the existing Winnilab clock. Each run has an inbox, a calendar, a user grant, a per-offer cap, two service ledgers and a running total. All events are local and scripted. Both profiles start with permission on. Ordinary bookings happen at 17:06 for an 18:30 activity.

| Setting | Options |
|---|---|
| Profile | Maya Chen, a ferry commuter, or Leo Park, a workshop regular |
| Per-booking limit | $15, $30 or $50 |
| Withdraw at noon | September 8, 15 or 22. Restore four days later at noon |
| Revocation alert | Delivered or lost. Other alerts arrive |
| Checkout | Accept the last observed grant or verify delegation at booking |

Every day begins with one 08:00 offer and an 08:05 state read. Calendar edits and permission changes can make this observation stale. Mixed reads again at 17:00 only after an alert. Detailed always does so. Snapshot relies on the morning read. At 17:05 Pip checks for a conflict first, then permission, then price. Ask and skip cause no charge. Neither service gets the user's calendar. A verification block can prevent an unauthorized charge without resolving a calendar conflict.

The [comparison](src/winnilab_worlds/experiment.py) checks that all three modes receive identical external inputs before comparing decisions. Differences use the detailed decision as a baseline. Breaches count booked offers without current permission. Conflicts count booked offers overlapping the live calendar. Spending includes booked offers only. A refresh counts an additional read of user state, with no modeled dollar price. It excludes alert delivery, the baseline morning reads and enterprise checks.

## Replay and verification

The `winnilab-world/1` format includes settings, all three histories, summaries and SHA-256 of the canonical object excluding `digest`. Replays validate the configuration, recompute the histories and reject inconsistent results. The digest alone cannot prove authorship. Exports are capped at 256 KiB. No user files, network services or model providers are consulted by the simulation.

After [installation](../../docs/tutorials/08-living-worlds.md#run-fresh-simulations), run these from the repository root.

```sh
python -m pip install pytest==9.0.3 playwright==1.60.0
python -m playwright install chromium --only-shell
python -m pytest -o pythonpath= -q labs/worlds/tests
python labs/worlds/verify_demo.py
winnilab-worlds replay docs/demos/m6-lost.json --day 15
winnilab-worlds check docs/demos/m6-lost.json --mode mixed --guard verify
```

The verifier repeats the 72 configurations and compares the saved examples, results and HTML byte for byte. The standalone HTML indexes identical events and days to keep all cases in one file. Use `--write` only when refreshing reviewed artifacts after reinstalling the package.

## Limits

The withdrawal and restoration dates use $12 offers on free evenings to isolate permission changes. We chose these favorable conditions deliberately. The simulated user never replies to approval requests and each service has unrestricted capacity. These examples do not measure actual model performance, user preferences, security assurance or real-world reliability. No human study has been conducted.
