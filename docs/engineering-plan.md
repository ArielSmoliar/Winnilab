# Winnilab v0.1 engineering plan

**Original design · 17 December 2026.** This plan records the assumptions before implementation. See [implemented demos](demos/README.md), [candidate release notes](release-notes.md) and [current priorities](../ROADMAP.md).

[Read the incident](../examples/booking/incident.txt) · [Acceptance tests](test-plan.md)

## Release goal

An engineer can replay a failed booking on a disconnected laptop, find the handoff that lost the booking key, restore the state before that handoff and compare a corrected run. The browser and CLI must agree on every event and outcome. A replay that quietly invents a missing response is a release blocker.

Start with a 48-hour experiment. Generate the failing run, reproduce it in a fresh process and open a read-only timeline. Measure whether another engineer can diagnose it. Keep the checkpoint, browser fork, comparisons and packaging in v0.1, as separate changes with their own tests. The 48 hours are a time box, not a delivery estimate for v0.1.

## What already exists

The [32-event log](../examples/booking/incident.txt) and [debugger concept](images/incident-replay.png) describe one fictional outcome. Use the log as an independent reference. Author request, price and fault inputs separately. Never load the expected output as the event queue. The screenshot includes explanatory hints to hide in the usability test. No runtime, test suite, package or release automation exists yet.

## Decisions from the engineering review

| Design constraint | Reviewed choice | Check |
|---|---|---|
| A fork must restore a supported checkpoint | One local Fork button and CLI command use the same allowlisted Python operation | 08–09 |
| Daily quotes can have identical stage and attempt numbers | Stable causal operation identifiers and explicit unmatched events | 10 |
| Synthetic recordings alone cannot exercise a real response format | Require one sanitized model recording on a fictional request before release | 04 |
| The entire run must fit in an offline bundle | Bound event count and serialized bytes. Page the viewer. | 03, 07 |

## Architecture

One local Python process owns all transitions. A scenario is data. Component code comes from the installed package. The browser reads results and requests narrowly defined operations. It cannot submit code, arbitrary paths, URLs or a new component.

```text
  scenario + pinned components + recording
                     |
              validate format   ---- invalid ---> stop with field + reason
                     |
             ordered event queue <------- schedule
                     |                       ^
                 dispatch ----> component transition
                     |             |         |
                     |          owned state -+
                     v
        events + checkpoint + service ledger
                     |
           checks and run bundle ------> read-only history
                     |                          |
  CLI fork ----------+---- validated request <--+ local Fork button
                              |
                    restore before handoff
                              |
                  run suffix with new policy
                              |
        immutable parent + independent child ---> compare + export
```

### Event and state ownership

