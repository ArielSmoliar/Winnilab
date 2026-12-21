# Testing tools · Refund replay

Counts reconstructed from archived decisions for nine synthetic service histories. No new detector executions, human timing or commercial measurements here. No provider charges. This test cannot establish ease of use.

| Approach | Detected | False alarms | Verified repairs | Identical replays |
| --- | ---: | ---: | ---: | ---: |
| agentfault | 3/3 | 0/6 | 3/3 | 9/9 |
| agentpostmortem | 3/3 | 0/6 | 3/3 | 9/9 |
| duckdb | 3/3 | 0/6 | 3/3 | 9/9 |
| firedrill | 3/3 | 0/6 | 3/3 | 9/9 |
| httpx | 3/3 | 0/6 | 3/3 | 9/9 |
| winnilab | 3/3 | 0/6 | 3/3 | 9/9 |

See [archive counts and source revisions](tools.json). The HTTPX and DuckDB rows use custom tests. Veris was documentation-only.
