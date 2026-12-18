# 22 · Did the hotel charge the approved price?

[Open Poppy Lab](https://arielsmoliar.github.io/Winnilab/demos/m18.html) · [Coverage and adapter guide](../../labs/interop/README.md)

A traveler approves a $48 room. The hotel charges $62. Both prices are plausible. Which one did the traveler authorize?

The browser contains eight saved exchanges between two local scripts. No payment account or credentials are needed.

## 1. Find the missing decision

Select **Stale approval**. In the exchange timeline, select **Approve $48**, then **Send approval**. Open **View JSON**. The approval names revision r1. Open **View ledger** and find the receipt for r2. The $14 difference came from terms the traveler never approved.

Choose **Require reapproval**. Inspect the response to the first approval. The company returns a new revision for the same operation. The traveler approves $62 before the agent sends the replacement approval. Both scenarios end at $62, but only the second has a matching decision.

## 2. Separate access from consent

Select **Missing scope** and inspect the request. The service asks for booking access and writes nothing. Select **User withdraws**. This time the agent has access and a local decision, but the traveler changes their mind before the agent sends the approval. No booking reaches the ledger.

Try **Version mismatch**. The peer advertises a different Operations version. The lab marks this case inconclusive because it never exercised the approval flow.

## 3. Lose a reply

Select **Duplicate charge** and compare the first send with the retry. Both carry the same approval. The ledger shows two $48 charges. Choose **Reuse the receipt**. The retry now returns R-1, keeping the total at $48.

Select **Download case**. Save it as `case.local.json` at the root of a Winnilab checkout. With Python 3.12 or 3.13, run the following commands.

```sh
python3 labs/interop/check.py verify case.local.json
python3 labs/interop/check.py check case.local.json
python3 labs/interop/check.py run stale -o stale.local.json
python3 labs/interop/check.py verify stale.local.json
```

The stale case faithfully reproduces a failure. Run `python3 labs/interop/check.py check stale.local.json` and expect exit code 1. To recreate all eight cases, use `python3 labs/interop/check.py matrix`.

The simulation covers selected Poppy 1.0 API behavior with Operations v3. Sign-in and session authentication are outside this test. A [separate implementation can supply projected responses and ledger snapshots](../../labs/interop/README.md#connect-a-separately-authored-implementation). Independent interoperability is still unverified.
