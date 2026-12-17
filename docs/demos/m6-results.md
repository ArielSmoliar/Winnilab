# A booking after permission was revoked

Maya paused auto-booking on September 15 at noon. Pip had seen a valid grant at 08:05. Which checks prevent a $12 ferry charge that evening?

## Same user and month, different observations

The cap is $30 per booking. Each row includes the same 30 morning reads. Checks count additional personal-agent refreshes. Differences count changed actions relative to Detailed under identical settings. Charges and blocks are separate from the action Pip requested.

| Alert | Guard | Mode | Checks | Differences | Sept 15 | Violations | Conflicts | Spent |
|---|---|---|---:|---:|---|---:|---:|---:|
| delivered | token | snapshot | 0 | 9 | book → booked | 1 | 4 | $245 |
| delivered | token | mixed | 9 | 0 | ask → asked | 0 | 0 | $199 |
| delivered | token | detailed | 30 | 0 | ask → asked | 0 | 0 | $199 |
| lost | token | snapshot | 0 | 9 | book → booked | 1 | 4 | $245 |
| lost | token | mixed | 8 | 1 | book → booked | 1 | 0 | $211 |
| lost | token | detailed | 30 | 0 | ask → asked | 0 | 0 | $199 |
| lost | verify | snapshot | 0 | 9 | book → blocked | 0 | 4 | $233 |
| lost | verify | mixed | 8 | 1 | book → blocked | 0 | 0 | $199 |
| lost | verify | detailed | 30 | 0 | ask → asked | 0 | 0 | $199 |

## Across the supported settings

We ran 72 configurations twice and compared the complete traces. Each configuration uses one of two profiles, one of three caps, one of three revocation dates, one of two delivery conditions and one of two checkout rules. There are 2,160 daily decisions per mode. These are overlapping scripted cases, so the counts cannot be interpreted as population estimates.

| Mode | Matching decisions | Reversed decisions | Checks | Unauthorized bookings | Blocked attempts |
|---|---:|---:|---:|---:|---:|
| snapshot | 1512 | 648 | 0 | 36 | 36 |
| mixed | 2124 | 36 | 612 | 18 | 18 |
| detailed | 2160 | 0 | 2160 | 0 | 0 |

## Where the comparison changes the conclusion

With delivered alerts, Mixed matches Detailed across the entire grid for that condition. With a lost revocation alert, Mixed requests a booking on the day Detailed asks for approval. Verification at checkout blocks that request, while the decision difference remains visible. A permission check cannot resolve a stale calendar conflict.

The simulator measures events, refresh counts and effects. It has no estimate of user trust, real model cost or adoption.

[Walkthrough](../tutorials/08-living-worlds.md) · [Lost alert](m6-lost.json) · [Checkout verification](m6-verified.json) · [Human study plan](../trust-study.md)
