# Import a local incident for Studio

Which retry actually reserved the extra seats? The trace records what the caller saw. A separate service ledger identifies the attempt that made each durable change. The importer produces one verdict per requested operation.

[CI results and JUnit](FEEDBACK.md) · [LangSmith or Langfuse file](PROVIDERS.md) · [Input schema](studio-input-v1.schema.json) · [Reservation trace](examples/studio/trace.json) · [Service ledger](examples/studio/ledger.json) · [Minimized report](examples/studio/report.json)

## Try both examples

From a checkout in a Python 3.12 or 3.13 virtual environment, run the following commands.

```sh
python -m pip install . ./labs/regression ./labs/evidence
CASE=labs/evidence/examples
winnilab-incident import "$CASE/studio/trace.json" "$CASE/studio/ledger.json" -o booking.local.json
python -m json.tool booking.local.json
winnilab-incident import "$CASE/studio/trace.json"
winnilab-incident import --m13 "$CASE/incident/trace.json" "$CASE/incident/ledger.json"
```

Both reservations request two seats and receive a successful reply at 110 ms. Both use an attempt called `c`. Their operation IDs differ.

| Operation | Trace | Independent ledger | Verdict |
|---|---|---|---|
| `request-12` | Two timeouts, then success | Attempt 3 commits at 110 ms. Attempt 1 posts late at 560 ms. | `duplicate` |
| `request-13` | One success | One commit at 110 ms | `single` |

Without the ledger both claims become `inconclusive`. The final command imports the original $48 refund, including the late credit at 560 ms.

## Map an application

Use only sanitized local records you are authorized to inspect. Remove prompts, payloads, personal data, URLs, credentials, headers and unrelated context before import. Replace identifiers consistently across both sources with opaque tokens. Keep the mapping private. Use a fresh pair of files for each application. Review the minimized export before sharing it because amounts and relative timings can still identify a transaction.

Version 1 supports operations intended to produce exactly one durable write, with at most one new receipt per attempt. Choose a shared relative clock origin and an observation window long enough to include late effects. Split unrelated operations. Never reconstruct service commits from client replies.

| Record | Fields and mapping |
|---|---|
| Trace | `format` = `winnilab-studio-trace/1`, `application_id` and 1–16 `operations` |
| Requested operation | Unique `operation_id`, one requested `value` in `unit` (`cents` or `seats`), a `window` and 1–32 `attempts` |
| Attempt | Unique `attempt_id` within the operation, `start_ms` at send, `end_ms` at reply or timeout, `outcome` (`success` or `timeout`) and the observed `receipt` on success |
| Optional authority links | Attach `instruction_id`, `policy_id`, `review_id` and `approval_id` directly to the attempt, only when evidenced. Use the applicable instruction revision, policy version, review decision and approval record identifiers. |
| Ledger | `format` = `winnilab-studio-ledger/1`, the same `application_id` and 0–16 `operations` |
| Service operation | Unique `operation_id`, 0–32 `commits`, optional `coverage` and boolean `complete` (defaults to false). Set true only for independently confirmed coverage including late commits. |
| Service commit | Originating `attempt_id`, unique `receipt` within the operation, posting time `at_ms`, actual `value` and `unit`. Omit unavailable links. |
| Window and coverage | Objects with inclusive `start_ms` and `end_ms`. The requested window bounds the claim. Coverage must span the entire window. |

For M24 records, reuse the instruction's `revision_id`, the applicable versioned policy reference, the review event's ID and the service's `approval_id` when available. Retain the original `attempt_id` link from the service record to its request. Omit unavailable authority fields. These references preserve associations. They cannot establish that a policy was enforced or an approval was valid.

Required identifiers and present authority IDs are case-sensitive, printable, nonblank strings up to 256 characters. Missing, null or empty commit links and reply receipts mean unknown. Use JSON integers for all times (0–1,000,000 ms) and values (1–1,000,000). Intervals and attempts require positive duration. Each UTF-8 JSON file must fit in 1 MiB with at most 32 nesting levels, unique fields and finite numbers. Each record can contain an ignored `metadata` object. Other extra fields are rejected. The Python importer checks unique identities, timing, printable IDs and numeric representation beyond the structural JSON Schema.

## Read the export

`import` writes canonical JSON to stdout or creates a new file with `-o`. Exit 0 means the import succeeded, including inconclusive cases. Invalid arguments, unsupported versions, malformed records and write failures exit 2. To use the same importer in Python, load both files with `evidence_lab.incident.read` and pass the resulting objects to `evidence_lab.studio.import_incident(trace, ledger)`.

The `winnilab-studio-incident/1` report contains the source `profile`, an application alias and an array of operations. Each operation includes its alias, requested effect, window, coverage, completeness, attempts, commits, fixed issue descriptions and verdict. Application, operation and authority aliases are local to the report. Attempt numbers and receipt aliases are local to each operation. Aliases carry no meaning across exports.

Only identical application, operation and originating attempt IDs establish a join. The importer validates all records and considers only service operations requested by the selected application. Timestamp and amount never establish identity. Operations sort by opaque ID, attempts by start and ID, commits by posting time with deterministic tie breaks. An unlinked commit retains a null attempt.

- `single` requires one consistent commit and complete coverage.
- `duplicate` requires two or more consistent commits from distinct attempts, with distinct receipts and complete coverage.
- `inconclusive` applies to the affected operation when coverage or attribution is missing, no commits are supplied, a receipt or attempt repeats in the ledger, effects disagree, or timing contradicts a claim. A timeout may commit later. A successful write requires its own matching service receipt by reply time.

