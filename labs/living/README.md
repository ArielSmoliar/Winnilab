# Living Worlds 3.0 · Can an old itinerary reminder still run?

This optional extension replays the [M12.2 world](../bring/WORLD.md) for Maya and Leo with seed 42 and the verify policy. It uses the three monthly owner events to drive a weekly itinerary service. Run from the full checkout with Python 3.12 or 3.13. No model, key or network is involved.

```sh
python3 -I -S labs/living/memory.py
python3 -m pytest -q labs/living/tests
```

## Memory format `winnilab-memory/1`

| Field | Meaning |
|---|---|
| `source`, `owner`, `purpose` | The fictional calendar, the person who supplied it and the weekly itinerary use only |
| `acquired_day`, `retention_days` | The first usable day and lifetime in whole days. The upper bound is excluded. |
| `authority_version` | The owner's effective permission and preference version at acquisition |
| `evidence` | Acquisition event ID and goal event ID in the referenced M12.2 run |

Calendar disconnection immediately ends use of the retained preference. A changed purpose, owner, version or expired window also prevents use. The policy input then has only day and send permission. The event history keeps metadata for diagnosis. The underlying preference never appears in this report. A fresh owner response authorizes one dispatch only. No response overrides a revoked grant. A new acquisition and grant on day 61 have prospective effect only.

## Follow a decision

```python
from labs.living.memory import run, replay

result = run("revoke", "queued", "maya")
events = {e["id"]: e for e in result["events"]}
first = events[result["first_stale"]]
print(first, [events[i] for i in first["links"]])
assert replay(result) == result
```

On day 1 Maya supplies a preference. On day 31 she revokes the grant. On day 33 the old scheduled job fires. The reference [M24 permission check](../governance/mail.py) records rule 7, an inactive grant. The queued service deliberately ignores that check. The ledger records four unauthorized effects on days 33, 40, 47 and 54. A refresh policy holds all four. Both complete the nine still-authorized tasks.

The other matched cases disconnect the calendar, end retention after day 30 or apply the owner's changed preference on day 31. The control retains permission and preference. The task schedule and underlying world stay fixed. In these three cases sending remains possible with fresh instructions. The old job dispatches without a usable preference, while refresh requests a new one each week. These are deliberately scripted service behaviors. Replaying recomputes the full report and ledger, including the world reference and state digest. The digest alone cannot establish provenance.

[Compare two stakeholders over 90 days, reproduce the fork and inspect costs](PAIRED.md)
