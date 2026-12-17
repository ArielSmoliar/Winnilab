# Delivering Winnilab v0.1

[Roadmap](../ROADMAP.md) · [Issue tracker](https://github.com/ArielSmoliar/Winnilab/issues) · [Engineering plan](engineering-plan.md) · [Acceptance tests](test-plan.md)

See the [product demos and experiment results](demos/README.md) for current progress. The first experiment tests whether two implementation agents can independently produce a compatible engine and viewer. A separate site can turn the same working example into a way for new contributors to discover the project.

## Parallel development

Start with one engineer or agent owning the run format. After [T1](https://github.com/ArielSmoliar/Winnilab/issues/1) passes, run at most two implementation agents in parallel and give an independent reviewer the acceptance tests. No one should have to infer the data format from a screenshot.

```mermaid
flowchart LR
  A["#1 Run format"] --> B["#2 Engine"]
  A --> C["#3 Viewer"]
  B --> D["#4 Replay pilot"]
  C --> D
  B --> E["#5 Recordings"]
  E --> F["#6 Restore and compare"]
  C --> G["#7 Integrate forks"]
  F --> G
  G --> H["#8 Comparison tutorial"]
  G --> I["#9 Release candidate"]
  D --> J["#10 Reuse pilot"]
  H --> J
  I --> J
  J --> K["#11 Verify release"]
```

Arrows show prerequisites for starting work. The viewer can start with the sample from #1 but needs the generated run from #2 before it can close. The release candidate can be prepared while the comparison tutorial is being verified. Keep the milestone reviews in order even when preparation overlaps.

### Who owns what

| Role | Owned changes | Required handoff |
|---|---|---|
| Integrator | [#1](https://github.com/ArielSmoliar/Winnilab/issues/1) format, sample, CI and version rules. [#7](https://github.com/ArielSmoliar/Winnilab/issues/7) shared fork controls. | A pinned commit with a valid and invalid sample. At integration, evidence that CLI and browser agree on the same input. |
| Engine agent | [#2](https://github.com/ArielSmoliar/Winnilab/issues/2) scheduler, booking logic and CLI. [#5](https://github.com/ArielSmoliar/Winnilab/issues/5) recordings. [#6](https://github.com/ArielSmoliar/Winnilab/issues/6) checkpoint and comparison. | A generated failing run, repeatability report, control fork, corrected fork and a mismatch case. |
| Viewer agent | [#3](https://github.com/ArielSmoliar/Winnilab/issues/3) local viewer, browser assets and interaction tests. | A keyboard-accessible inspector with no hints in neutral mode. Validate against a new engine run before handoff. |
| QA and tutorial author | [#4](https://github.com/ArielSmoliar/Winnilab/issues/4), [#8](https://github.com/ArielSmoliar/Winnilab/issues/8) and [#10](https://github.com/ArielSmoliar/Winnilab/issues/10) walkthroughs, acceptance reports and usability pilots. | Reproduce each claim from a clean checkout. Have people unfamiliar with the implementation perform the timed pilots. |
| Release owner | [#9](https://github.com/ArielSmoliar/Winnilab/issues/9) packaging, platform matrix and checksums. [#11](https://github.com/ArielSmoliar/Winnilab/issues/11) release verification. | Match candidate and published digests. A maintainer approves the release tag. |

These are responsibilities, not a five-person staffing requirement. One maintainer can integrate and release. Keep the person who authored a change separate from the person checking its evidence.

### First 48-hour experiment

| Elapsed time from kickoff | Work | Evidence before continuing |
|---|---|---|
| 0–6 h | Integrator defines the contract. Reviewer writes expected outcomes independently from the [log](../examples/booking/incident.txt). | Valid and rejected samples, compatibility rules, passing CI and one shared revision. Delay the split if the sample is ambiguous. |
| 6–24 h | Engine and viewer agents work in separate branches from that revision. Reviewer prepares the neutral exercise. | One command produces a real run. The viewer opens the agreed sample and shows a clear error on malformed data. |
| 24–36 h | Integrator replaces the viewer sample with freshly generated output. Agents fix integration failures in their own modules. | 100 clean processes give one behavioral digest. The inspector shows two hotel records and one saved receipt. |
| 36–48 h | Independent reviewer repeats the workflow, runs the diagnosis pilot if participants are available and verifies tutorial 3. | A linked run, browser evidence, test results, participant observations or outstanding recruitment, and a decision to proceed or repair. |

**Rules for handing off work**

1. Claim one issue and one branch. Name the starting commit, files owned and acceptance checks. Keep changes to the shared format with the integrator.
2. When an agent needs a field change, post the smallest failing example on the issue. Update the contract and both test samples together before refreshing dependent branches.
3. Link the issue, test commands, results, artifact locations and limitations in the pull request. A reviewer should be able to reproduce the result without the author’s session.
4. Keep recording state and checkpoint restoration sequential. Merge the fork controls only after the viewer and engine have each passed their own checks. Do not let the viewer derive hotel outcomes itself.

**How to decide if parallel work helped.** Track time from contract approval to the first integrated replay, time blocked on schema changes, integration rework and failures caught only after merging. Compare with a similar sequential task before claiming a speedup. If integration rework consumes the overlap, give one owner the next coupled change.

## Public site

**First visitor goal** — Can someone understand why one confirmation hid two reservations, inspect the evidence and try a related exercise without installing anything?

Use the existing tutorials to reach developers, infrastructure engineers and product teams. Build the public experience in stages. It should work from synthetic, versioned artifacts and remain separate from the local debugger. The [tutorial site](https://arielsmoliar.github.io/Winnilab/) runs on GitHub Pages. See the [site build guide](../site/README.md).

| Trigger | Website deliverable | Primary visitor action | Verify before promotion |
|---|---|---|---|
| **Now** | Use the [README](../README.md) and [tutorials](tutorials/README.md) as the entry point. Collect recurring questions in GitHub issues. | Try the log or six-case Python exercise. | Both tutorials run with their stated prerequisites. |
| **M1 replay verified** | Publish a small static site with a guided incident, an expandable timeline, tutorial links and a clear development status. | Inspect the day 21 crash and trace the missing key to day 4. | A visitor can reach the evidence using a phone or keyboard. The displayed records match the generated sample. |
| **M2 comparison verified** | Add a side-by-side explanation using exported parent and child runs. Give each example its own shareable page. | Compare room counts, receipts and attempts. Propose another failure case. | Label stored results as recorded examples. Check the numbers against the six-case report. |
| **v0.1 published** | Add a versioned quickstart, release files, supported platforms, checksums and a contribution guide. | Install locally, reproduce a run and share a sanitized example. | An independent user can follow the public links on a clean machine. |

### Reach and measurement

- **Discovery.** Give each tutorial a stable URL, descriptive page title and preview image. Start with the question “Why did my AI agent book twice?” Link from the README and release notes. Point example pages back to the source and version used.
- **Engagement.** Measure visits by referral source, starts of the incident, reveals of the comparison, tutorial clicks and outbound release clicks. Keep the counts separate. A download click cannot prove a successful local run.
- **Contribution.** Invite a fictional failure report at the end of each example. Count reports another developer can reproduce and independently contributed components. Ask for voluntary confirmation of successful local replay.
- **Iteration.** Establish a baseline during the first two weeks after the site launches. If visitors leave before opening the incident, simplify the opening page. If they reach the tutorial but cannot reproduce it, fix setup before expanding outreach.
- **Privacy.** Start without sign-up, uploaded traces or connections to local debugger sessions. Publish only reviewed synthetic artifacts. If analytics are added, document the data collected and exclude event payloads and credentials.

Site work can proceed alongside the next engineering milestone once its source artifacts are verified. A website deployment is not a dependency for releasing the offline package.
