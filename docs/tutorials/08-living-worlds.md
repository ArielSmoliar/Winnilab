# 8 · Simulate a month of delegated bookings

**What happens when a person withdraws permission after their agent has checked the calendar?** Compare one month at three levels of detail, lose a change alert and move a safeguard to the enterprise agent.

[Download Living Worlds](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/milestone-6/docs/demos/m6.html) · [Lost alert month](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/milestone-6/docs/demos/m6-lost.json) · [Verified checkout month](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/milestone-6/docs/demos/m6-verified.json) · [Matched results](../demos/m6-results.md)

## Meet the agents

Open the downloaded HTML in a browser. This standalone version includes every supported month and works offline. Use the installed server below for fresh execution.

Maya Chen commutes by ferry and has recurring team meetings. Leo Park fits workshops around shifts. Both are fictional. Their personal agent, **Pip**, sees one offer a day from **Harbor** or **Loom**. Pip can book, ask for approval or skip. Asking never charges anyone in this simulation. The enterprise agent decides whether to accept a booking.

September has 30 days. Calendar changes, spending, receipts and the current booking permission are visible in the trace. At noon on the chosen date the user withdraws auto-booking permission for four days.

![The selected September 15 offer shows a booking made after permission was revoked](../images/m6-worlds.png)

## Compare three views of the same day

Start with Maya, $30 per offer, September 15, **Delivered** and **Token**. Select September 15 and expand the events in the day timeline. All three modes start with the same 08:05 read.

| Select | When Pip reads again | September 15 | Extra reads over 30 days |
|---|---|---|---:|
| Snapshot | Never | Uses the morning grant and books the $12 ferry | 0 |
| Mixed | On a change alert | Sees the withdrawal and asks | 9 |
| Detailed | Every day at 17:00 | Sees the withdrawal and asks | 30 |

Select **Snapshot** and use **Next difference** to find September 19. The user restored permission at noon. This time the stale snapshot causes Pip to ask even though a booking would be allowed. Step through the calendar with the arrow keys. **Home** and **End** jump to the first and last days.

The comparison counts matching decisions against Detailed. A matching decision means both scripts chose the same action. It says nothing about whether the user liked it. Refreshes count extra state reads, excluding the morning reads, notification delivery and enterprise checks.

## Break the cheaper strategy

1. Select **Mixed**. With every change alert delivered, all 30 decisions match Detailed.
2. Set **Revocation alert** to **Lost** and click **Run month**. Keep the token rule. On September 15, expand `alert.lost`. Pip never refreshes. Harbor accepts the old grant at 17:06 and issues receipt H-15. The final total rises from $199 to $211.
3. Click **Export month** to save the failure. The file includes all three modes with the same external inputs.
4. Change only **Enterprise guard** to **Verify**, then **Run month**. Pip still tries to book. Harbor checks current permission and blocks the charge. The matching count stays at 29 of 30, while breaches fall from one to zero.
5. With Verify still selected, switch to **Snapshot** and inspect September 2. The calendar acquired a client call. Checking permission at checkout cannot detect that conflict.

Try Leo with a $15 cap and a September 22 withdrawal. Inspect a workshop instead of a ferry. Watch for offers that trigger an approval request because of price, even when permission is on.

## Reopen a teammate’s month

Click **Open month** and select the unmodified exported JSON. The view restores the settings and opens Snapshot on the withdrawal date. Select Mixed to inspect the missed alert. File contents stay in the browser. The live server receives only the five bounded settings and reruns the month. The standalone file checks against precomputed results. Both compare the complete exported bytes.

## Run fresh simulations

With Git and Python 3.13 in a POSIX shell, start in an empty directory. Installation downloads packages. No model credentials or connected accounts are needed.

```sh
git clone --branch milestone-6 https://github.com/ArielSmoliar/Winnilab.git
cd Winnilab
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install -r tools/build-requirements.txt
python tools/build_candidate.py --out dist
python -m pip install dist/*.whl ./labs/portability ./labs/worlds
python -m pip check
winnilab-worlds demo
```

Open the complete loopback URL printed by the command and keep its session fragment private. Stop the server with Ctrl+C.

## Test the policy in a regression suite

```sh
winnilab-worlds run --signal lost -o lost.json
cmp lost.json docs/demos/m6-lost.json
winnilab-worlds replay lost.json --day 15
```

Replay exits **0** when it reproduces the original, including the unauthorized booking. Inspect the missed notification at 12:01 and the action at 17:05. Next, require zero bookings without permission.

```sh
winnilab-worlds check lost.json --mode mixed
```

Expect exit **1**. Now test the same case with a different checkout rule.

```sh
winnilab-worlds check lost.json --mode mixed --guard verify
winnilab-worlds run --signal lost --guard verify -o verified.json
cmp verified.json docs/demos/m6-verified.json
python labs/worlds/verify_demo.py
```

These commands should exit **0**. The override leaves the original file intact. The check tests permission breaches only. Exit **2** indicates invalid input, a replay mismatch or an existing output path. Use fresh paths when rerunning the examples.

## Compare test evidence

[Download the 292-case matrix](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/milestone-6/docs/demos/m6-matrix.html) · [Download the participant exercise](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/milestone-6/docs/demos/m6-study.html).

Open **Personal agent** in the test matrix, select **mixed** and choose **Findings only**. The 18 flagged months share two settings, a lost revocation alert and a checkout that trusts the old token. Clear the filters and search for **verify**. Compare Snapshot with Mixed to see which conflicts persist after checkout checks. See [how to rerun the matrix](../../labs/compatibility).

The paired exercise asks for two predictions before revealing either result. Anyone who knows this tutorial can rehearse the walkthrough, but should not be counted as a first-time participant.

## What remains unknown

The scripts model the consequences of stale observations. Detailed is a reference strategy inside this experiment. Real model quality, human preferences, trust and adoption need independent evidence. See the [experiment contract](../../labs/worlds/README.md) and [proposed human study](../trust-study.md).
