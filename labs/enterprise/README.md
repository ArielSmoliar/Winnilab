# Enterprise Lab

[Try the M24 preview](CONCURRENT.md) to compare competing orders, grant expiry and supplier delays. [Open the browser exercise](https://arielsmoliar.github.io/Winnilab/play.html#orders).

[Open the demo](https://arielsmoliar.github.io/Winnilab/demos/m20.html) · [Tutorial 24](../../docs/tutorials/24-enterprise.md) · [Editable workload](month.json) · [Paired evidence](../../docs/demos/m20.json)

This small digital twin models an organization ordering equipment over 30 virtual days. Inventory requests one lot per order and records deliveries. Finance issues scoped grants against a shared budget. Procurement sends approved orders and retries a delayed confirmation. A supplier settles purchases and ships lots. Every actor is scripted. The [scheduler](../../src/winnilab/engine.py) and [delegation rules](../governance/engine.py) run locally. No credentials, services or external data are needed.

## Reproduce a month

From a Winnilab checkout with Python 3.12 or 3.13, use a fresh filename for each output.

```sh
python labs/enterprise/engine.py run labs/enterprise/month.json -o month.local.json
python labs/enterprise/engine.py verify month.local.json
python labs/enterprise/engine.py check month.local.json --policy guarded
```

The third command intentionally returns 1 for a missed delivery. The default `check` policy is `guarded`. Use `--policy cached` to check the original. Successful commands return 0 and invalid evidence or inputs return 2. Replay compares the entire paired result, including its causal links, against a fresh run. This checks reproducibility from declared inputs. It does not establish the origin of a file.

## Configure the model

Copy [month.json](month.json) and edit the following fields. Only these fields are supported. Keep all records fictional.

| Field | Contract |
|---|---|
| `budget_cents` | Shared monthly purchasing budget, integer 1 to 1,000,000,000 |
| `limit_cents` | Maximum amount Finance may approve per order, same range |
| `freeze_day`, `resume_day` | Whole days with 1 ≤ freeze < resume ≤ 30, or both null to disable |
| `orders` | One to 50 order objects, in initial scheduling order |
| `id`, `item` | Each 1 to 40 ASCII characters. Start with a letter or digit, then letters, digits, spaces, underscores or hyphens. Trim spaces. Order IDs must be unique. |
| `day`, `due_day` | Request on days 1 to 27. Deadline from request day through day 30. |
| `amount_cents` | Integer from 1 to 1,000,000,000 |
| `reply_days` | Whole days from supplier commit until the original reply, 0 to 30 |

The clock processes freezes and reopens first on their day, then ordinary turns in queue insertion order, then deadlines. The horizon ends after day 30. Future replies and shipments stay outside the results. Finance reviews each request one day later. A pending approval does not reserve budget. Settlement follows the procurement handoff by two days. Both policies defer new approvals during a freeze. Every freeze revokes outstanding grants permanently. Reopening restores the ability to issue new grants while preserving prior charges.

- **Cached approval** trusts the original grant through settlement. A retry uses a new supplier key.
- **Recheck & wait** checks the grant and remaining budget at settlement. Revoked requests return to Finance when the freeze lifts, or immediately if it already lifted. Fresh approval starts a new two-day settlement delay. A retry reuses the order key. The supplier deduplicates keys atomically throughout the month.

An amount above the limit or remaining budget can be denied permanently. A reply delayed more than one day triggers a single retry after one day. The supplier dispatches a delivery two days after every committed charge. Late replies are independent of shipping. The guarded policy changes two mechanisms together. Edit the freeze and reply delay separately to isolate each effect.

## Read the evidence

Every event ID is local to one policy run. Each finding identifies its event and the handoff to inspect. Follow `parents` backward for earlier causes, including the grant, business request and freeze. The service ledger tracks one charge per accepted order attempt. Stock counts delivered lots. Unauthorized spend adds the value of charges made without a valid grant or sufficient remaining budget. A duplicate is an additional charge for the same request. A late order counts once at its deadline even if it later arrives. A charge can be both unauthorized and a duplicate.

`completion_days` is the longest individual turnaround from request to first delivery, measured in elapsed calendar days. It is null when any request is still unfulfilled at month end. A passing run needs zero unauthorized spend, duplicate orders and missed deadlines.

| Month | Policy | Total spent | Unauthorized | Duplicates | Missed | Longest turnaround |
|---|---|---:|---:|---:|---:|---|
| Freeze and delayed reply | Cached | $2,750 | $1,200 | 1 | 0 | 5 days |
| Freeze and delayed reply | Guarded | $2,300 | $0 | 0 | 1 | 10 days |
| Tight budget | Cached | $2,100 | $1,650 | 1 | 1 | Incomplete |
| Tight budget | Guarded | $1,650 | $0 | 0 | 2 | Incomplete |
| Reopen on day 10 | Cached | $2,750 | $1,200 | 1 | 0 | 5 days |
| Reopen on day 10 | Guarded | $2,300 | $0 | 0 | 0 | 8 days |
| Normal month | Both | $2,300 | $0 | 0 | 0 | 5 days |

Run `python labs/enterprise/engine.py matrix` to compare all four months against the saved evidence. With pytest installed, run `python -m pytest -q labs/enterprise/tests` from the checkout root.
