# Winnilab roadmap

**Updated 17 December 2026** · [Engineering plan](docs/engineering-plan.md) · [Test plan](docs/test-plan.md)

Our first milestone is a question anyone can investigate. **Why did an agent receive one confirmation while the hotel booked two rooms?** By v0.1 an engineer should be able to answer it, change one handoff and verify the fix locally.

The design, synthetic exercise and first two [tutorials](docs/tutorials/README.md) are available today. The milestones below are ordered by dependency. Dates depend on evidence from each stage.

## Available today

- [x] Choose an independent discrete-event engine with a visual debugger.
- [x] Publish the [incident exercise](examples/booking/incident.txt), [visual concept](docs/images/incident-replay.png) and Apache 2.0 license.
- [x] Define v0.1 engineering decisions and acceptance criteria.
- [x] Publish the [guided investigation](docs/tutorials/01-investigate.md) and [standalone Python experiment](docs/tutorials/02-retry-policy.md).

## 1 · Replay a failed booking

**First experiment · Planned · T1–T3**

- [ ] Define a versioned scenario and run format. Keep the expected answers outside the inputs.
- [ ] Build a single-process scheduler, simulated hotel, primary and backup workers.
- [ ] Show a read-only timeline with keyboard stepping, state changes and causal links.
- [ ] Publish a verified [tutorial](docs/tutorials/README.md) showing how to generate a failed run and follow the missing receipt in the timeline.

**Exit when** the same failing booking reproduces across 100 fresh runs and the viewer shows the two hotel records and one saved receipt. Time-box the first attempt to 48 hours. Record what remains if the time box expires.

## 2 · Change one decision

**Checkpoint and comparison · Planned · T4–T6**

- [ ] Replay a recorded model response offline. If a fork changes a recorded input, stop and identify the fields that changed. Only scripted services recompute.
- [ ] Expose the same validated checkpoint fork through a local button and the CLI.
- [ ] Compare matched, added and removed operations. Export a child that opens independently.
- [ ] Publish a verified [tutorial](docs/tutorials/README.md) showing how to fork at the handoff and compare the original and corrected runs.

**Exit when** an unchanged fork reproduces the parent. Preserving the original key yields one room and the same behavior as a fresh run with that policy. The parent file stays unchanged. All six combinations of key policy and crash timing return the [expected outcomes](docs/test-plan.md).

## 3 · Ship v0.1

**Offline release · Planned · T7**

- [ ] Exercise the 10,000-event and 16 MiB boundaries, including clear errors beyond each limit.
- [ ] Include one reviewed, sanitized real-model recording generated with fictional input. Keep live calls out of automated tests.
- [ ] Test a clean wheel installation on Linux x86-64 and macOS arm64. Verify local playback without credentials.
- [ ] Publish the package, sample run, checksums, test results and limitations together in a [GitHub Release](https://github.com/ArielSmoliar/Winnilab/releases).
- [ ] Publish a verified [tutorial](docs/tutorials/README.md) showing how to install the release and share an offline case with another engineer.

**Before release** run two usability pilots. Can an uninvolved engineer identify the early handoff and explain the duplicate within 60 seconds? Can another engineer adapt the scenario to a different resource within two hours without changing the kernel? Publish the observations even if the targets are missed. Use repeated comparisons before claiming the viewer beats plain logs.

## Beyond v0.1

These are research directions. Prioritize them using failures and limitations uncovered by contributors.

| Direction | Evidence to seek first |
|---|---|
| Reusable simulation components | Two independently authored components work together without kernel changes. |
| Framework adapters | A team reproduces a real, sanitized issue through an adapter and can explain every simulated tool substitution. |
| Architecture experiments | Comparing several policies under a fixed workload changes a real engineering decision. |
| Automated failure discovery | A bounded search finds an unknown failure and reduces it to a case another developer can replay. |
| Living worlds and mixed fidelity | Cheaper simulated actors preserve a measured conclusion when replaced by more realistic ones. |

## Help shape the next milestone

Try the [incident exercise](examples/booking/incident.txt) before reading the explanation. [Report what was unclear](https://github.com/ArielSmoliar/Winnilab/issues/new) or contribute a fictional failure sequence with the outcome you would expect. Please leave private logs, customer information and credentials out of issues.
