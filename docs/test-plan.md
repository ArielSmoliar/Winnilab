# Winnilab v0.1 acceptance tests

[Engineering plan](engineering-plan.md) · [Booking exercise](../examples/booking/incident.txt)

These tests cover the full v0.1 target. See [milestone evidence](demos/README.md) for the subset verified so far. Use separate, empty directories for baseline and child runs. Use only the supplied fictional data. Disable outbound service access and leave loopback available for the local viewer.

## 1. Reproduce the incident

Generate a run with the worker-local key policy and a crash after the hotel commits the first room. Save the result, quit and reopen it. At the last event the hotel holds two $198 rooms. Only HH-832 is saved locally. The check must fail even though a receipt exists. Look for the day 4 handoff, day 21 first commit, crash and retry. Back up one event at a time. The saved receipt must disappear before either reservation does.

Run the same inputs 100 times with pinned component versions. Expect one behavioral digest. Change the run label and verify that only the bundle integrity digest changes. Two events with the same timestamp must retain insertion order.

## 2. Cross policy with crash timing

Each row represents two independent runs. A pass requires exactly one reservation at $198 with its matching saved receipt. Count unique hotel records separately from calls. A crash before dispatch means the primary never sent the request.

| Crash point | Worker-local keys | Preserved intent key | Calls reaching hotel per run |
|---|---|---|---:|
| None | Pass | Pass | 1 |
| Before dispatch | Pass | Pass | 1 |
| After commit, before local save | Fail, two rooms | Pass, one room | 2 |

Verify a single recovery two virtual seconds after each injected crash. An expected failure is a successful regression test only if the original run explicitly reports the failed check. A crash that never fires must be visible as an unexercised case.

## 3. Inspect and branch

- Open the local timeline at `/`. Select events with mouse and keyboard, including the first, last and an empty selection. Inspect before/after state and follow a causal link across days. Results must be readable without color. Hide explanatory labels for the diagnostic exercise.
- Rewind to immediately before the day 4 handoff. The Fork action is available only at that checkpoint on a validated compatible run. Try an unchanged fork. Its history and outcome match the parent, and its lineage differs.
- Preserve the intent key via Fork. Expect HH-831 returned on both calls, only one room held and HH-831 saved. Compare to a fresh run with that policy. Confirm the changed handoff is the first relevant field difference and no daily quote moved to a different day.
- Repeat from the CLI. Compare the two child behaviors. Export each child and reopen without the parent. Check that the original file is byte-for-byte unchanged. Add an extra retry in a test fixture. The comparison must label it unmatched and preserve all subsequent pairings.
- Submit twice quickly, then from two tabs. One logical request must not create multiple children. Try an outdated parent digest, arbitrary policy, changed checkpoint and expired viewer session. Each must produce an explicit refusal. Close the tab mid-run and reopen. An interrupted export must never look complete.

## 4. Exercise failure paths

| Input or action | Expected outcome |
|---|---|
| Missing file, empty, truncated or invalid JSON, duplicate field, float, invalid time, broken parent reference | Identify the invalid field or event and stop before execution |
| Changed content with original integrity digest | Reject the damaged file, preserve original |
| Changed component version with otherwise valid file | Compatible history remains readable, rerun and fork disabled |
| Unknown format version | Reject before rendering or executing |
| Missing recorded response, changed prompt or model settings in a valid test input | Block at the call with the mismatch reason and changed field names. Add a separate fixture where the new key alters a post-checkpoint request. Require the same stop, with the parent intact. No network request or invented answer |
| Matched recording, outbound services disabled | Use the stored response and show its provenance |
| HTML-like string in a valid label | Show literal text, no execution or external loading |
| Unsupported origin, missing session token or arbitrary path | Deny access. No state changes or file disclosure |
| Viewer disconnect, server error or denied export | Visible retry or reopen instructions. No false success |
| 10,000 events within budget, 16 MiB file within count | Last event accessible, start and end reachable by keyboard |
| One event or byte over its limit, same-time scheduling loop | Explicit limit error, incomplete result cannot pass |

## 5. Release and usability evidence

Install the built wheel in a clean environment on each supported target. Use the packaged example and browser assets offline. Repeat the matrix, fork and comparison. Record OS, Python and component versions, artifact digest and test report. Verify the sanitized real-model fixture contains only fictional inputs, request settings and the approved response. Synthetic substitutes must have a separate label and cannot satisfy this release check.

For the usability pilot, give an engineer only the neutral log. Give a different engineer the same task in the debugger without hints, solution text or access to the README diagnosis. Time to a correct explanation starts at first view. The target is 60 seconds to identify the dropped key and explain why recovery created a different reservation. Record errors and requests for help. Repeat with a second case and reverse assignments before drawing conclusions.

Ask a second engineer to model a different reservable resource within two hours using the component guide, without editing the scheduler. Record any required changes. Publish anonymized measurements and limitations alongside the release.
