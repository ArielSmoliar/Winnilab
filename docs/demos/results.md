# Milestone 1 replay evidence

[Run file](booking.json) · [Input](../../examples/booking/scenario.json) · [Verification source](../../tools/verify_m1.py)

100 separate processes generated 32 events each. All 100 reported the failed check.
One behavioral digest appeared across the 100 runs. A separate process reproduced it.

`eb37fb95395a81a29ce08030ef8178143480a7a61afa510346bf2497c9c728ee`

Changing event 5's output key and recalculating both digests produced a replay mismatch at `output.key`.
Every injected crash triggered one recovery exactly 2,000 virtual milliseconds later.

| Key policy | Crash | Hotel calls | Rooms at $198 | Saved receipt | Check |
| --- | --- | ---: | ---: | --- | --- |
| local | none | 1 | 1 | HH-831 | pass |
| local | before | 1 | 1 | HH-831 | pass |
| local | after | 2 | 2 | HH-832 | fail |
| shared | none | 1 | 1 | HH-831 | pass |
| shared | before | 1 | 1 | HH-831 | pass |
| shared | after | 2 | 1 | HH-831 | pass |

Reproduce from the repository root with `PYTHONPATH=src python3 tools/verify_m1.py`.
Use `--write` to refresh the synthetic run and this report after reviewing an intentional change.
