# Did the agent have the tools it needed?

From the repository root, run the two synthetic examples offline.

```sh
python3 -I -S labs/benchmark/availability/availability.py
python3 -I -S labs/benchmark/availability/availability.py labs/benchmark/availability/states.json --json
python3 -m pytest -q labs/benchmark/availability
```

In [twelve.json](twelve.json) four assignments have verified availability and four reach the service. Each rate is **4/12**. The other eight agents report missing tools without independent evidence. Their availability is **unknown**, with zero accepted calls. [Sample report](sample.json) contains every joined row and zero-call explanation. These are fictional examples, unsuitable for estimating provider reliability.

## Evidence contract v1

[JSON Schema](schema.json) describes normalized inputs. Freeze the primary roster separately before running. Supply one row per assignment and at most one session per row. Retain subsequent technical attempts in a separate diagnostic batch. The evaluator checks unique assignment, attempt and session IDs, exact configuration and versioned tool contract, and a stable required set per contract. A missing session stays in the denominator. Absent roster entries cannot be inferred from an empty file. Compare the roster with the frozen manifest before publication.

Event time is milliseconds from session start. Array order breaks ties. Record at most one complete in-session catalogue. Pair each invocation with at most one later disposition by tool and call ID. An accepted call proves service reach even when its reply is lost. It says nothing about a commit. Discovery measures visibility during the session, without guaranteeing execution.

| State | Evidence |
| --- | --- |
| observed-available | Every required tool appeared in discovery or had an accepted call. |
| partial | Positive evidence for a proper nonempty subset. |
| observed-unavailable | Complete catalogue omits all required tools and no required tool reached the service. |
| unknown | No positive evidence and no complete in-session catalogue. |

A failed discovery, external probe, model claim, denied invocation or provider error alone leaves availability unknown. Keep all event codes for diagnosis. A session with no accepted calls can still have verified discovery. Both headline rates use all assignments. An empty denominator gives JSON null.

Use only synthetic identifiers and normalized event codes. Never pass raw logs, credentials, private text or access links. The scorer echoes normalized evidence. CI checks a closed fixture vocabulary and recomputes the published sample. The [pilot](https://github.com/ArielSmoliar/Winnilab/issues/65) will verify the full assignment join with the runner and workload manifests.
