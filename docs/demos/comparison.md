# Milestone 2 · Fork verification

[Parent](parent.json) · [Unchanged child](local.json) · [Corrected child](shared.json) · [Tutorial](../tutorials/04-compare.md)

Both children restore the checkpoint before event 6. The first five events are inherited,
including the synthetic planner response at event 2. The first corrected field is
`watch.create` → `output.key`, from `null` to `trip-482`. No operations are unmatched.
Every child matched a fresh run using the same policy. Parent bytes were unchanged.

| Crash | Key policy | Hotel calls | Rooms | Saved receipt | Check |
| --- | --- | ---: | ---: | --- | --- |
| none | local | 1 | 1 | HH-831 | pass |
| none | shared | 1 | 1 | HH-831 | pass |
| before | local | 1 | 1 | HH-831 | pass |
| before | shared | 1 | 1 | HH-831 | pass |
| after | local | 2 | 2 | HH-832 | fail |
| after | shared | 2 | 1 | HH-831 | pass |

## Behavioral SHA-256 for the post-commit crash

* Parent · `bdf194a6c80a4bd9fdf30c51ea6c69cd8bb24dc3ec5326bcb34ac9e85330012a`
* Unchanged · `bdf194a6c80a4bd9fdf30c51ea6c69cd8bb24dc3ec5326bcb34ac9e85330012a`
* Corrected · `723bf02522d2dac210ac6597071fcfaceb482bd2e6ab3a2a907a9e11c0e4fab5`

Each child carries its own integrity digest and references the parent digest in lineage.
The control has identical behavior and distinct integrity. Compare with
`PYTHONPATH=src python3 tools/verify_m2.py`. Use `--write` only to refresh reviewed fixtures.
