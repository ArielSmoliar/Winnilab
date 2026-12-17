# Winnilab roadmap

[Live milestones](https://github.com/ArielSmoliar/Winnilab/milestones) · [Engineering plan](docs/engineering-plan.md) · [Acceptance tests](docs/test-plan.md) · [Tutorials](docs/tutorials/README.md)

**Milestone 10 · Regression Studio** · [Open Regression Studio](https://arielsmoliar.github.io/Winnilab/demos/m10.html) · [Tutorial 12](https://arielsmoliar.github.io/Winnilab/suite.html) · [First contributor trial](labs/bring/STARTER.md) · [Results](docs/demos/m10-results.md)

**Milestone 9 · Bring your own agent** · [Open agent lab](https://arielsmoliar.github.io/Winnilab/demos/m9.html) · [Tutorial 11](https://arielsmoliar.github.io/Winnilab/bring.html) · [Integrations](labs/bring) · [70 runs](docs/demos/m9-results.md)

**Milestone 8 · Evidence Lab** · [Open Evidence Lab](https://arielsmoliar.github.io/Winnilab/demos/m8.html) · [Tutorial 10](https://arielsmoliar.github.io/Winnilab/evidence.html) · [Bring two records](https://github.com/ArielSmoliar/Winnilab/tree/main/labs/evidence) · [Results](https://github.com/ArielSmoliar/Winnilab/blob/main/docs/demos/m8-results.md)

**Milestone 7 · Incident to Regression** · [Open refund replay](https://arielsmoliar.github.io/Winnilab/demos/m7.html) · [Bring a handler](https://github.com/ArielSmoliar/Winnilab/tree/main/labs/regression) · [Tutorial 9](https://arielsmoliar.github.io/Winnilab/regression.html) · [42 outcomes](https://github.com/ArielSmoliar/Winnilab/blob/main/docs/demos/m7-results.md)

**Milestone 6 · Living Worlds** · [Interactive month](https://arielsmoliar.github.io/Winnilab/demos/m6.html) · [Tutorial](docs/tutorials/08-living-worlds.md) · [Matched decisions](docs/demos/m6-results.md) · [292-case matrix](labs/compatibility) · [Paired exercise](docs/trust-study.md)

**Milestone 5 · Experiment Studio** · [Interactive experiment](https://arielsmoliar.github.io/Winnilab/demos/m5.html) · [Regression tutorial](docs/tutorials/07-regression.md) · [Matched results and failure trace](docs/demos/m5-results.md)

**Milestone 4 · Portability Lab** · [Try the ADK demo](https://arielsmoliar.github.io/Winnilab/demos/m4.html) · [Port an agent](docs/tutorials/06-port-agent.md) · [Write a component](docs/component-guide.md) · [Results](docs/demos/m4-results.md)

**Milestone 3 engineering preview** · [Install and share a run](docs/tutorials/05-offline.md) · [Candidate notes and pilot status](docs/release-notes.md). The human diagnosis, handoff and reuse checks remain open. Publishing requires an approved tag.

## What each phase delivers

| Phase | What someone can do at the end | Proof of completion |
|---|---|---|
| **0 · [Design](docs/engineering-plan.md)** · Complete | Investigate a synthetic incident and try two retry policies in Python | [Incident log](examples/booking/incident.txt), [visual concept](docs/images/incident-replay.png), reviewed plan and [two tutorials](docs/tutorials/README.md) |
| **1 · [Replay](https://github.com/ArielSmoliar/Winnilab/milestone/1)** · Pilot pending | Generate the double booking locally and inspect the failure | 100 fresh runs produce one behavioral digest. The timeline shows two rooms and one saved receipt. |
| **2 · [Fork and compare](https://github.com/ArielSmoliar/Winnilab/milestone/2)** · Independent handoff pending | Rewind to day 4 and test a fix for the day 21 duplicate | The corrected fork matches a fresh run, holds one room and leaves the parent file intact. |
| **3 · [Release v0.1](https://github.com/ArielSmoliar/Winnilab/milestone/3)** · Candidate under review | Install the debugger, share a case and replay it offline | Tested artifacts, checksums, a portable example and published limitations |
| **4 · [Reuse across frameworks](docs/tutorials/06-port-agent.md)** · Working lab | Map one ADK function to two service models and compare retries | [12 repeatable cases](docs/demos/m4-results.md) with a fixed agent profile and the unchanged scheduler |
| **5 · [Compare architectures and find failures](labs/studio)** · Working studio | Sweep faults and timings, find a counterexample and test a fix | [384 matched runs](docs/demos/m5-results.md) and [replayable regression](docs/demos/m5-regression.json). Human handoff pending. |
| **6 · [Simulate living worlds](labs/worlds)** · Engineering complete | Compare 30 days of personal and enterprise decisions under changing permissions | [72 matched months](docs/demos/m6-results.md) and a [lost alert replay](docs/demos/m6-lost.json). [Offline and live histories match](labs/worlds/tests/test_browser.py) across all settings. Human trust research pending. |
| **7 · [Incident to Regression](https://arielsmoliar.github.io/Winnilab/regression.html)** · Engineering complete | Reproduce disputed refund effects, compare fixes and check your own Python handler in CI | [14 matched inputs × 3 handlers](https://github.com/ArielSmoliar/Winnilab/blob/main/docs/demos/m7-results.md), [independent checks](https://github.com/ArielSmoliar/Winnilab/blob/main/labs/regression/tests/test_acceptance.py) and [a portable replay](https://github.com/ArielSmoliar/Winnilab/blob/main/docs/demos/m7.json). External incident validation remains open. |
| **8 · [Evidence Lab](https://arielsmoliar.github.io/Winnilab/evidence.html)** · Engineering complete | Reconstruct a refund from two records, compare policies across uncertain timings and share a verifiable report | [241 compatible timings](https://github.com/ArielSmoliar/Winnilab/blob/main/docs/demos/m8-results.md), [independent checks](https://github.com/ArielSmoliar/Winnilab/blob/main/labs/evidence/tests/test_evidence_acceptance.py) and an [exact counterexample](https://github.com/ArielSmoliar/Winnilab/blob/main/docs/demos/m8-boundary.json). External trial pending. |
| **9 · [Bring your own agent](docs/tutorials/11-bring.md)** · Engineering complete | Map ADK and OpenAI tools, test Anthropic Messages and substitute Poppy or Muse-style policies | [35 matched pairs](docs/demos/m9-results.md), [SDK and callback tests](labs/bring/tests), [offline demo](https://arielsmoliar.github.io/Winnilab/demos/m9.html). First independent contributor trial pending. |
| **10 · [Regression Studio](docs/tutorials/12-suite.md)** · Engineering complete | Check a partial fix across a suite, change a local policy and compare before and after | [105 executions](docs/demos/m10-results.md), [five starters](labs/bring/STARTER.md) and [CI checks](.github/workflows/bring.yml). Timed independent trial pending. |

GitHub tracks current work. The criteria below define completion. Before closing each milestone, link the acceptance evidence and [show a working product demo](docs/demos/README.md#demo-at-every-milestone). A time box ending or a prototype screenshot alone cannot demonstrate working software.

## 1 · Replay a failed booking

**Question** — Why did Maya receive one confirmation when the hotel held two rooms?

| Deliverable | Handoff |
|---|---|
| [T1 · Run format, valid and invalid samples, validation and CI](https://github.com/ArielSmoliar/Winnilab/issues/1) | The same example works for the engine and viewer teams. |
| [T2 · Event queue, booking model and replay command](https://github.com/ArielSmoliar/Winnilab/issues/2) | Generate the failure from scenario inputs. Supply the run and 100-process reproducibility report. |
| [T3 · Read-only local debugger](https://github.com/ArielSmoliar/Winnilab/issues/3) | Inspect the generated run with keyboard navigation, timeline, state changes and causal links. |
| [Tutorial 3 · Replay and diagnosis pilot](https://github.com/ArielSmoliar/Winnilab/issues/4) | [Reproduce the failure](docs/tutorials/03-replay.md) and collect observations from the log and viewer exercises. |

**Decision at 48 hours.** Demonstrate the generated run in a fresh process and the same history in the viewer. If repeated runs disagree, fix replay before branching. If the viewer needs hints, revise it and repeat the pilot. Record whether an uninvolved engineer can explain the handoff and retry in 60 seconds. Report missed targets as well as successes.

## 2 · Change one decision

**Question** — Can we prevent the duplicate while still recovering after a crash?

| Deliverable | Handoff |
|---|---|
| [T4 · Strict offline model playback](https://github.com/ArielSmoliar/Winnilab/issues/5) | A changed request stops at the affected event and identifies changed fields. Only scripted services recompute. |
| [T5 · Checkpoint restoration and comparison](https://github.com/ArielSmoliar/Winnilab/issues/6) | Use stable operation IDs. Show the first changed field and unmatched operations. |
| [T6 · Fork button, CLI and portable export](https://github.com/ArielSmoliar/Winnilab/issues/7) | Both interfaces use the same engine. An exported child opens independently. |
| [Tutorial 4 · Compare the fix and verify six cases](https://github.com/ArielSmoliar/Winnilab/issues/8) | [Run the tutorial](docs/tutorials/04-compare.md) and [check all six results](docs/demos/comparison.md). |

**Exit test.** Restore immediately before the day 4 handoff. An unchanged fork must reproduce the parent. Preserving the original key must yield the same result as a fresh corrected run. Check both policies across three crash conditions. Only the original policy after a hotel commit and before receipt storage should duplicate a room. An injected crash that never fired is inconclusive. [See the six expected results](docs/test-plan.md#2-cross-policy-with-crash-timing).

## 3 · Ship v0.1 offline

**Question** — Can a second engineer install Winnilab and reproduce the fix without credentials or the original environment?

| Deliverable | Handoff |
|---|---|
| [T7a · Release candidate and clean-install tests](https://github.com/ArielSmoliar/Winnilab/issues/9) | Wheel, source archive, viewer assets, sanitized real-model recording and results for all 12 test groups |
| [T7b · Tutorial 5 and independent reuse](https://github.com/ArielSmoliar/Winnilab/issues/10) | Verify offline sharing on another machine. Publish both pilot results and limitations. |
| [T7c · Tagged GitHub Release](https://github.com/ArielSmoliar/Winnilab/issues/11) | Publish the exact tested files, checksums, sample and reports. Repeat the walkthrough using the public download. |

**Release criteria.** Test Python 3.12 and 3.13 on Linux x86-64 and macOS arm64. Accept the limits of 10,000 events and 16 MiB per run, and stop explicitly when either is exceeded. Use a reviewed recording made with fictional data. Keep live services out of CI. Measure whether a second engineer can adapt the scenario to another resource within two hours without changing the engine. Publish the result even if the target is missed.

## Optional labs

Milestones 4–10 are [optional experiments](labs/README.md) in the same checkout as the debugger. Each lab has its own installation instructions. The core v0.1 candidate still needs independent human pilots and release approval.

| Phase | Candidate deliverables | Evidence for the next investment |
|---|---|---|
| **4 · Reuse across frameworks** | [Component guide](docs/component-guide.md), simulated ferry and workshop, [ADK adapter](labs/portability) and [porting tutorial](docs/tutorials/06-port-agent.md) | Real ADK dispatch with scripted model turns reproduced a fictional lost confirmation. Changing only the retry key recovered one matching receipt in both services. [Inspect the traces](docs/demos/m4-results.md). |
| **5 · Compare architectures and find failures** | [Visual experiment builder](labs/studio), parameter sweeps, fault exploration, [reduced failure](docs/demos/m5-regression.json) and [regression tutorial](docs/tutorials/07-regression.md) | Compare reliability and service calls on a fixed workload. A second person should replay the unexpected duplicate after a successful ledger check and retry. Independent automated replay passed. Human confirmation remains open. |
| **6 · Simulate living worlds** | Two synthetic profiles, three simulated agents, permission changes, mixed-fidelity workloads and a [month-long tutorial](docs/tutorials/08-living-worlds.md) | [Compare decision reversals](docs/demos/m6-results.md) under alert loss and checkout verification. [Human research](docs/trust-study.md) is still required before making trust or adoption claims. |

## 7 · Turn a disputed action into a regression test

**Question** — Can a team show what happened after the caller received a valid refund receipt and keep a check for the fix in its own test suite?

| Deliverable | Acceptance evidence |
|---|---|
| [Python handler interface](https://github.com/ArielSmoliar/Winnilab/blob/main/labs/regression/README.md) | Inject the virtual service into an application function. Match separate caller and service records for one synthetic incident. |
| [Visual comparison](https://arielsmoliar.github.io/Winnilab/demos/m7.html) | Inspect the original, same-key retry and reconciliation under late, lost, dropped and normal delivery. Browser exports match local Python runs. |
| [CI checks](https://github.com/ArielSmoliar/Winnilab/blob/main/.github/workflows/regression.yml) | Require a failing unchanged control, a passing candidate and benign controls. Keep exact replay separate from outcome checks. Demonstrate the candidate’s limit at 560 ms. |

**Next evidence.** Have an outside engineer reproduce an authorized, de-identified incident, measure the time to verify a fix and repeat the test independently. The examples prove the behavior of this refund model only. Existing release and human pilot checks remain open.

## 8 · Test a fix when the original timestamp is uncertain

Can someone reproduce a disputed refund without picking a convenient arrival time?

| Deliverable | Acceptance evidence |
|---|---|
| [Two normalized records](https://github.com/ArielSmoliar/Winnilab/blob/main/labs/evidence/README.md) | Check that the original handler reproduces the caller and both refunds. Conflicting records identify the fields and yield no policy verdict. |
| [Interactive timing comparison](https://arielsmoliar.github.io/Winnilab/demos/m8.html) | Show every matching millisecond, inspect the first failure and compare changing the deadline with changing service retention. |
| [Independent handoff](https://github.com/ArielSmoliar/Winnilab/blob/main/.github/workflows/evidence.yml) | Recompute browser exports with the Python simulator, reject stale results and extract a single replay for the regression lab. |

**Next evidence.** Measure how long an outside engineer needs to normalize an authorized incident and have someone else repeat it. Record any behavior the model cannot express. Only synthetic evidence has been tested so far.

## 10 · First contributor regression

Can someone new to the project reproduce a failure, change a decision and leave a repeatable regression test within one hour?

| Deliverable | Evidence |
| --- | --- |
| Compare a quick fix and a full policy | [35 scenarios across five targets](docs/demos/m10-results.md) with visible counts and event logs |
| Test trusted code offline | [Starter projects](labs/bring/STARTER.md) with an editable policy, failing control and repeatable command |
| Hand off a regression | [Report verification](labs/bring/bring/regression.py) for built-in examples, local observation comparison for custom policies |

**Next evidence.** Measure independent setup and diagnosis, then have a teammate rerun the policy. Automated starter tests leave these human checks open.

## How we’ll deliver and share it

- **[Parallel development](docs/delivery.md#parallel-development)** starts with one shared contract. Split the kernel and viewer work after T1, then test their output together.
- **[Public site](docs/delivery.md#public-site)** starts with an inspectable case after replay works. Add a comparison after M2 and verified downloads at release. The website is a separate outreach effort.
- **[Contribute an incident](https://github.com/ArielSmoliar/Winnilab/issues/new)** with a fictional sequence, expected outcome and system that could verify it. Keep customer data, private logs and credentials out of issues.