- Use integer virtual milliseconds from a defined origin, monetary amounts in integer cents, and a single queue ordered by `(due_ms, insertion_seq)`. Both values must be nonnegative. Reject past scheduling. Equal times run in insertion order. Advance directly to the next event. Use Python’s [heapq tie-breaker pattern](https://docs.python.org/3/library/heapq.html#priority-queue-implementation-notes). This follows the [ordering convention used by SimPy](https://simpy.readthedocs.io/en/latest/topical_guides/time_and_scheduling.html) while keeping pending work serializable as data.
- A component receives its own state, a payload and the simulation clock. It returns updated state and a list of outgoing messages. The kernel assigns sequence, causal links and harness-only correlation. Pass only booking data to the workers. They must never see the harness ID as a fallback deduplication key.
- Separate volatile worker state, durable watch jobs, receipts and the simulated hotel ledger. A crash clears volatile state and cancels the failed worker’s outstanding local callbacks. It leaves hotel records intact. Schedule one recovery at crash time plus 2,000 ms. The hotel stores one reservation per key for this exercise.
- The input holds the full daily price series, policy, fault point, seed and fixture set. The policy lives in harness configuration and is first read at the handoff, keeping earlier behavior identical for both policies. The scenario fixes the first qualifying price at $198 on day 21. Place the recording before the day 4 handoff. Arm the crash once, either before dispatch or after the first commit and before the receipt is stored. Record both scheduled and actual fault activation. An armed fault that never fires is inconclusive.

### Identity and matching

Every event has a run-local sequence ID for navigation and a stable logical ID for comparison. A root ID comes from the scenario’s input ID. Child IDs derive from the causal operation, semantic step and a stable discriminator such as quote day or attempt. IDs do not depend on queue offsets, elapsed time, booking keys or the chosen policy. Reject duplicate logical IDs. For retries use the same logical request plus a new attempt number. Store the actual parent event IDs separately.

Index each run by logical ID. Display the first changed field of aligned events in parent timeline order, then show added and removed operations separately, including any earlier unmatched operation. Show the outcome delta even if no events align. Keep observed differences separate from causal claims. A new retry must not shift the pairing of day 20 and day 21 quotes.

### Persistence and replay

Use one data-only JSON bundle. It contains a format version, component versions, scenario, initial state, ordered events with state changes, recordings, checks, checkpoint and lineage. Emit compact sorted UTF-8 JSON with no floats, duplicate keys or non-finite values. Restrict integer fields to the browser’s safe integer range. Validate types, references, versions, sizes and depth before execution. Follow [Python’s JSON resource guidance](https://docs.python.org/3/library/json.html). Do not load pickles, import paths or embedded scripts.

| Operation | Required behavior |
|---|---|
| Inspect | Verify structure and integrity. Read supported history even when installed component versions differ. Disable execution on incompatible runs. |
| Replay | Re-execute pinned scripted transitions from initial inputs. Match each recorded call by component, operation, occurrence, normalized request bytes and model settings. On a mismatch, identify the event and changed field paths without printing sensitive values. A post-checkpoint request follows this same rule. Recompute scripted services only. Never call a live model or reuse changed requests. |
| Restore | At the boundary immediately before day 4 handoff, save clock, next sequence, pending queue, owned state, crash activation state, random generator state and recording cursors. Snapshot only between completed transitions. |
| Fork | Validate parent and checkpoint, inherit the history up to the boundary, then set the handoff policy. Use identical external inputs. Recompute hotel responses. Keep the parent immutable. Include inherited events and the changed setting so the child opens independently. |
| Export | Write to a fresh temporary file in the destination directory and publish atomically without replacing an existing run. Retain the original on failure. Show a specific retryable error. |

Hash the canonical behavioral projection of ordered events and resulting states with SHA-256. Include stable correlation and causal structure. Exclude run labels, wall time, fork metadata and provenance. Separately hash the full bundle except the integrity field. Store the parent integrity digest in a child. A checksum detects accidental changes and does not authenticate a sender. Mark event provenance as inherited, recorded or computed.

### Viewer and CLI

The planned commands are `run`, `replay`, `view`, `fork` and `compare`. Both entry points call the same validation, execution and comparison functions. Return distinct outcomes for a completed pass, a completed failed check and a blocked or incomplete run. Display event ID, reason and recovery action on errors.

Serve packaged assets only on `127.0.0.1` with an ephemeral port. Avoid filesystem directory serving, which can [follow symbolic links](https://docs.python.org/3/library/http.server.html#security-considerations). Restrict requests to the expected host and origin. Protect API reads and writes with a fresh session secret, omit secrets from logs, disable cross-origin access and render recorded text as text. No network service is required beyond loopback.

| Interface | Contract |
|---|---|
| `GET /` | Fixed viewer assets, keyboard navigation, visible outcome labels, inspector and neutral mode |
| `GET /api/runs/{id}` | Session-local run metadata, selected event and indexed pages of at most 100 rows |
| `POST /api/forks` | Parent integrity digest, supported checkpoint ID and allowed key policy only. Reject stale or tampered references. Serialize requests and reuse the result for identical requests in the session. |
| `GET /api/compare` and `GET /api/export/{id}` | Compare known run IDs or download a complete validated bundle. No server file path in the request. |

### Resource limits

Stop at 10,000 executed events or 16 MiB (16,777,216 bytes) of serialized bundle content, whichever would be exceeded first. Accept the exact boundary. Reserve space for metadata and checks. Cap pending events at 10,000 and validate incoming file size before parsing. Use incremental byte accounting and one final exact size check. Surface the limit and last valid event, never a passing partial result.

Store state changes per event and one explicit restorable checkpoint. Do not copy the whole history after every step. Queue operations are logarithmic in pending count. Two ID indexes make comparison linear in events plus the size of the compared fields. Page the UI and build an index once per run. Benchmark the example, 1,000 events and both caps. Record runtime, peak memory and first-page latency before considering streaming or a database.

## Test coverage and failure modes

The [demo evidence](demos/README.md) tracks implemented groups. Release validation is still pending. Use pytest for kernel and contract checks, and Playwright for browser flows against the real local server. Use a static sanitized response from one real model call on fictional data before release. A synthetic response can unblock development. This checks replay fidelity, with no model quality claim or live prompt evaluation.

```text
  CLI / browser                                   Test groups
  +-- parse ---- malformed / oversized -> reject    01
  |   +-- validate -- incompatible -> view only    02
  +-- run
  |   +-- next event -- tie / invalid / limit      03
  |   +-- recorded call -- hit / miss -> block     04
  |   +-- dispatch -- crash / recover / commit     05 [E2E]
  |   +-- check -- pass / fail / inconclusive      05 [E2E]
  +-- replay -- match / mismatch -> first delta    06 [E2E]
  +-- inspect -- step / empty / last page          07 [E2E]
  +-- fork -- refuse / deduplicate / restore       08 [E2E]
  |   +-- branch -- unchanged / changed             09
  +-- compare -- aligned / missing / extra         10
  +-- export -- reopen / interrupted write         11 [E2E]
  +-- install wheel -- offline smoke / fail        12 [E2E]
```

Each row is a requirement for the change that introduces the behavior. The [test plan](test-plan.md) describes observable results and the separate diagnosis and reuse pilots.

| ID | Proposed test under `tests/` | Failure to provoke and required response |
|---|---|---|
| 01 | `test_bundle.py` | Null or empty input, duplicate key, excessive nesting or oversized file. Reject before execution with a reason. |
| 02 | `test_bundle.py` | Bad digest or unknown format refuses import. Unknown component disables execution on readable history. |
| 03 | `test_engine.py` | Ties preserve insertion order. Past events, runaway loops and over-limit queues stop visibly. Exercise the exact caps and one above. |
| 04 | `test_recording.py` | Alter prompt, occurrence or settings. Stop at the mismatched call without outbound access. Assert exact replay on a hit. |
| 05 | `test_booking.py` | Six crash and policy combinations give exactly one duplicate case. A missed fault cannot pass. Check the backup’s receipt and the hotel independently. |
| 06 | `test_replay.py` | Run 100 times in fresh processes. Inject one changed transition. Expect stable hashes in controls and a named divergence on mutation. |
| 07 | `test_viewer.py` | Step rapidly, inspect the last page, render hostile text literally and recover from a closed session. Never present stale results as current. |
| 08 | `test_viewer.py` | Reject invalid origin, token, policy or stale digest. Two tabs requesting the same fork receive one child. |
| 09 | `test_checkpoint.py` | An unchanged fork matches the parent. The changed fork matches a fresh run. Corrupt a queue entry and require a validation error. |
| 10 | `test_compare.py` | Insert a retry, remove an operation and repeat a daily quote. Pair each logical ID once and surface unmatched operations. |
| 11 | `test_export.py` | Simulate interrupted writes and denied destinations. Parent bytes survive. A child reopens alone. |
| 12 | `test_install.py` | Install the wheel into a fresh environment. Missing viewer assets or fixtures block publishing. |

## Distribution

Build a pure Python wheel and source archive with `python -m build` from `pyproject.toml`. Test CPython 3.12 and 3.13 on Linux x86-64 and macOS arm64. Include the booking scenario, model fixture, local viewer assets and license in the package. Windows support awaits its own test job.

On every pull request, run unit, integration and browser checks, then smoke-test a clean wheel install outside the source tree. Pin build inputs and CI actions. On an approved version tag, run the same checks on the exact artifacts to publish. Attach the wheel, source archive, checksums, sample run and test report to a GitHub Release. Install or update from the chosen version’s wheel. Keep prior releases available to replay older bundles. Defer PyPI publication until project ownership is verified, then use [Trusted Publishing](https://packaging.python.org/en/latest/guides/publishing-package-distribution-releases-using-github-actions-ci-cd-workflows/).

## Implementation Tasks

Every task below blocks v0.1. Effort ranges are planning guesses for direct implementation and an assisted first draft. Add time for review, feedback and external testing. Numbers refer to test groups above.

- [ ] **T1 · Contracts · P1** — Define the versioned input, bundle validator and two digests. Estimated 5h manual or 1h assisted.
  - Basis — Bundle validation and comparison identity. Verify with 01–02, plus digest field exclusions.
  - Paths — `src/winnilab/bundle.py`, `tests/test_bundle.py`
- [ ] **T2 · Simulation · P1** — Build the queue, booking components and replay command. Estimated 10h manual or 3h assisted.
  - Basis — Replay and crash matrix. Verify with 03, 05–06 and the 100-run check.
  - Paths — `src/winnilab/engine.py`, `src/winnilab/booking.py`, `src/winnilab/cli.py`, `tests/test_engine.py`, `tests/test_booking.py`, `tests/test_replay.py`
- [ ] **T3 · Debugger · P1** — Ship the neutral read-only timeline and state inspector. Estimated 7h manual or 2h assisted.
  - Basis — Local debugger and bounded history. Verify with 07 and the 60-second pilot.
  - Paths — `src/winnilab/viewer/`, `tests/test_viewer.py`
- [ ] **T4 · Recordings · P1** — Match recorded calls and prepare the sanitized fixture. Estimated 4h manual or 1h assisted.
  - Basis — Offline release gate. Run 04 with outbound access disabled.
  - Paths — `src/winnilab/recording.py`, `examples/booking/`, `tests/test_recording.py`
- [ ] **T5 · Branching · P1** — Restore the pre-handoff checkpoint and align child events. Estimated 10h manual or 3h assisted.
  - Basis — Stable operation IDs and fork semantics. Verify with 09–10 including fresh-run equivalence.
  - Paths — `src/winnilab/checkpoint.py`, `src/winnilab/compare.py`, `tests/test_checkpoint.py`, `tests/test_compare.py`
- [ ] **T6 · Local controls · P1** — Connect CLI and viewer forks, comparison and portable export. Estimated 8h manual or 2h assisted.
  - Basis — Safe local actions and independent bundles. Verify with 08, 11 and complete offline journey.
  - Paths — `src/winnilab/cli.py`, `src/winnilab/viewer/`, `tests/test_viewer.py`, `tests/test_export.py`
- [ ] **T7 · Release · P1** — Package and test the wheel, publish reproducible evidence. Estimated 6h manual or 2h assisted.
  - Basis — Distribution and reusability. Verify with 12, all earlier groups and the two-hour reuse pilot.
  - Paths — `pyproject.toml`, `.github/workflows/`, `tests/test_install.py`, `docs/`

### Build order

| Task | Module | Depends on |
|---|---|---|
| T1 | Data contract | None |
| T2 | Kernel and booking | T1 |
| T3 | Browser viewer | T1 for sample data, T2 for real output |
| T4 | Recording adapter | T2 |
| T5 | Snapshot and comparison | T2 and T4 |
| T6 | CLI and viewer integration | T3 and T5 |
| T7 | Distribution and acceptance | T6 |

After T1, implement T2 and the read-only portion of T3 in parallel. Keep kernel and CLI changes in one lane and browser assets in the other. Join for the first replay demo. T4 then T5 share state and must run in order. T6 owns integration changes to both directories. Set up basic CI with T1 and reserve artifact publication for T7. Keep queue and restore diagrams next to the state transitions in `engine.py` and `checkpoint.py`.

## NOT in scope

- **Topology editor, plugin registry and hosted collaboration.** Validate an independently reusable component before maintaining an ecosystem.
- **Live agent imports, cloud tools and production traces.** Validate a closed, fictional workload first. This exercise cannot certify production durability.
- **General crash discovery and mixed-fidelity simulation.** The three crash points are prescribed. Broader search and realistic modeling need separate evidence.
- **Arbitrary forks, streaming and distributed workers.** One supported checkpoint and bounded runs keep replay semantics inspectable.
- **Trust scores or compliance certification.** This experiment measures observable effects only.

## GSTACK REVIEW REPORT

| Review | Trigger | Why | Runs | Status | Findings |
|---|---|---|---:|---|---|
| Engineering | `/plan-eng-review` | Architecture, code quality, tests, performance | 1 | Plan cleared | Staged implementation. Three design clarifications and 12 test groups to implement. |
| Independent review | Claude fallback | Challenge the fork semantics | 1 | Addressed | A changed model input can stop a fork. |
| CEO | `/plan-ceo-review` | Product scope | 0 | Optional | No review |
| Design | `/plan-design-review` | Debugger interaction | 0 | Optional | No review |
| Developer experience | `/plan-devex-review` | Installation and CLI | 0 | Optional | No review |

The booking example records its only model response before branching. Recompute the simulated hotel. If a later recorded request changes, show the affected fields and block execution until an exact match is supplied. Never synthesize a response just to finish a comparison.

**VERDICT** — Engineering plan cleared for staged implementation. All test groups have planned failure handling. See [implementation evidence](demos/README.md) for current results.

NO UNRESOLVED DECISIONS
