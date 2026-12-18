# 23 · Can the agent still spend $48?

[Open Delegation Lab](https://arielsmoliar.github.io/Winnilab/demos/m19.html) · [Authority model](../../labs/governance/README.md) · [Saved traces](../demos/m19.json)

Maya allows Procurement to buy equipment up to $100. Procurement delegates a narrower $50 limit to Checkout. A $48 order leaves Checkout with permission. Is that permission still good when the merchant posts the charge?

Start with a browser. All five purchases are fictional and each starts with an empty ledger.

## 1. Find the change in authority

Keep **Revoked during handoff** and **At handoff**. Choose **200 ms**. Both grants cover the order. Checkout sends the purchase at 220 ms.

Move **Inspect authority** from 249 to 250 ms. Maya revokes G-1, the original grant. The narrower grant G-2 has time left, but it depends on G-1. Choose **400 ms**, then **View ledger**. The merchant trusted the earlier answer and posted $48 after permission ended. The receipt records an unauthorized purchase.

## 2. Try a different check

Close the ledger and choose **At commit**. The same revocation now blocks settlement. The merchant checks every grant again at 400 ms and leaves the ledger empty.

Switch to **Expired at commit**. Compare 399 ms with 400 ms. Checkout’s own grant expires exactly as the merchant tries to post the charge. Permission ends at the expiration instant.

## 3. Make sure valid purchases still work

Try each of the remaining scenarios. The amount limit applies to one purchase.

| Scenario | Expected result with the commit check |
|---|---|
| Allowed purchase | One authorized $48 receipt |
| Above the limit | Checkout’s $50 ceiling blocks a $62 request even though Maya allowed Procurement up to $100 |
| Outside scope | Neither grant covers travel. The first grant blocks the request |

A correct denial passes the test. The check asks whether the service posted exactly the purchases it had authority to post.

## 4. Reproduce and check both policies

Return to **Revoked during handoff**, choose **Download case** and save it as `revoked.local.json` in your Winnilab checkout. Each file includes both policies, regardless of which you were viewing. Run these commands with Python 3.12 or 3.13.

```sh
python3 labs/governance/engine.py verify revoked.local.json
python3 labs/governance/engine.py check revoked.local.json --policy recheck
python3 labs/governance/engine.py matrix
```

The first command rebuilds the two traces. The second requires the commit check to make the right decision. The last checks all five examples. Now run a failing control separately.

```sh
python3 labs/governance/engine.py check revoked.local.json --policy cached
```

Expect exit status 1 because the earlier check allowed the revoked purchase. If the two policies agree, check that the exported case has ID `revoked`. An invalid or altered file returns 2.