A replayed receipt from an idempotent service needs a different profile to distinguish a cached acknowledgement from a new write. This importer leaves that case inconclusive. Verdicts depend on the supplied window and coverage claim. The importer cannot authenticate those claims.

## Migrate from M13

Keep existing [refund commands and files](INCIDENT.md) unchanged. Use `import --m13` with the original OTLP trace and optional service ledger to produce the Studio report. This explicitly selects the existing refund reconstructor, including its checks, issue descriptions and receipt aliases. The report uses `profile: m13`, `unit: cents` and the observed interval from first send to last reply or commit. The legacy ledger has a completeness flag only, so coverage bounds remain null. Migrating to the native pair requires independently established bounds.

## Debug the first disputed event

After installation, run these commands from the repository root. They use the same checkpoint and fresh-run checks as [Reliability Studio](../../docs/tutorials/25-reliability.md) with a fixed schedule from imported evidence. No agent, network client or production tool runs.

```sh
CASE=labs/evidence/examples
B="$CASE/studio"
R="$CASE/incident"
winnilab-incident fork "$B/trace.json" "$B/ledger.json" --after timeout-1 -o booking-fork.local.json
winnilab-incident fork --m13 "$R/trace.json" "$R/ledger.json" --after timeout-1 -o refund-fork.local.json
```

1. Find `timeout-1` in each timeline. The caller has no confirmation. Follow the attempt number to `commit-2` at 560 ms. The service eventually posted that write. A timeout alone leaves the result unknown.
2. Compare the successful retry at 110 ms with the late write. Both booking attempts refer to `instruction-1` and `policy-1`. Only attempt 3 has review and approval links. The links establish association only.
3. Read `observed.issues` to see gaps. Try omitting the ledger. Unresolved or contradictory evidence leaves the affected operation inconclusive and the branches empty.
4. Inspect `checkpoint.queue` and `checkpoint.state`. The branch inherits the events through `timeout-1`, including any earlier posts. An unchanged restoration must match the complete original replay.
5. Inspect `repair.events`. One rule changes after the checkpoint. Each posting opportunity now consults an atomic key for this operation. Once a receipt exists, the service reuses it through the observation window. Look for `source=simulation` on the reuse and any changed reply. Try `--after commit-2` to see why enabling the rule after both writes fails.

| Fictional case | First timeout | Baseline ledger in posting order | Simulated repair ledger |
|---|---|---|---|
| [Refund](examples/incident/regression.json) | 100 ms | R-1 · attempt 2 · 4,800 cents, R-2 · attempt 1 · 4,800 cents | R-1 · attempt 2 · 4,800 cents |
| [Booking](examples/studio/regression.json) | 50 ms | R-1 · attempt 3 · 2 seats, R-2 · attempt 1 · 2 seats | R-1 · attempt 3 · 2 seats |

The trace supplies attempts and outcomes. The ledger supplies posting opportunities, receipt aliases and timing. Simulation fixes their schedule, including delivery outcomes, even if the new receipt could change a real agent's next action. Equal timestamps use timeout, send, commit, success, with ties within a kind retaining importer order. This convention can affect which receipt survives. A fresh execution starts with an empty service and the same schedule. Its checkpoint, events, replies and ledger must match the restored repair. This tests an explicit service assumption. It cannot predict production behavior or establish the cause of a timeout.

## Carry the regression into CI

Keep the sanitized trace, independent ledger, regression JSON and selected options together under review. The two fictional directories above are complete portable examples. Run the commands below on a fresh checkout with the same package versions. Use a new output path for each export. The checker always rebuilds from the supplied sources. It never executes a saved checkpoint. A changed artifact, checkpoint selection or normalized source record fails comparison. A coordinated replacement of all trusted files is outside this check.

```sh
winnilab-incident replay --branch baseline booking-fork.local.json "$B/trace.json" "$B/ledger.json"
# Replay verified baseline fail    (exit 1)
winnilab-incident replay booking-fork.local.json "$B/trace.json" "$B/ledger.json"
# Replay verified repair pass      (exit 0)
winnilab-incident replay --m13 refund-fork.local.json "$R/trace.json" "$R/ledger.json"
# Replay verified repair pass      (exit 0)
winnilab-incident fork "$B/trace.json" -o missing.local.json
winnilab-incident replay missing.local.json "$B/trace.json"
# Replay inconclusive repair inconclusive    (exit 3)
```

`fork` exits 0 on successful capture, including inconclusive evidence. `replay` requires a timed-out attempt with a strictly later post. A missed fault exits 3 even if the ledger looks safe. Try the unaffected control with `--operation operation-2` on both commands. With the fault present, exactly one correct post and a matching success are required to pass. A lone post with no confirmation remains inconclusive. Invalid input, edits to the saved result and mismatched sources exit 2. [Evidence Lab CI](../../.github/workflows/evidence.yml) exercises all four exits for both profiles. The [offline tests](tests/test_studio_replay.py) also deny network calls, subprocesses and file writes during replay.

These examples use synthetic evidence. Keep private sources and local regressions outside shared repositories. Authority aliases, values and relative times may still reveal details about an incident. Obtain approval for any sharing.

[Rehearse a private operator review and check the later CI rerun](OPERATOR.md)
