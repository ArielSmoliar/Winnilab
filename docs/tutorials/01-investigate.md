# 1 · Investigate a double booking

[All tutorials](README.md) · 5 minutes · No installation

Maya asks her agent to reserve one room for $220 or less. On day 21 she gets one confirmation. The hotel holds two rooms. You need to explain why and decide which event to change.

Open the [32-event incident log](../../examples/booking/incident.txt) in a second tab. The first column identifies each event. The second gives the simulated day. A dash means no value was saved.

## 1. Count the rooms

Find the first quote that meets Maya’s limit. Then find every hotel `commit` and every local `receipt.save`. Write down the reservation IDs in each group. If you could only see the agent’s saved receipts, how many rooms would you think it booked?

<details>
<summary>Check the evidence</summary>

Event 24 quotes $198. Events 26 and 30 commit two distinct reservations, HH-831 and HH-832. Event 31 saves only HH-832. The hotel holds $396 worth of rooms. The log gives no evidence that a payment was taken.

</details>

## 2. Freeze time at recovery

Read events 25–28. Stop before the backup sends anything. Draw two columns, one for what the hotel has stored and one for what the backup can see. Does the missing receipt establish that the hotel did nothing?

<details>
<summary>Compare the two views</summary>

| At event 28 | Hotel | Backup worker |
|---|---|---|
| Stored evidence | HH-831 exists | No saved receipt |
| Consequence | One room is already reserved | The result of the first request is unknown to the backup |

The primary exited 30 milliseconds after the hotel committed the reservation. The hotel kept its record through the worker crash.

</details>

## 3. Find the earliest useful intervention

In this example the hotel returns the original reservation when it receives the same booking key again. Compare the keys sent at events 25 and 29. Now trace the key backward through events 14, 05 and 01.

Write a one-sentence diagnosis before opening the answer. Include the earliest change you would test and the reason the crash mattered.

<details>
<summary>Reveal the diagnosis</summary>

Maya’s request started with `trip-482` at event 01. The day 4 handoff at event 05 omitted it. The backup synchronized an empty key on day 12. After the day 21 crash, the backup sent `worker-B` where the primary had used `worker-A`. The hotel interpreted these as separate reservations.

Preserve the original key at the handoff and have both workers use it. The crash still happens, but the hotel can recognize the retry.

</details>

## 4. Decide what would prove the fix

Keep the same price history and crash. Predict the number of requests the hotel will receive, the number of rooms it will hold and the receipt the backup will save. If you prevented every retry, what would happen if the first worker died **before** sending its request?

[Next · Test your predictions in six cases](02-retry-policy.md)
