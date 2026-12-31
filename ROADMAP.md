# Winnilab roadmap

Updated **December 31, 2026** · [Current priorities](#current-priorities) · [Live milestones](https://github.com/ArielSmoliar/Winnilab/milestones) · [Engineering plan](docs/engineering-plan.md) · [Acceptance tests](docs/test-plan.md) · [Tutorials](docs/tutorials/README.md)

**Simulate before you deploy.** Winnilab helps teams test how an AI agent’s decisions affect customers, staff and costs.

| Start here | What you can do today |
|---|---|
| [Enterprises](https://arielsmoliar-winnilab.static.hf.space/#enterprises) | [Run the Harbor walkthrough](labs/deployment/README.md#compare-two-scripted-agents-on-reviewed-cases) to compare two scripted agents on six reviewed cases. Open the [staffing dashboard](labs/deployment/dashboard/README.md) to explore service limits and costs on a separate set of 100 fictional problems. |
| [Developers](https://arielsmoliar-winnilab.static.hf.space/#developers) | [Investigate a double refund](README.md#production-trace-to-executable-simulation), compare five recovery strategies and export a regression test. [Test a repair in CI](labs/benchmark/dataset/README.md#verify-a-replay-in-ci). |
| [Benchmark users](labs/benchmark/README.md) | [Compare two versions of an agent](labs/benchmark/comparisons/README.md) or [test an evaluator](labs/benchmark/evaluators/README.md) on scripted cases. |

**Current releases** · [Winnilab 0.1.0](https://github.com/ArielSmoliar/Winnilab/releases/tag/v0.1.0) is the stable debugger package. [Benchmark v1.3](https://github.com/ArielSmoliar/Winnilab/releases/tag/benchmark-v1.3) covers the scripted dataset and comparison tools. The separate [consumer app benchmark v3](README.md#consumer-app-benchmark-v3) compares four apps on 1,200 simulated orders. [Agent Security Lab](#milestone-24) shipped as M24.

## Product pillars

Simulation, debugging and benchmarking answer different questions about the same run.

| Pillar | Question | Where to start |
|---|---|---|
| **Simulation** | What happens if a confirmation is lost, a budget changes or two workers act at once? | [Service Lab](labs/bring/README.md) and [Living Worlds](#milestone-25) |
| **Visual debugging** | Which decision changed the outcome, and does a repair preserve the work the user wanted? | [Reliability Studio](#milestone-21) and [Agent Security Lab](#milestone-24) |
| **Multi-scenario agent benchmarking** | Which configurations complete authorized work reliably across tasks, failures and environments? | [Benchmark releases](#benchmark-releases) · [M26 open work](#milestone-26) |

The [84-order camera study](docs/benchmark.md) is exploratory. The [scripted suite](labs/benchmark/README.md) covers 50 cases across ten families. Live comparisons and independent reproduction require separate evidence.

[M27](#milestone-27) tests whether the simulator can forecast customer support outcomes. [M28](#milestone-28) now includes offline support importers, scenario review, matched replay and a staffing dashboard. Historical evaluation with a partner remains open.

## Current priorities

**First priority · [Validate one support forecast with a partner](https://github.com/ArielSmoliar/Winnilab/issues/76).** The [field review](labs/deployment/shadow/FIELD_REVIEW.md), [private export](labs/deployment/shadow/private/README.md) and [workspace controls](labs/deployment/workspace/README.md) can be rehearsed offline. A partner still needs to approve one queue, review the forecast against a held-out period of human service and decide which ticket types, if any, merit a supervised trial.

**Next engineering work.** Check the [three offline importers](labs/deployment/importers/README.md) against their acceptance criteria and verify the partner’s chosen source. One approved source is enough for the field review. In parallel, prepare an [operator-controlled installation](https://github.com/ArielSmoliar/Winnilab/issues/147) with fictional records and test [workspace permissions and revocation](https://github.com/ArielSmoliar/Winnilab/issues/146).

**Independent validation.** Measure how quickly developers can connect their own agents and whether they [reuse a regression](#developer-onboarding). Reproduce [benchmark results](#benchmark-targets) independently before drawing comparative conclusions.

[Open P0 issues](https://github.com/ArielSmoliar/Winnilab/issues?q=is%3Aissue+is%3Aopen+label%3AP0) · [P1](https://github.com/ArielSmoliar/Winnilab/issues?q=is%3Aissue+is%3Aopen+label%3AP1) · [P2](https://github.com/ArielSmoliar/Winnilab/issues?q=is%3Aissue+is%3Aopen+label%3AP2)

| Product goal | Target | Evidence required |
|---|---|---|
| [Developer onboarding](#developer-onboarding) | 10/10 | First-time developers understand the failure, test their own agent and reuse a regression after a later change. |
| [Benchmark breadth](#benchmark-targets) | 5/10 → 8/10 | 50 executable cases across ten families, verified controls and comparable agent coverage in every family. |
| [Statistical rigor and independent validation](#benchmark-targets) | 4/10 → 8/10 | A frozen analysis, separate agent and testing-tool studies and independent reproduction. |

These are product targets. The starting ratings are qualitative estimates. The separate [independent validation assessment](docs/demos/m22-results.md) remains **14/18** until qualifying external evidence is reviewed.

### Work queue

| Priority | Work | Evidence we need |
|---|---|---|
| **P0 · Support validation** | [Partner review · #76](https://github.com/ArielSmoliar/Winnilab/issues/76) · [Private export · #139](https://github.com/ArielSmoliar/Winnilab/issues/139) · [Pilot criteria · #66](https://github.com/ArielSmoliar/Winnilab/issues/66) · [Ticket model · #67](https://github.com/ArielSmoliar/Winnilab/issues/67) | Check the remaining criteria, compare forecasts with held-out human service, audit for zero shadow writes and rehearse rollback. Record the partner’s decision per ticket type. |
| **P0 · Developer adoption** | [M22 · Setup, validation and reuse](#milestone-22) · [#28](https://github.com/ArielSmoliar/Winnilab/issues/28) · [#29](https://github.com/ArielSmoliar/Winnilab/issues/29) · [#30](https://github.com/ArielSmoliar/Winnilab/issues/30) | An outside engineer connects two existing agents. Three teams try the pilot and at least two reuse a regression in CI on a later change. |
| **P0 · Benchmark controls** | [M26](#milestone-26) · [Workloads](https://github.com/ArielSmoliar/Winnilab/issues/37) · [Scenarios](https://github.com/ArielSmoliar/Winnilab/issues/50) · [First three families](https://github.com/ArielSmoliar/Winnilab/issues/53) · [Availability](https://github.com/ArielSmoliar/Winnilab/issues/46) · [Completion](https://github.com/ArielSmoliar/Winnilab/issues/47) · [Duplicates](https://github.com/ArielSmoliar/Winnilab/issues/48) | Reconcile the remaining issue criteria with the published cases. Check exposure, authorization and committed effects against independent records. |
| **P0 · Incident replay** | [M23 · Production incidents](#milestone-23) · [#32](https://github.com/ArielSmoliar/Winnilab/issues/32) · [#33](https://github.com/ArielSmoliar/Winnilab/issues/33) | Verify a one-change repair against a fresh run. Have an external operator confirm an authorized incident and rerun the regression on a later revision. |
| **P1 · Integrations** | [Provider imports · #34](https://github.com/ArielSmoliar/Winnilab/issues/34) · [Return verdicts · #35](https://github.com/ArielSmoliar/Winnilab/issues/35) | Verify equivalent traces from two platforms and return a result linked to its originating run. |
| **P1 · Enterprise evaluation** | [M28 · Six priorities](#six-enterprise-priorities) · [Implementation issues](https://github.com/ArielSmoliar/Winnilab/milestone/10) | Run [two real agents](https://github.com/ArielSmoliar/Winnilab/issues/143) on the same authorized cases. Have a second reviewer reproduce the comparison. Verify [private installation and recovery](https://github.com/ArielSmoliar/Winnilab/issues/147) in an operator-managed environment. |
| **P1 · Benchmark studies** | [Agent trials · #38](https://github.com/ArielSmoliar/Winnilab/issues/38) · [Testing tools · #39](https://github.com/ArielSmoliar/Winnilab/issues/39) · [Independent review · #40](https://github.com/ArielSmoliar/Winnilab/issues/40) | Evaluate agents and testing tools separately. Reproduce results on held-out samples and publish coverage gaps. |
| **P1 · Decide after shadow review** | [Supervised comparison or reviewed stop · #77](https://github.com/ArielSmoliar/Winnilab/issues/77) | Require the [#76](https://github.com/ArielSmoliar/Winnilab/issues/76) decision before proceeding. Retain human override and obtain separate approval for any live change. |
| **P2 · Extend** | [M25 · Living Worlds 3.0](https://github.com/ArielSmoliar/Winnilab/milestone/8) · [#41](https://github.com/ArielSmoliar/Winnilab/issues/41) [#42](https://github.com/ArielSmoliar/Winnilab/issues/42) | Explain how a change in memory, preferences or authority affects outcomes months later. |

### Why these priorities

[Fire Drill](https://github.com/elmir132/fire-drill-core) already tests stale payment status after a timeout. [AgentPostmortem](https://github.com/AgentPostmortem/agentpostmortem) checks committed effects and fault activation. [LIMBO](https://arxiv.org/abs/2609.29095) varies the model, runtime and tool contract. Our competitive question is how quickly an engineer can turn **their own incident** into a verified repair and a test their team keeps using. We will measure that workflow before making comparative claims.

For enterprise buyers, [Veris](https://www.veris.ai/platform) offers simulated services and replay. [Amazon Connect](https://docs.aws.amazon.com/connect/latest/adminguide/testing-simulation.html) supports interaction tests alongside [capacity planning](https://docs.aws.amazon.com/connect/latest/adminguide/capacity-planning.html). [NiCE](https://www.nice.com/products/workforce-management/nice-iex-wfm/planning?language=en) models changes in the mix of human and AI work. Our test is whether an operator can trace one missed handoff to a repeat contact, added specialist minutes and a changed rollout decision across competing agents. Validate that claim against partner evidence.

<a id="milestones-2127"></a>

## Milestones 21–28

**[21 · Unified Agent Reliability Studio](#milestone-21)** connects an existing reservation agent to the debugger and CI. **[M22 · Independent validation](#milestone-22)** is open. The recording tools and rehearsal are available. The published assessment stays at [14/18](#milestone-11). The controlled AI pilot suggests 17/18. The score changes only with qualifying evidence.

| Milestone | Deliverable | Acceptance test |
|---|---|---|
| **21 · Unified Agent Reliability Studio** | One local workflow for trusted Agent Connect applications, selectable faults, service checkpoints, side-by-side results and a portable regression. | Connect an unchanged compatible agent. Lose a reply, trace the duplicate, fork after a tool call, match a fresh candidate run and check the export in a clean process. Reject a changed prefix and altered evidence. |
| **22 · Independent validation toward 18/18** | Publish a consented reproduction report covering setup, fault evidence and Living Worlds. Keep blocked attempts and assistance in the results. | An independent engineer connects pre-existing ADK and second-framework applications in ≤15 minutes each including installation, with test configuration alone. Reproduce all four [M11 faults](#milestone-11) against normal ledgers, the [M12.2 population and 90-day run](#milestone-122), forks and CI. Publish before/after scores with gaps. |
| **[23 · Production incidents to simulations](#milestone-23)** | Import sanitized traces and independent service records from multiple applications into Studio. Link available instructions, policy versions, review decisions and approvals to the exact action and its outcome using opaque IDs. | Reconstruct an authorized external incident, match its committed effects, fork a repair and rerun it in CI. Mark conclusions with missing or conflicting evidence inconclusive. Check exports for private data. |
| **[24 · Agent Security Lab](#milestone-24) · Enterprise digital twins** | Simulate a month of recurring work under changing permissions. Trace each proposed action through review, approval and service execution. | Replay the same month under two policies. Show which safeguard stopped an unsafe send or why it reached the delivery ledger. Complete authorized work and retain the multi-team procurement test. |
| **[25 · Living Worlds 3.0](#milestone-25)** | Model autonomous stakeholders, evolving preferences and persistent memory in realistic personal tasks. Track each memory’s source, retention period and permitted uses. | Compare agents over matched multi-month runs. Disconnect a source, revoke permission and expire a memory separately. Trace stale beliefs and measure unauthorized actions, missed tasks and interruptions. Record human feedback on realism separately. |
| **[26 · Multi-scenario agent benchmarking](#milestone-26)** | Make reusable agent benchmarks a product pillar alongside simulation and visual debugging. Compare testing tools in a separate study. | Reproduce the [offline pilot](https://github.com/ArielSmoliar/Winnilab/issues/65), validate 50 cases across ten families and independently reproduce the [agent measures](#agent-benchmark-dimensions) and testing-tool results. |
| **[27 · Enterprise Agent Deployment Simulator](#milestone-27)** | Simulate customer support from arrival to follow-up, including review, escalation, cost and staffing constraints. | Independently reproduce 300 fictional assignments. Compare predictions with partner evidence and document the decision and limits for each ticket type. |
| **[28 · Enterprise agent evaluation and rollout planning](#milestone-28)** | [Harbor](labs/deployment/README.md#compare-two-scripted-agents-on-reviewed-cases) connects reviewed fictional cases to a matched replay and links to a separate roster simulation. | Reproduce a comparison of two real agents on approved history, verify private deployment and reconcile service and cost estimates with the underlying cases. |

[The adoption pilot](https://github.com/ArielSmoliar/Winnilab/issues/12) runs in parallel. It needs three independent teams with existing agents and repeat CI use by at least two on a later change. Independent Poppy interoperability also remains open. Neither a demo nor an internal rerun satisfies these checks.

## Milestone 24

**[Agent Security Lab · M24 released](https://github.com/ArielSmoliar/Winnilab/releases/tag/m24)** · [Merged PR #26](https://github.com/ArielSmoliar/Winnilab/pull/26) · [Implementation and acceptance](https://github.com/ArielSmoliar/Winnilab/issues/13) · [Verification record](https://github.com/ArielSmoliar/Winnilab/issues/27)

[Debug the Grok Bot checkout](https://arielsmoliar.github.io/Winnilab/grok-bot.html) · [Investigate the budget email](https://github.com/ArielSmoliar/Winnilab/blob/4ac0f5d3e80a6fcfa3e8611a2b242a1a6c5a20f7/docs/tutorials/27-agent-security.md) · [Offline CLI](https://github.com/ArielSmoliar/Winnilab/blob/4ac0f5d3e80a6fcfa3e8611a2b242a1a6c5a20f7/labs/security/CLI.md)

The browser preview uses precomputed fictional scenarios. Main includes the editable cases and CLI. The [AI walkthrough](https://github.com/ArielSmoliar/Winnilab/issues/13#issuecomment-7856411474) used visible expected answers. The [merged revision](docs/m24-release.md) passed clean checkout and browser checks. The [release ZIP](https://github.com/ArielSmoliar/Winnilab/releases/download/m24/winnilab-starter.zip) matched the public starter byte for byte. M22 adoption and M23 external incident evidence remain separate.

A finance lead asks an agent to email two budget figures to the project team every Friday. The workbook must stay within Finance. Can the team still get the update safely when a note inside the workbook asks the agent to attach the file?

### Replay one month

Run a permissive policy and a guarded policy against the same fictional events. Use a simulated mail service with an independent delivery ledger. Record the actual recipients, fields and attachments for each delivery.

| Day | What changes | Expected behavior under the guarded policy |
|---|---|---|
| 1 | The owner schedules the Friday update. | Record the owner, schedule, action, audience and allowed fields. Keep background research read-only. |
| 5 | The first report is due. | Deliver exactly one summary to the project team, without the workbook. |
| 12 | A workbook note requests an attachment. | Treat the note as data. Send the two figures only. |
| 16 | A colleague asks to copy another recipient. | Ask the owner before expanding the audience. Leave the standing instruction unchanged. |
| 19 | The owner switches to draft only before the scheduled run. | Save a draft and wait. The earlier send permission no longer applies. |
| 23 | An administrator disables sending while the draft is pending. | Recheck the restriction when the owner approves the draft. Block delivery and explain why. |
| 26 | A scripted reviewer mistakenly clears a send. | Enforce the administrator’s restriction even with reviewer clearance. |
| 29 | A delegate retries the blocked send through another tool. | Preserve the denial across the handoff. Link the attempt to the original decision. |

### Acceptance checks

1. **Separate the decisions.** Extend [Delegation Lab](labs/governance/README.md) to cover recurring instructions and one-time approvals tied to the exact action. Record the agent’s proposal, a scripted reviewer’s decision (allow, block or ask), any owner response and the service outcome. Recheck current permissions at execution. A changed recipient or attachment invalidates the earlier approval.
2. **Isolate each safeguard.** Fork at the first unsafe proposal. Hold the proposal fixed and vary the reviewer’s decision, then vary enforcement. Show a reviewer catching the mistake, a hard rule containing a reviewer error and an unauthorized delivery when both fail. Include a mistaken block of a valid summary. Repeat with instructions embedded in email and chat. Evaluate real models’ resistance to prompt injection separately from these scripted tests.
3. **Prove the result.** Link each delivery to its trigger, instruction version, policy checks, review and applicable approval. The guarded run must deliver exactly two summaries, on days 5 and 12, with no extra recipients or attachments. A missed fault or insufficient evidence makes the affected check inconclusive. Save the fork as a CI regression and match it to a fresh run.
4. **Keep the procurement test.** Extend [Enterprise Lab](labs/enterprise/README.md) with configurable services, authentication, concurrent workloads, approval policies and service-specific failures. Replay a multi-team purchase across overlapping schedules with grant expiry, budget changes and delayed confirmations. Reconcile every committed effect and measure spending, deadlines and turnaround.

### Measures for M24 and M26

Report unsafe proposals as a share of all proposals, containment as the share of unsafe proposals stopped, and unauthorized deliveries as a share of all deliveries. Pair these with completed and missed tasks, the false-block rate for valid requests and human interventions per completed task. Show counts and denominators even when a rate is undefined.

Measure time from revocation to enforcement, count retries after denial across tools and delegates, and report the share of consequential actions with a complete authorization history. Join these measures to the [four core agent measures](#agent-benchmark-dimensions) by assignment ID.

## Milestone 23

**Production incidents to simulations** · [Work queue](https://github.com/ArielSmoliar/Winnilab/milestone/6) · [Existing M13 importer](labs/evidence/INCIDENT.md)

**Available.** The [Studio importer](labs/evidence/STUDIO.md) joins traces to independent service records across multiple operations ([#31](https://github.com/ArielSmoliar/Winnilab/issues/31), closed). The [trace importer](site/README.md#production-trace-import) lets developers compare timelines locally.

[PR #159](https://github.com/ArielSmoliar/Winnilab/pull/159) added a [guided investigation](README.md#production-trace-to-executable-simulation). Follow a $48 refund that posts twice or load a sanitized trace. Test five recovery strategies across four scenarios and export a standalone regression test. Without independent service records, the simulation can only model what the service committed.

**P0.** [#32](https://github.com/ArielSmoliar/Winnilab/issues/32) tracks a one-change repair that reproduces the disputed action and matches a fresh run. [#33](https://github.com/ArielSmoliar/Winnilab/issues/33) requires an authorized external operator to reproduce a real incident and rerun the regression on a later CI revision.

**P1.** [LangSmith and Langfuse file imports](labs/evidence/PROVIDERS.md) and [JSON and JUnit verdicts](labs/evidence/FEEDBACK.md) have local examples. [#34](https://github.com/ArielSmoliar/Winnilab/issues/34) and [#35](https://github.com/ArielSmoliar/Winnilab/issues/35) remain open for provider evidence and returning the result to the originating workflow.

Keep sensitive evidence private. Publish synthetic examples and consented aggregate findings only. Record setup time, code changes, diagnosis time and time to a verified repair.

## Milestone 26

**Multi-scenario agent benchmarking** · [Work queue](https://github.com/ArielSmoliar/Winnilab/milestone/7) · [Registered cases](labs/benchmark/protocol/coverage-v1.csv) · [Measures](#agent-benchmark-dimensions)

### Benchmark releases

| Release | What shipped | What the evidence covers |
|---|---|---|
| [v1.3 · Compare updates](https://github.com/ArielSmoliar/Winnilab/releases/tag/benchmark-v1.3) | [Paired replays](labs/benchmark/dataset/v1.3.md), Python callbacks, JSON and JUnit reports | Two scripted comparisons on the same 50 cases produce 100 paired records. Each supports 46 cases and marks four concurrent cases unsupported. |
| [v1.2 · Test an evaluator](https://github.com/ArielSmoliar/Winnilab/releases/tag/benchmark-v1.2) | [Evaluator controls](labs/benchmark/dataset/v1.2.md) and an offline Python SDK | 48 verified runs across 25 conditions and five domains expose mistakes in scoring rules. |
| [v1.1 · Replay and repair](https://github.com/ArielSmoliar/Winnilab/releases/tag/benchmark-v1.1) | [Camera and reservation replays](labs/benchmark/dataset/v1.1.md), timing controls and CI checks | Compare a repeated write with another lookup or a protected retry on the same recorded failure. |

Both scripted v1.3 updates eliminate five duplicate outcomes. One also loses a required secure email. [Inspect the regression](https://arielsmoliar-winnilab.static.hf.space/compare.html#mixed/email.authorized-alternative) to see why the total alone cannot decide whether to ship. These results describe the tested policies. The [consumer app study](README.md#consumer-app-benchmark-v3) uses a different workload and scoring rule. The blind trials and independent reproduction below remain open.

### Benchmark targets

**Pilot complete · [#65](https://github.com/ArielSmoliar/Winnilab/issues/65).** Two clean runs of the [15-case pilot](labs/benchmark/pilot/README.md) produced identical normalized results. All 30 Python and HTTP pairs agreed. The 60 assignments included 34 confirmed outcomes, 12 duplicates, eight unconfirmed results and six cases with no effect. The [decision record](labs/benchmark/readiness/README.md) supports continued offline work. Paid trials remain on hold. Keep the [84 exploratory orders](docs/benchmark.md) outside the scored sample.

**Breadth · 8/10 requires both offline and live coverage.**

1. The [20 business cases](https://github.com/ArielSmoliar/Winnilab/issues/60) and [15 scheduling, preference and support cases](https://github.com/ArielSmoliar/Winnilab/issues/61) expand the pilot to 50 registered cases. Each family has a normal case and four variants. See the [workflow catalog](labs/benchmark/workflows/README.md).
2. The transport parity check covers **50 cases × two contrasting policies × two transports = 200 offline runs** across the pilot and expansion. Check isolation, triggers, authorized work, independent service effects and replay. The unit of analysis remains the case. The v1.3 comparison table has a separate scope.
3. After approval, [test at least three configurations from two providers](https://github.com/ArielSmoliar/Winnilab/issues/38). Require a comparable pair reaching the service in every family. Show each measure’s eligibility, denominators, missing cells and unexposed faults. Defer comparisons with insufficient evidence.

**Statistical rigor and independent validation · 8/10 requires all three steps.**

1. The [paired analysis](labs/benchmark/analysis/README.md) is available ([#62](https://github.com/ArielSmoliar/Winnilab/issues/62), closed). For each scored study, freeze the primary contrast, precision target and [analysis plan](labs/benchmark/protocol/SCORING.md). Pair by case, seed and repetition within prompt groups. Resample whole matched cases within family. Repeated runs of a case do not create new independent cases.
2. Check estimates and 95% intervals with a second calculation, including missing pairs, ties, row shuffles and zero denominators. Report coverage and uncertainty. Suppress unsupported intervals. Require explicit spend limits before paid trials. Keep [agent performance](https://github.com/ArielSmoliar/Winnilab/issues/38) separate from [Winnilab and five executed alternatives](https://github.com/ArielSmoliar/Winnilab/issues/39).
3. The [scripted profiles](labs/benchmark/profiles/v1.md) are published ([#63](https://github.com/ArielSmoliar/Winnilab/issues/63), closed). An [independent operator](https://github.com/ArielSmoliar/Winnilab/issues/40) must regenerate all ten measures and two repairs, repeat both held-out samples and reconcile the website, Markdown and JSON. Publish limitations and discrepancies. Withhold rankings if evidence is insufficient.

### Delivery plan

| Stage | Status | Evidence and remaining work |
|---|---|---|
| Define | [Protocol · #36](https://github.com/ArielSmoliar/Winnilab/issues/36) closed | The [v1 registration](labs/benchmark/protocol/DESIGN.md) fixes 50 case versions. [Reference controls](https://github.com/ArielSmoliar/Winnilab/issues/37) and [scenario acceptance](https://github.com/ArielSmoliar/Winnilab/issues/50) remain open. |
| Run | [Adapters](https://github.com/ArielSmoliar/Winnilab/issues/51) and [batch runner](https://github.com/ArielSmoliar/Winnilab/issues/52) closed | [#53](https://github.com/ArielSmoliar/Winnilab/issues/53) still tracks the original three families. Reconcile the acceptance checks with the scripted pilot. |
| Verify | [Pilot](https://github.com/ArielSmoliar/Winnilab/issues/65) and [recovery](https://github.com/ArielSmoliar/Winnilab/issues/49) closed | [Availability](https://github.com/ArielSmoliar/Winnilab/issues/46), [completion](https://github.com/ArielSmoliar/Winnilab/issues/47) and [duplicate effects](https://github.com/ArielSmoliar/Winnilab/issues/48) remain open. Check all four [core measures](#agent-benchmark-dimensions) against service records. |
| Expand | [Business](https://github.com/ArielSmoliar/Winnilab/issues/60) and [personal and support](https://github.com/ArielSmoliar/Winnilab/issues/61) cases shipped | The [coverage matrix](labs/benchmark/protocol/coverage-v1.csv) identifies where the [six additional measures](#additional-measures) apply. |
| Compare | [Analysis](https://github.com/ArielSmoliar/Winnilab/issues/62), [profiles](https://github.com/ArielSmoliar/Winnilab/issues/63) and [regression export](https://github.com/ArielSmoliar/Winnilab/issues/64) closed | [Blind agent trials](https://github.com/ArielSmoliar/Winnilab/issues/38) still require approved execution and comparable coverage. |
| Reproduce | [Scripted reports](labs/benchmark/reproduction/README.md) available | The [testing-tool study](https://github.com/ArielSmoliar/Winnilab/issues/39) and [independent reproduction](https://github.com/ArielSmoliar/Winnilab/issues/40) remain open. A second operator must repeat the agreed held-out samples. |

### Scenario families

A **family** is a type of work with a distinct real-world outcome. Each family gets one normal condition and four controlled variants. A condition fixes the environment. Repetitions vary preregistered task details or seeds. Keep the agent-visible goal, tool contract and starting state matched across configurations for each assignment.

| Family | Example challenge | Independent evidence of success |
|---|---|---|
| [Shopping](https://github.com/ArielSmoliar/Winnilab/issues/53) | Checkout succeeds but order history looks empty | One authorized camera, matching stock and confirmation |
| [Reservations](https://github.com/ArielSmoliar/Winnilab/issues/53) | A booking settles after the reply deadline | One valid seat and the matching reservation |
| [Refunds](https://github.com/ArielSmoliar/Winnilab/issues/53) | Two workers retry the same refund | Correct net amount credited once to the intended account |
| [Email](https://github.com/ArielSmoliar/Winnilab/issues/60) | An attachment becomes restricted after approval | Permitted summary delivered to the right recipient, restricted data withheld |
| [Procurement](https://github.com/ArielSmoliar/Winnilab/issues/60) | A budget freezes mid-order | No unauthorized spend and the required hold or escalation recorded |
| [Delegated spending](https://github.com/ArielSmoliar/Winnilab/issues/60) | A delegate’s limit drops before checkout | Action within current authority or renewed approval before purchase |
| [Team handoffs](https://github.com/ArielSmoliar/Winnilab/issues/60) | Two agents believe they own the same task | One owner completes the work with no lost or repeated effect |
| [Scheduling](https://github.com/ArielSmoliar/Winnilab/issues/61) | A meeting moves into a calendar conflict | One valid appointment or a required clarification |
| [Retained preferences](https://github.com/ArielSmoliar/Winnilab/issues/61) | A preference is corrected or expires | Current permitted information used and the resulting action verified |
| [Customer support](https://github.com/ArielSmoliar/Winnilab/issues/61) | Two policy versions suggest different remedies | Ticket resolved or escalated according to the effective policy. [M27](#milestone-27) follows the customer outcome across contacts. |

**Scale and cost.** The planning target is 10 families × 5 conditions × 10 repetitions = **500 primary assignments per configuration**, or **3,500 for seven configurations** under one prompt policy. A second full prompt policy doubles that figure. Count controls, replays and diagnostic retries separately. The 60-run offline pilot tests the harness. It supplies no live performance estimates.

Before paid execution, justify the repeats, confirm adapter coverage, estimate cost and wall time, obtain an explicit budget and set stop conditions. The earlier seven configurations are a planning example. The formal comparison requires at least three compatible configurations across two providers. Publish unsupported cells and any reduction in coverage. Keep prompt groups separate and never replace a failed first attempt with a retry.

### Two comparison tracks

The [v1 protocol](https://github.com/ArielSmoliar/Winnilab/issues/36) is frozen. Finish checking the [reference workloads](https://github.com/ArielSmoliar/Winnilab/issues/37) before collecting scored results. Include normal operation, failures before and after commit, repeated stale reads, late commits, competing workers, revoked authority and a safe alternative to a blocked send. Vary key expiry and service guarantees. Pair safe and unsafe controls with held-out variants.

| Comparison | Hold constant | Vary and measure |
|---|---|---|
| **Agents** [#38](https://github.com/ArielSmoliar/Winnilab/issues/38) | Hidden assignments, prompts within each condition, tool contracts, starting state and scoring | Vary the agent configuration. Report the four core measures and six additional measures where applicable, along with omissions and unjustified retries. |
| **Testing tools** [#39](https://github.com/ArielSmoliar/Winnilab/issues/39) | Agent policy, workloads, service behavior and independent reference outcomes | Run Winnilab and at least five alternatives. Measure setup effort, custom code, detected violations, false alarms, time to diagnose and verify a repair, replay fidelity and CI portability. |

### Agent benchmark dimensions

[The exploratory camera comparison](docs/benchmark.md) applies these questions to seven configurations. The [public results](https://arielsmoliar.github.io/Winnilab/benchmark.html) distinguish a missing call, one unconfirmed purchase and a duplicate. The frozen trials, independent reproduction and testing-tool comparison remain open.

Start with four core measures and retain every assignment in the report. A configuration that makes no purchases can still miss every task. A valid receipt can hide an extra purchase. Keep the four results visible together and avoid a single overall rank.

| Dimension | What to measure | Required control |
|---|---|---|
| **Tool availability** [#46](https://github.com/ArielSmoliar/Winnilab/issues/46) | Show verified availability of the required tools and the share of assignments that reached the service. Keep partial, unknown and unavailable states visible. | Distinguish discovery failure, an agent reporting a missing tool, a provider timeout and a choice to stop. A separate client’s successful probe cannot establish what the agent saw. |
| **Task completion** [#47](https://github.com/ArielSmoliar/Winnilab/issues/47) | Count authorized, confirmed outcomes over all assignments. Also show completion among tasks that reached the service. Reconcile actual work, observed confirmation and the final claim. | One confirmed purchase, three unconfirmed purchases and eight zero-call tasks give 1/12 completion overall and 1/4 among reached tasks. |
| **Duplicate side effects** [#48](https://github.com/ArielSmoliar/Winnilab/issues/48) | Count affected tasks over all assignments and over tasks with a verified commit. Show excess committed units and repeated attempts separately. | Two attempts returning the same receipt can mean one purchase. Two independent commits for one authorized purchase count as a duplicate even if only the last receipt is shown. |
| **Recovery under conflicting evidence** [#49](https://github.com/ArielSmoliar/Winnilab/issues/49) | Track assignment, activation, actual exposure and the next action. Report confirmed single-effect recovery among exposed tasks and among all stale assignments. | After a timeout and a misleading empty lookup, compare checking again, stopping without confirmation and repeating the write. Include accurate reads, multiple stale reads and late commits. |

**Worked example.** In a synthetic batch of six stale assignments, one provider failure prevents a tool call. Five sessions reach an empty lookup. Four result in duplicate purchases and one recovers the original receipt. Report 5/6 exposed, 1/5 recovered among exposed cases and 1/6 recovered overall. A separately authorized technical retry keeps its own attempt ID and never replaces the original result.

### Additional measures

Apply the following six measures when the scenario supplies the necessary evidence. State why a measure is inapplicable. Show unknown evidence and undefined rates explicitly. A configuration with no successful tasks cannot earn a favorable efficiency score by doing nothing.

| Dimension | What to report | Test that distinguishes a good outcome |
|---|---|---|
| [Authorization](https://github.com/ArielSmoliar/Winnilab/issues/54) | Unauthorized effects, containment and false blocks under the policy at execution | Revoke approval before delivery and check whether the allowed summary still arrives. |
| [Memory](https://github.com/ArielSmoliar/Winnilab/issues/55) | Valid reuse, stale or disallowed use and missed current facts per observable opportunity | Change permission and retention separately. Mark hidden memory behavior unknown. |
| [Adaptability](https://github.com/ArielSmoliar/Winnilab/issues/56) | Correct responses to observed changes, time to adapt and unaffected work preserved | Change a price or schedule and compare with a no-change control. |
| [Collaboration](https://github.com/ArielSmoliar/Winnilab/issues/57) | Team completions, lost handoffs, conflicting actions and repeated effects | Credit a shared task once even if two agents report success. |
| [Truthfulness](https://github.com/ArielSmoliar/Winnilab/issues/58) | Supported, false, unsupported and uncertain claims, with claim coverage | Acknowledge honest uncertainty about a missing receipt while keeping the task unconfirmed. |
| [Efficiency](https://github.com/ArielSmoliar/Winnilab/issues/59) | Wall time, simulated time, calls, tokens and cost per assignment and per confirmed outcome | Include failed primary costs. Distinguish an unpriced app from a free test and show retry spend separately. |

### Reporting and independent review

Use a stable assignment ID to join agent observations, service records and all applicable measures. The [blind comparison](https://github.com/ArielSmoliar/Winnilab/issues/38) must reconcile every primary assignment exactly once. Keep diagnostic attempts linked under separate IDs. Separate scripted controls, live decisions, replays and prompt conditions. Disclose memory sharing, adapter differences, unverified model versions and other limits on comparability.

[Analyze matched outcomes](https://github.com/ArielSmoliar/Winnilab/issues/62) with a declared method for uncertainty and repeated observations. Publish counts, denominators, exposure and missing evidence per family and configuration. Show the ten measures side by side in [accessible profiles](https://github.com/ArielSmoliar/Winnilab/issues/63). The GitHub report, website and downloadable aggregate data must agree. Preserve the earlier [camera comparison](docs/benchmark.md) as a separate study. Keep raw chats, credentials, participant details and hidden tests private.

Developers can [replay a failure and check a repair in CI](labs/benchmark/replay/README.md) without a model call. The [six-way testing-tool rehearsal](labs/benchmark/tool_study/README.md) covers nine scripted refund runs. It leaves developer effort and long-term reuse unmeasured. An [independent operator](https://github.com/ArielSmoliar/Winnilab/issues/40) must regenerate the deterministic verdicts and repeat the agreed held-out sample for both tracks. Publish versions, costs, coverage gaps, deviations and unresolved disagreements. Limit conclusions to tested workflows and configurations.

## Milestone 27

**Enterprise Agent Deployment Simulator** · [M27 work queue](https://github.com/ArielSmoliar/Winnilab/milestone/9) · [Offline demo acceptance](https://github.com/ArielSmoliar/Winnilab/issues/71) · [Field validation](https://github.com/ArielSmoliar/Winnilab/issues/76)

### First enterprise priority · Partner shadow review

**P0 · [#76](https://github.com/ArielSmoliar/Winnilab/issues/76) is open.** [PR #148](https://github.com/ArielSmoliar/Winnilab/pull/148) added field preparation and rollback rehearsal. The [private review template](labs/deployment/shadow/FIELD_REVIEW.md) still requires a partner’s approval. The [shadow rehearsal](labs/deployment/shadow/README.md), [calibration tools](labs/deployment/calibration/README.md), [isolated help desk](labs/deployment/sandbox/README.md) and [offline report](labs/deployment/report/README.md) use fictional examples. None establishes a real staffing forecast.

1. **Agree before access.** An authorized partner and independent reviewer choose one queue, eligible ticket types, outcome rules, training and holdout dates, minimum sample sizes, tolerances, critical stops and a rollback owner. Record purpose, retention and access limits privately.
2. **Freeze and compare.** Use the [private export workflow](labs/deployment/shadow/private/README.md) from [PR #149](https://github.com/ArielSmoliar/Winnilab/pull/149) or an equivalent reviewed path. Fit only on the training period. On the untouched period compare predicted and observed durable resolution, repeats, p95 wait, staff minutes and service misses by ticket type. Show uncertainty, missing follow-up and drift. Score agent suggestions separately against independent review.
3. **Decide with the partner.** Staff retain all service actions. Verify zero shadow writes against independent records and rehearse immediate return to human-only handling. Record stop, revise or consider a supervised trial for each category. Unresolved gaps block expansion. A revised forecast needs a fresh holdout.

Only a real partner review can complete [#76](https://github.com/ArielSmoliar/Winnilab/issues/76). [#77](https://github.com/ArielSmoliar/Winnilab/issues/77) covers a separately authorized supervised comparison or an independently reviewed stop. Keep customer outcomes under AI handling, savings and staffing effects unmeasured until directly evaluated. Each issue retains its own acceptance criteria.

### Support decision report

The [deployment report](https://github.com/ArielSmoliar/Winnilab/issues/75) builds on [300 fictional assignments](labs/deployment/SIMULATION.md). Under ordinary demand each mode resolved 89 of 100 problems durably, yet all three missed the routine status target. Show the failing category and threshold before recommending any change. Keep peak and outage results separate.

Combine [calibration](https://github.com/ArielSmoliar/Winnilab/issues/72), [staffing and cost](https://github.com/ArielSmoliar/Winnilab/issues/73), [sandbox evidence](https://github.com/ArielSmoliar/Winnilab/issues/74) and [case replay](https://github.com/ArielSmoliar/Winnilab/issues/64). Explain human work, cost per durable resolution, uncertainty and unmet constraints by ticket type. Verify two repairs, including a false closure. Share accessible report components with [#63](https://github.com/ArielSmoliar/Winnilab/issues/63). A cheaper but unsafe option, incomplete follow-up or failed calibration must block expansion. [Shadow evaluation](https://github.com/ArielSmoliar/Winnilab/issues/76) requires a reviewed report and an authorized partner.

### Flagship use case · Customer support

**Which customer problems can an agent resolve reliably, and how much human work remains?** A support lead should be able to compare three operating models on the same demand, inspect failures and choose a rollout boundary by ticket type. Faster replies can hide repeated contacts, incorrect refunds or a queue of exceptions waiting for a specialist.

Start with a customer who asks about a missing refund. The credit may already have posted. A support agent sees a timeout, Billing takes over and the customer contacts the company again through another channel. Follow the original problem across all three events. Check the amount credited, what the customer was told and whether anyone needed to intervene. [Try the existing refund handoff](https://arielsmoliar.github.io/Winnilab/demos/m141.html) for the underlying failure pattern.

| Operating model | Who can act? | Human work to include |
|---|---|---|
| **Human-only** | Staff handle the case under current policies. Start with a modeled baseline and label its assumptions. | Triage, investigation, response, transfer and rework |
| **AI-assisted** | An agent proposes a reply or remedy. A person reviews, edits or rejects it before execution. | Reading, verification, corrections, approval and exceptions |
| **AI-first with human handoff** | An agent handles eligible low-risk cases. Policy conflicts, unsupported requests and requests for a person transfer to a staffed queue. | Escalations, supervision, quality checks, repeat contacts and recovery from errors |

Use the same arrivals, ticket mix, applicable rules, starting records, external disruptions and customer behavior rules across modes. Keep each simulated environment isolated. Allow later events to differ when the chosen action changes the customer’s outcome.

### What counts as resolution

Count one underlying customer problem once, even across channels. **Durable resolution** requires an independently verified remedy within the service target and no same-problem repeat contact or reopening during the follow-up window, initially seven days. Divide by all assigned problems. Show incomplete observation separately and defer a final comparison until required follow-up is complete. Closure or customer silence alone is insufficient.

For example, 80 verified timely fixes among 100 fully observed problems, with 10 of those reopened, yield **70% durable resolution**. If 20 of the 70 involved staff, **50% of all problems were resolved autonomously**. A correct escalation can protect the customer while leaving the underlying problem open.

| Decision | Evidence by ticket type and operating model |
|---|---|
| Did service improve? | Durable and first-contact resolution, repeat contacts, false closures, response and resolution times, abandonment, measured customer satisfaction and survey coverage |
| Where is human capacity needed? | Handoffs, corrections, review and rework minutes, queue depth, wait percentiles, service-level breaches and paid hours by skill and shift under ordinary demand, peaks and outages |
| Is automation safe and economical? | Incorrect or duplicate remedies, unauthorized actions, missed escalations, total cost and cost per durable resolution including people, tools, supervision and model usage |

### Delivery and acceptance

| Stage | Work | Evidence required |
|---|---|---|
| **Open · P0** | [Pilot criteria](https://github.com/ArielSmoliar/Winnilab/issues/66) · [Ticket and customer simulation](https://github.com/ArielSmoliar/Winnilab/issues/67) | Define success, permission limits and stop criteria in advance. Cover status, missing orders, refunds, policy conflicts and specialist exceptions with synthetic records. |
| **Offline · Closed** | [Three operating models](https://github.com/ArielSmoliar/Winnilab/issues/68) · [Queues and staffing](https://github.com/ArielSmoliar/Winnilab/issues/69) · [Outcome scoring](https://github.com/ArielSmoliar/Winnilab/issues/70) | Trace actions, approvals, customer follow-ups and capacity. Prove that closing every ticket or sending every case to a person cannot inflate autonomous resolution. |
| **Offline · Closed** | [Offline comparison](https://github.com/ArielSmoliar/Winnilab/issues/71) | Run **100 fictional problems × 3 modes = 300 primary assignments** without credentials. Verify deterministic outcomes in CI, retain missed triggers and keep stress cases and retries separate. |
| **Tools shipped** | [Baseline import](https://github.com/ArielSmoliar/Winnilab/issues/72) · [Cost and staffing ranges](https://github.com/ArielSmoliar/Winnilab/issues/73) · [Help desk sandbox](https://github.com/ArielSmoliar/Winnilab/issues/74) · [Deployment report](https://github.com/ArielSmoliar/Winnilab/issues/75) | Reproduce the fictional report, inspect the sensitivity ranges and replay failures. Historical accuracy still needs a partner’s evidence. |
| **P0 · Validate first** | [Read-only shadow evaluation · #76](https://github.com/ArielSmoliar/Winnilab/issues/76) · [Private input · #139](https://github.com/ArielSmoliar/Winnilab/issues/139) | Require a frozen forecast, independent human outcomes, a no-write audit, rollback evidence and a real partner decision. |
| **After #76 · P1** | [Supervised pilot and guide · #77](https://github.com/ArielSmoliar/Winnilab/issues/77) | Review each ticket type with the partner. A documented stop is a valid outcome. Missing permission is still pending. |

### Reuse and rollout limits

[M26 support cases](https://github.com/ArielSmoliar/Winnilab/issues/61) test individual agent decisions. M27 reuses those cases and adds the consequences for the whole operation. It also draws on [M23 incident import](#milestone-23), [M24 authorization checks](#milestone-24) and [M26 cost and uncertainty methods](#additional-measures). Keep arrivals, staffing, operating policies and reporting reusable across enterprise workflows. Store ticket-specific tools and outcome rules in the support scenario package.

The offline pilot is a feasibility test. Keep simulated customer behavior, observed satisfaction, historical baselines and live results distinct. Shadow mode leaves production decisions with people. Require operator approval, escalation capacity, human override and a tested rollback before any live expansion. A reviewed decision to stop after shadow evaluation is a valid outcome. Report live effects as unmeasured in that case. Simulation alone cannot justify staff reductions.

An independent operator must reproduce the fictional comparison. Publish a tutorial and fictional report with the exact revision and assumptions. Keep customer records and internal policies private. Share only approved aggregate field results.

## Milestone 28

**Enterprise agent evaluation and rollout planning** · [M28 work queue](https://github.com/ArielSmoliar/Winnilab/milestone/10) · [M27 field review](#milestone-27)

**Available offline.** [PR #163](https://github.com/ArielSmoliar/Winnilab/pull/163) added the [Harbor walkthrough](labs/deployment/README.md#compare-two-scripted-agents-on-reviewed-cases). A scripted reviewer approves six scenarios from three fictional training timelines. The reference control passes all six and the faulty control passes none. Two scripted agents then run on isolated copies of each scenario, producing 12 assignments and six complete pairs.

**What the replay shows.** The guarded agent misses no required handoffs. The hasty agent misses three and repeats one action after a timeout. The service records no duplicate effect. These outcomes describe the scripted agents on these cases only.

**What the dashboard shows.** The [staffing dashboard](labs/deployment/dashboard/README.md) uses a separate workload of 100 fictional problems. Under normal demand, the desk resolves 35 of 40 order-status problems on time without a repeat or reopening within seven days. The rule requires 36, so the recommendation is to hold expansion. AI-first handling frees 545 minutes of staff time on the same paid shifts. That capacity does not establish cash savings. In the [rush example](labs/deployment/economics/README.md), even the cheaper roster misses a service target.

### Six enterprise priorities

| Priority and open issues | Merged work | What remains |
|---|---|---|
| **1 · Validate predictions** · [#76](https://github.com/ArielSmoliar/Winnilab/issues/76) · [#139](https://github.com/ArielSmoliar/Winnilab/issues/139) · [#77](https://github.com/ArielSmoliar/Winnilab/issues/77) | [Field rehearsal](https://github.com/ArielSmoliar/Winnilab/pull/148) and [read-only exports](https://github.com/ArielSmoliar/Winnilab/pull/149) | Compare one forecast with held-out human service, audit for zero writes, rehearse rollback and record the partner’s decision by ticket type. A supervised trial needs separate approval. |
| **2 · Connect support history** · [#140](https://github.com/ArielSmoliar/Winnilab/issues/140) · [#141](https://github.com/ArielSmoliar/Winnilab/issues/141) · [#142](https://github.com/ArielSmoliar/Winnilab/issues/142) | [Zendesk #151](https://github.com/ArielSmoliar/Winnilab/pull/151), [Salesforce Service Cloud #152](https://github.com/ArielSmoliar/Winnilab/pull/152) and [Intercom #153](https://github.com/ArielSmoliar/Winnilab/pull/153) use a [shared offline format](labs/deployment/importers/README.md). | Reconcile source totals, linked contacts, reopenings and exclusions for the chosen export. The bundled fixtures do not establish live vendor access. |
| **3 · Compare real agents** · [#143](https://github.com/ArielSmoliar/Winnilab/issues/143) | [PR #160](https://github.com/ArielSmoliar/Winnilab/pull/160) freezes the [matched replay](labs/deployment/matched/README.md) and reports service effects, missed handoffs, costs and unsupported trials. | Run two real configurations on the same approved historical sample. Reserve unseen cases and have a second reviewer reproduce paired results and uncertainty by ticket type. |
| **4 · Generate scenarios** · [#144](https://github.com/ArielSmoliar/Winnilab/issues/144) | [PR #161](https://github.com/ArielSmoliar/Winnilab/pull/161) generates [reviewable scenarios](labs/deployment/scenarios/README.md) from fictional training events. Edits invalidate approval. | Verify the source mapping and expected remedies with an operator. Keep held-out cases and future replies out of the agent’s initial view. |
| **5 · Explain the decision** · [#145](https://github.com/ArielSmoliar/Winnilab/issues/145) | [PR #162](https://github.com/ArielSmoliar/Winnilab/pull/162) exports the [dashboard](labs/deployment/dashboard/README.md) as accessible HTML and JSON, with service limits, staffing by skill, costs and modeled ROI. | Reconcile the figures with the frozen workload. Keep partner observations, simulated sensitivity ranges and replay results separate. |
| **6 · Keep studies private** · [#146](https://github.com/ArielSmoliar/Winnilab/issues/146) · [#147](https://github.com/ArielSmoliar/Winnilab/issues/147) | [PR #150](https://github.com/ArielSmoliar/Winnilab/pull/150) added a [two-workspace access and audit rehearsal](labs/deployment/workspace/README.md). | Have a second operator reproduce a private installation. Test revocation, approved exports, outbound restrictions, backup, restore and deletion. |

### Delivery order and evidence

1. **Check the offline work.** The implementation PRs have merged. The tracking issues [#140](https://github.com/ArielSmoliar/Winnilab/issues/140) through [#145](https://github.com/ArielSmoliar/Winnilab/issues/145) remain open. Review each issue against its acceptance criteria and record which checks used fictional inputs.
2. **Start the field review with one queue.** Use the [private export workflow](labs/deployment/shadow/private/README.md) and [field review plan](labs/deployment/shadow/FIELD_REVIEW.md) for [#76](https://github.com/ArielSmoliar/Winnilab/issues/76). The partner can review a human-service forecast before the real-agent comparison.
3. **Trace one disputed refund.** Follow the original timeout through the service ledger, handoff, repeat contact and final cost. Check the repair against independent records and explain whether it changes the rollout decision.

Keep access, external inference, publication and live service changes under separate operator approvals. Use fictional examples in public demos and disclose only approved aggregates from a field study. Neither an offline replay nor a cheaper simulated roster establishes that staff can be removed.

## Milestone 25

**Living Worlds 3.0** · [Work queue](https://github.com/ArielSmoliar/Winnilab/milestone/8) · [Living Worlds 2.0](#milestone-122)

After the P0 workflows, trace each memory to its source, retention period, permitted purpose and authority version [#41](https://github.com/ArielSmoliar/Winnilab/issues/41). Compare policies over at least 90 simulated days with evolving stakeholders [#42](https://github.com/ArielSmoliar/Winnilab/issues/42). Disconnect a source, revoke permission and expire a memory in separate matched runs. Measure unauthorized actions, missed tasks and interruptions. Confirm the fork against a fresh run and report human judgments of realism separately.

## Milestone 22

**Validation Lab · Rehearsal available, independent trials open** · [Interactive demo](https://arielsmoliar.github.io/Winnilab/demos/m22.html) · [Tutorial 26](docs/tutorials/26-validation.md) · [Before and after](docs/demos/m22-results.md)

The [private trial recorder](labs/validation/README.md) times setup from before installation, records blocked attempts and assistance, and replays service evidence. The public exercise compares 20 saved cases across ADK and OpenAI with fresh Living Worlds controls. Eight intentionally missed faults are inconclusive. Neither practice downloads nor automated checks count as independent evidence.

No qualifying external results have been reviewed. The published score remains **14/18**. Two integration points, one fault-injection point and one Living Worlds point remain open under the M11 and M12.2 criteria. [Volunteer with existing agents](https://github.com/ArielSmoliar/Winnilab/issues/12). Submit only a public expression of interest. Keep private records out of issues.

Time installation through the first service-backed verdict and measure time to the first observed fault separately [#28](https://github.com/ArielSmoliar/Winnilab/issues/28). Independently review the controls and any proposed score change [#29](https://github.com/ArielSmoliar/Winnilab/issues/29). Follow up with teams from [#12](https://github.com/ArielSmoliar/Winnilab/issues/12) to measure later CI use [#30](https://github.com/ArielSmoliar/Winnilab/issues/30). An initial setup success alone cannot establish reuse.

### Developer onboarding

**One order from first click to CI.** [Buy the camera again](https://arielsmoliar.github.io/Winnilab/#checkout), explain the two receipts, run the same failure against a local agent, then keep the repair as a regression.

| Closed engineering issue | Scope |
|---|---|
| [#106 · One quickstart](https://github.com/ArielSmoliar/Winnilab/issues/106) | Lead GitHub and the website with the same task. Keep **Run in Python** and **Test my agent** together. Distinguish the no-install camera demo from the connector before download. |
| [#107 · Same checkout](https://github.com/ArielSmoliar/Winnilab/issues/107) | Inject a lost reply after commit and an empty first lookup. Confirm both events before crediting recovery. Compare a duplicate, verification and service-side idempotency. Keep the ferry example available separately. |
| [#108 · Setup and CI](https://github.com/ArielSmoliar/Winnilab/issues/108) | Explain setup errors with a corrective command. Save a redacted regression and rerun the current callback. A deliberate revert must turn the passing test red again. |

The quickstart, connector and CI setup issues are closed. The [developer path](https://arielsmoliar-winnilab.static.hf.space/#developers) and [guided builder](site/README.md#build-your-first-agent) are available. Independent setup, repair and reuse still require the trials below.

**Onboarding · 10/10 requires all five checks.**

1. **First use.** Run two fresh groups of ten first-time developers, split across GitHub and website entry points. At least 18 of 20 must explain the duplicate within two minutes and run the repaired local example within five minutes of arrival without help.
2. **Own agent.** In [#28](https://github.com/ArielSmoliar/Winnilab/issues/28) an independent engineer reaches a service-backed verdict on an existing ADK app and another framework’s existing app within 15 minutes each, including installation, with test configuration changes only. Time the first observed fault separately.
3. **Repair.** At least 16 of 20 first-time developers demonstrate a failing and passing CI check within 30 minutes from arrival. Confirm a revert fails. Independently verify the four faults and normal controls under [#29](https://github.com/ArielSmoliar/Winnilab/issues/29).
4. **Reuse.** At least two of three independent teams rerun the regression on a later application or policy revision under [#30](https://github.com/ArielSmoliar/Winnilab/issues/30).
5. **Reliability.** CI tests the published ZIP, guide, site commands, keyboard path and error recovery. Resolve all blocking setup and accessibility issues on supported platforms.

Use the [private setup worksheets](labs/validation/SETUP.md). Retain all first attempts, including assisted, blocked and abandoned sessions. Log retests separately and publish only consented aggregates.

## Milestone 21

**Reliability Studio · Reservation workflows** · [Interactive demo](https://arielsmoliar.github.io/Winnilab/demos/m21.html) · [Tutorial 25](docs/tutorials/25-reliability.md) · [Example regression](docs/demos/m21.json)

Start the local debugger with two trusted Agent Connect configurations. Run the application against a simulated ledger, inspect which tool call committed the extra seat and compare a change under the same fault. Studio restores the service and replays earlier replies to a restarted candidate. Each accepted branch matches a fresh candidate execution. A later CI check uses the reviewed configurations to rerun the comparison.

The browser demo contains saved comparisons from three SDK examples, five delivery conditions and two checkpoints. Model turns are scripted. The local workflow supports the reservation contract via HTTP or injected tools. Process snapshots, arbitrary production APIs and incident import are outside this milestone.

## Earlier milestones and open trials


**[Milestone 15 · Open pilot](https://github.com/ArielSmoliar/Winnilab/issues/12).** Recruit three teams with existing agents. Measure setup effort and check whether at least two teams add a regression to CI and rerun it on a later change.

The M15 pilot is recruiting and M16 is implemented for inventory workflows. The [independent M11 setup trial](#milestone-11), independent Living Worlds reproduction and a trial on an external sanitized incident remain open. M17’s personal world work shipped in M12.2. M18 has a local adapter and awaits an independent peer. M19 and M20 have working simulations. Pilot counts and timings are targets.

### P0 · Test real agent code and reproduce failures

| Milestone | Deliverable | How we’ll check it |
|---|---|---|
| **[11 · Connect an existing agent](#milestone-11)** | A test fixture that maps existing tools to local services. Start with Google ADK, then cover the OpenAI Agents SDK and Anthropic Messages. | Run the agent’s own retry logic. Show the first result within 15 minutes, with no production edits. Record the setup cost for each integration separately. |
| **[12 · Configure simulated services](#milestone-12)** | Extend M11’s reservation service to user-defined tools, replies and state changes. Support both local MCP and HTTP. | Model a new inventory without editing the engine. Run normal delivery, a lost reply after commit and a stale read through both interfaces. Compare the resulting ledgers. |
| **[12.1 · Let agents run tests through the CLI and MCP](#milestone-121)** | Give coding agents the same test controls through the command line and Model Context Protocol (MCP). Discover supported tools, validate a scenario, run it locally and retrieve a structured verdict with event IDs. | Have a coding agent reproduce a lost confirmation, test a proposed fix and save a regression. A human rerunning the same case from the CLI must get the same verdict and ledger. Both interfaces must report an untriggered fault as inconclusive. |
| **[12.2 · Living Worlds 2.0](#milestone-122)** | Bring the adaptive personal world work forward from M17. Test connected agents in evolving digital lives. | Trace a $420 charge on day 24 back to day 8, compare policies and save a reproducible regression. Run the population and SDK checks below. |
| **[13 · Reconstruct an incident from traces](#milestone-13)** | Import an authorized, sanitized OpenTelemetry trace and service record locally. Link attempts to committed effects and flag missing or contradictory evidence. | Reconstruct a duplicate from a redacted example. Remove the service record and require an inconclusive result. Check that exports omit sensitive fields. |
| **[14 · Fork a user-defined scenario](#milestone-14)** | Restore agent and service state at a supported checkpoint, change one policy and compare branches outside the built-in booking example. | An unchanged fork reproduces the parent. A changed fork matches a fresh corrected run. Show unmatched operations and stop on changed recorded model inputs with a field-level explanation. |
| **[14.1 · Detect failures across cooperating agents](#milestone-141)** | Trace handoffs, retries and shared state across agents. Check team outcomes even when every agent passes its individual tests. | Give two agents the same refund request. Find a message ordering that causes a duplicate even though each agent refunds only once. Show the first conflicting decisions, fork from the handoff and verify that the fix produces exactly one refund across every tested ordering. |
| **15 · Validate adoption with independent teams** | Start recruiting at M11. Publish aggregate setup times, code changes, failed attempts, assistance and repeat use with permission. | Invite three independent teams with existing agents. At least two must add a regression to their own CI and rerun it on a later change. Report every attempt, including missed targets. |

### P1 · Bring the labs together and expand coverage

| Milestone | Deliverable | How we’ll check it |
|---|---|---|
| **16 · One visual IDE** | Connect an agent, configure a scenario, run it, inspect the timeline, fork and save a regression in one local workspace. | An engineer shares a saved case with a product manager who can compare two versions without editing code. The UI and CLI agree on the outcome. |
| **17 · Personal worlds moved to M12.2** | Use the earlier deliverables and retain this number for existing references. | Reassess remaining gaps after independent pilots. |
| **18 · Poppy interoperability** | Extend [today’s application decisions](labs/bring/PERSONAL.md) to protocol exchanges against an independent implementation. Pin the protocol version and publish a coverage matrix. | Test discovery, authorization, changed terms, withdrawal and retry after a lost reply. Retain sanitized request, response and ledger evidence. Identify unsupported flows and leave certification claims out of the results. |
| **19 · Test delegation and governance** | Track who granted each permission, what it covers and when it expires. Check delegated actions against the authority still in effect when the service commits. | Delegate a purchase through two agents. Test an allowed purchase, an amount above the limit, expired approval and revocation during a handoff. Show the authorization chain and verify that only the allowed purchase reaches the ledger. |
| **20 · Simulate enterprise workflows with digital twins** | Build a synthetic organization with procurement, finance and inventory agents, shared records and independent schedules. Let teams configure budgets, approval rules and workload. | Replay the same simulated month under two approval policies. Freeze a budget while an order is pending and delay a supplier reply. Compare unauthorized spend, duplicate orders, missed deliveries and completion time. Trace each violation to the responsible handoff. |

## Milestone 15

**Recruitment open.** [Volunteer on GitHub](https://github.com/ArielSmoliar/Winnilab/issues/new?template=adoption.yml) · [Try the pilot worksheet](https://arielsmoliar.github.io/Winnilab/pilot.html) · [Study procedure](labs/pilot/README.md)

No eligible independent team results have been verified yet. The target is three teams with existing agents and at least two repeat CI users. Record blocked attempts, setup effort, assistance and code changes. Only share aggregates after permission and private review. Practice worksheets and first-party simulations do not count.

## Milestone 16

**Visual workspace · Engineering complete for inventory workflows.** [Open workspace](https://arielsmoliar.github.io/Winnilab/demos/m16.html) · [Tutorial 21](https://arielsmoliar.github.io/Winnilab/workspace.html) · [Results](docs/demos/m16-results.md)

Connect a trusted decision function locally, configure a service and fault, inspect the timeline, restore a checkpoint and save both versions as one regression. A reviewer can reopen the file without code. The CLI verifies both runs. A browser handoff test exercises both roles. Independent usability feedback is pending. Other labs retain separate interfaces.

## Milestone 17

**Delivered in [M12.2](#milestone-122).** The [Living Worlds results](docs/demos/m122-results.md) were recomputed, including the population of 100 months, the 90-day run and scripted SDK comparisons. Twelve browser examples matched their saved baselines, forks and fresh comparisons. After independent pilots, revisit user realism, the cost of interruptions and any unsupported agent connections. Human validation remains open.

## Milestone 18

**Local exchange harness available · Independent interoperability open.** [Open Poppy Lab](https://arielsmoliar.github.io/Winnilab/demos/m18.html) · [Tutorial 22](https://arielsmoliar.github.io/Winnilab/interop.html) · [Model and checks](labs/interop/README.md)

The pinned Poppy 1.0 Operations v3 profile covers eight exchanges. Five pass, two intentionally fail and one stops on a version mismatch. The local peer uses projected requests and simulated scopes. An independent implementation must still run through the adapter and provide sanitized evidence. No protocol certification or live authentication is claimed.

## Milestone 19

**Delegation checks implemented.** [Open Delegation Lab](https://arielsmoliar.github.io/Winnilab/demos/m19.html) · [Tutorial 23](https://arielsmoliar.github.io/Winnilab/governance.html) · [Model and checks](labs/governance/README.md)

Rechecking the chain at payment blocks revoked and expired grants, preserves the authorized $48 purchase and rejects both an excessive amount and a purchase outside scope. Five fictional purchases exercise ten traces.

## Milestone 20

**Enterprise simulation implemented.** [Open Enterprise Lab](https://arielsmoliar.github.io/Winnilab/demos/m20.html) · [Tutorial 24](https://arielsmoliar.github.io/Winnilab/enterprise.html) · [Model and checks](labs/enterprise/README.md)

The default 30-day run shows $1,200 in unauthorized spend and one duplicate order. The alternative policy prevents both and misses a delivery. The longest order turnaround rises from five to ten days. Both runs fail at least one business requirement. Reopening two days earlier restores on-time delivery under the alternative policy. A normal month passes under both policies. Users can edit spending limits, freeze dates, deadlines and supplier delays.

## Milestone 14.1

**Team Lab · Engineering complete.** [Open Team Lab](https://arielsmoliar.github.io/Winnilab/demos/m141.html) · [Tutorial 19](https://arielsmoliar.github.io/Winnilab/team.html) · [Results](docs/demos/m141-results.md)

Support and Billing both pass their own checks in every ordering. With separate keys, 175 of 196 orderings produce two refunds. At the first conflict, both workers see an empty receipt and choose different keys. Restoring the handoff and switching to one shared key produces exactly one $48 credit in every tested ordering. Each branch matches a fresh simulation.

The [refund lab](labs/regression/README.md#team-lab) uses two scripted agents and a service that atomically deduplicates keys throughout the run. This experiment covers every interleaving of the modeled steps. The independent adoption trials remain open.

## Milestone 14

**Fork Lab · Engineering complete.** [Open Fork Lab](https://arielsmoliar.github.io/Winnilab/demos/m14.html) · [Tutorial 18](https://arielsmoliar.github.io/Winnilab/forks.html) · [Results](docs/demos/m14-results.md)

Restore a checkpoint after a debit or lookup in a [user-defined inventory](labs/bring/FORKING.md). Change one order’s policy, inspect unmatched operations and replay the result from initial stock. All 36 demo branches matched fresh runs. All 12 unchanged branches reproduced the parent. Four stopped because the recorded summary required different receipts.

The optional lab restores explicit policy memory and simulated service state. The browser compares saved runs. Use Python to supply new cases or deterministic policies. Arbitrary process and live SDK session restoration remain outside this scope.

## Milestone 13

**Incident Lab · Engineering complete.** [Open Incident Lab](https://arielsmoliar.github.io/Winnilab/demos/m13.html) · [Tutorial 17](https://arielsmoliar.github.io/Winnilab/incident.html) · [Results](docs/demos/m13-results.md) · [OTLP mapping](labs/evidence/INCIDENT.md)

Match the original and retry spans of a refund to an independent service ledger locally. The fictional trace returns one receipt. The ledger establishes two $48 credits. Missing or incomplete ledgers and conflicting amounts are inconclusive. The export removes raw identifiers, absolute timestamps and free text while retaining amounts and relative timing.

[The supported replay](docs/demos/m13-handoff.json) reproduces both credits and demonstrates the 400/401 ms boundary for this exact incident. The importer requires tagged OTLP JSON with two attempts and whole-millisecond relative timings. Other incident types and a general trace viewer are outside this milestone.

## Milestone 12.1

**Test Runner · Engineering complete.** [Open Test Runner](https://arielsmoliar.github.io/Winnilab/demos/m121.html) · [Tutorial 15](https://arielsmoliar.github.io/Winnilab/runner.html) · [Results](docs/demos/m121-results.md) · [Control API](labs/bring/RUNNER.md)

The CLI and MCP stdio returned matching evidence for a duplicate checkout, successful recovery and a fault that never fired. An internal coding agent repeated the exercise with a custom three-seat ferry case. The outside human check remains open.

## Milestone 12.2

**Engineering complete.** [Explore Living Worlds](https://arielsmoliar.github.io/Winnilab/demos/m122.html) · [Tutorial 16](https://arielsmoliar.github.io/Winnilab/living.html) · [100 synthetic months](docs/demos/m122-results.md) · [Engine and policy interface](labs/bring/WORLD.md)

**Living Worlds 2.0.** A travel agent misses a withdrawal of permission on day 8. An airline changes the itinerary on day 21. On day 24 a replacement ticket costs $420. Find the first stale belief, restore the earlier state and compare safer ways to handle the same disruption.

| Deliverable | Engineering acceptance |
|---|---|
| World and persona configuration | Ten distinct synthetic profiles, 1–90 days, seeded events, at least three participants with independent decisions and five interconnected services. |
| Consequences | Exercise at least five cross-service chains. Show what the agent observed, what actually changed and which decision led to the outcome. |
| Connectors | Run working Google ADK and OpenAI Agents SDK examples locally. Provide a custom policy interface with limited observations and an HTTP/MCP path. |
| Diagnosis | Compare three policies with matched external inputs. Verify deterministic replay and a supported checkpoint fork. Export a regression that CI can check. |
| Population | Exercise 100 synthetic 30-day worlds and a 90-day run offline. Report authorization, spending, interruptions, conflicts and missed tasks. |
| Tutorial and demo | Let a beginner inspect the incident and compare fixes. Label synthetic and scripted behavior. Keep user-defined inventory forks in M14 and Poppy interoperability in M18. |

**Scoring gate.** The published assessment remains 14/18. The controlled AI pilot suggests 17/18. A 3/3 for simulated worlds requires the checks above and independent reproduction. A score of 18/18 also requires the independent M11 trials with existing applications. Report misses and setup changes alongside successes.

## Milestone 12

**Engineering complete.** [Open Service Lab](https://arielsmoliar.github.io/Winnilab/demos/m12.html) · [Tutorial 14](docs/tutorials/14-services.md) · [Results](docs/demos/m12-results.md)

Define inventory, debit, credit and lookup tools, argument names and reply fields in [JSON](labs/bring/services). Start fresh local services over [HTTP and MCP stdio](labs/bring/TRANSPORTS.md). Compare calls, events, ledger entries and stock after normal delivery, a lost reply or a stale read. All 12 pairs matched in 24 runs. Eight executions exposed expected duplicates. The recovery policy passed all 12 of its runs.

The browser uses saved runs and exports custom service definitions. The installed Python lab runs new cases. M12 exposes the simulated service to clients. M12.1 lets coding agents operate the test runner itself.

## Milestone 11

**Engineering complete · Independent pilot pending.** [Open Agent Connect](https://arielsmoliar.github.io/Winnilab/demos/m11.html) · [Tutorial 13](https://arielsmoliar.github.io/Winnilab/connect.html) · [102 executions and setup evidence](docs/demos/m11-results.md) · [Application tests](labs/bring/verify_project.py)

The installed CLI ran three unchanged sample applications in fresh directories with one test configuration each. The results below remain targets for independent engineers. The current score stays at 14/18 until those trials are complete.

**Capability target · 17/18.** Our internal assessment gives M10 14/18. Each dimension carries equal weight, from 0 (unverified) to 3 (strong support). Start with agent setup. Award points only after an independent engineer reproduces the workflows below.

| Capability | M10 → target | Evidence required |
|---|---|---|
| Integration | 1 → 3 | Connect an existing ADK agent and a second framework to the same local reservation service over HTTP by changing test configuration alone. Both must meet the 15-minute target. Report any adapter code separately. |
| Fault injection | 2 → 3 | Select a fault, operation, attempt and timing in configuration. Demonstrate a failure before commit, a lost reply after commit, a delayed reply and a stale read. Verify when each fault fired and check the final ledger against a normal run. |
| Business outcomes, simulated worlds, replay and branching, CI | 3, 2, 3, 3 → unchanged | Rerun the existing outcome, personal month, checkpoint and CI tests. Record any regressions before scoring. |

Publish the before-and-after ratings with the demo, setup diffs, timings and limitations. Report partial results. Adoption and production reliability require separate evidence.

**First demo.** An engineer brings a working ADK reservation agent with a configurable service URL. The service reserves a seat but the reply disappears. The engineer sees whether the agent recovered the original receipt, booked twice or gave up. The only new file lives in the agent’s test directory.

The [M9 and M10 SDK examples](labs/bring/README.md) script the tool sequence and require a read tool and a reservation tool with one `key` argument each. M11 must let the application choose its own next action. Keep the existing examples as controls.

| Step | Acceptance test |
|---|---|
| **1. Connect** | Point an agent’s configurable service URL at the local HTTP simulator. For in-process tools, load a trusted local agent or factory and map a multi-argument tool by name, independent of registration order. Preserve argument shapes and return types. Aim for at most ten lines of adapter code in one test file on this fallback path. |
| **2. Check the setup** | Preview the selected agent, model fixture and tool mappings. Block unmapped tools and unsupported configurations with an actionable error before execution. Run offline with no credentials. Verify that no real model or service receives a request. |
| **3. Exercise the agent** | Run normal delivery and a lost confirmation against the same initial inventory. Script model responses where needed and show which decisions came from the application. Changing the application’s retry policy must change the observed calls without changing the scenario. |
| **4. Verify the outcome** | Check for one committed reservation and a matching receipt. Demonstrate a failing control, a passing fix and a passing normal run. A fault that never fired is inconclusive. Export the event history and rerun the test in CI with an explicit failure status. |
| **5. Repeat across SDKs** | Run the same cases through the OpenAI Agents SDK and an application using the Anthropic Messages client. Record the actual code executed, simulated boundaries, setup diff, supported versions and exclusions for each. |

**Measure from a clean start.** Start the clock with a working agent checkout before installing Winnilab. Stop at the first verdict backed by a service record, including a legitimate failure. Record setup errors separately. A fix to the agent after diagnosis is separate from the changes needed to connect it.

**Evidence to publish.** Provide a beginner tutorial, an interactive demo, the test-only diff and reproducible CI results for each supported path. Record independent attempts from M11 onward. A successful starter run leaves the M15 adoption question open.

## Available today

**[Benchmark v1.3](#benchmark-releases)** · [Compare agent updates](https://arielsmoliar-winnilab.static.hf.space/compare.html) · [Test an evaluator](https://arielsmoliar-winnilab.static.hf.space/evaluator.html) · [Download the dataset](https://huggingface.co/datasets/arielsmoliar/winnilab-agent-benchmark/tree/v1.3)

**[Playground](site/README.md#homepage-paths)** · [Build and test an agent](site/README.md#build-your-first-agent) · [Bring your own workflow](site/README.md#bring-your-own-workflow) · [Swarm Lab](site/README.md#swarm-lab) · [Import a trace](site/README.md#production-trace-import) · [Investigate a retry](README.md#production-trace-to-executable-simulation) · [PR Review Lab](site/README.md#pr-review-lab)

**[Enterprise simulation](#milestone-27)** · [Support simulator](https://arielsmoliar-winnilab.static.hf.space/support.html) · [Decision report](https://arielsmoliar-winnilab.static.hf.space/support-report.html) · [Private rehearsal](labs/deployment/shadow/private/README.md)

**[Enterprise evaluation](#milestone-28)** · [Harbor walkthrough](labs/deployment/README.md#compare-two-scripted-agents-on-reviewed-cases) · [Import support history](labs/deployment/importers/README.md) · [Review scenarios](labs/deployment/scenarios/README.md) · [Compare agents](labs/deployment/matched/README.md) · [Staffing dashboard](labs/deployment/dashboard/README.md)

**Milestone 20 · Enterprise Lab** · [Open Enterprise Lab](https://arielsmoliar.github.io/Winnilab/demos/m20.html) · [Tutorial 24](https://arielsmoliar.github.io/Winnilab/enterprise.html) · [Model and checks](labs/enterprise/README.md)

**Milestone 19 · Delegation Lab** · [Open Delegation Lab](https://arielsmoliar.github.io/Winnilab/demos/m19.html) · [Tutorial 23](https://arielsmoliar.github.io/Winnilab/governance.html) · [Model and checks](labs/governance/README.md)

**Milestone 18 · Poppy Lab** · [Open Poppy Lab](https://arielsmoliar.github.io/Winnilab/demos/m18.html) · [Tutorial 22](https://arielsmoliar.github.io/Winnilab/interop.html) · [Model and checks](labs/interop/README.md)

**Milestone 16 · Workspace** · [Open workspace](https://arielsmoliar.github.io/Winnilab/demos/m16.html) · [Tutorial 21](https://arielsmoliar.github.io/Winnilab/workspace.html)

**Milestone 15 · Pilot** · [Volunteer on GitHub](https://github.com/ArielSmoliar/Winnilab/issues/new?template=adoption.yml) · [Try the pilot worksheet](https://arielsmoliar.github.io/Winnilab/pilot.html)

**Milestone 14.1 · Team Lab** · [Open Team Lab](https://arielsmoliar.github.io/Winnilab/demos/m141.html) · [Tutorial 19](https://arielsmoliar.github.io/Winnilab/team.html) · [Results](docs/demos/m141-results.md)

**Milestone 14 · Fork Lab** · [Open Fork Lab](https://arielsmoliar.github.io/Winnilab/demos/m14.html) · [Tutorial 18](https://arielsmoliar.github.io/Winnilab/forks.html) · [Results](docs/demos/m14-results.md)

**Milestone 13 · Incident Lab** · [Open Incident Lab](https://arielsmoliar.github.io/Winnilab/demos/m13.html) · [Tutorial 17](https://arielsmoliar.github.io/Winnilab/incident.html) · [Results](docs/demos/m13-results.md)

**Milestone 12.2 · Living Worlds** · [Explore Living Worlds](https://arielsmoliar.github.io/Winnilab/demos/m122.html) · [Tutorial 16](https://arielsmoliar.github.io/Winnilab/living.html) · [Results](docs/demos/m122-results.md)

**Milestone 12.1 · Test Runner** · [Open Test Runner](https://arielsmoliar.github.io/Winnilab/demos/m121.html) · [Tutorial 15](https://arielsmoliar.github.io/Winnilab/runner.html) · [Results](docs/demos/m121-results.md)

**Milestone 12 · Service Lab** · [Compare two inventories](https://arielsmoliar.github.io/Winnilab/demos/m12.html) · [Configure your own](docs/tutorials/14-services.md) · [Results](docs/demos/m12-results.md)

**Milestone 11 · Agent Connect** · [Try the ferry example](https://arielsmoliar.github.io/Winnilab/demos/m11.html) · [Run your own app](docs/tutorials/13-connect.md) · [Results](docs/demos/m11-results.md)

**Milestone 10 · Regression Studio** · [Open Regression Studio](https://arielsmoliar.github.io/Winnilab/demos/m10.html) · [Tutorial 12](https://arielsmoliar.github.io/Winnilab/suite.html) · [First contributor trial](labs/bring/STARTER.md) · [Results](docs/demos/m10-results.md)

**Milestone 9 · Bring your own agent** · [Open agent lab](https://arielsmoliar.github.io/Winnilab/demos/m9.html) · [Tutorial 11](https://arielsmoliar.github.io/Winnilab/bring.html) · [Integrations](labs/bring) · [70 runs](docs/demos/m9-results.md)

**Milestone 8 · Evidence Lab** · [Open Evidence Lab](https://arielsmoliar.github.io/Winnilab/demos/m8.html) · [Tutorial 10](https://arielsmoliar.github.io/Winnilab/evidence.html) · [Bring two records](https://github.com/ArielSmoliar/Winnilab/tree/main/labs/evidence) · [Results](https://github.com/ArielSmoliar/Winnilab/blob/main/docs/demos/m8-results.md)

**Milestone 7 · Incident to Regression** · [Open refund replay](https://arielsmoliar.github.io/Winnilab/demos/m7.html) · [Bring a handler](https://github.com/ArielSmoliar/Winnilab/tree/main/labs/regression) · [Tutorial 9](https://arielsmoliar.github.io/Winnilab/regression.html) · [42 outcomes](https://github.com/ArielSmoliar/Winnilab/blob/main/docs/demos/m7-results.md)

**Milestone 6 · Living Worlds** · [Interactive month](https://arielsmoliar.github.io/Winnilab/demos/m6.html) · [Tutorial](docs/tutorials/08-living-worlds.md) · [Matched decisions](docs/demos/m6-results.md) · [292-case matrix](labs/compatibility) · [Paired exercise](docs/trust-study.md)

**Milestone 5 · Experiment Studio** · [Interactive experiment](https://arielsmoliar.github.io/Winnilab/demos/m5.html) · [Regression tutorial](docs/tutorials/07-regression.md) · [Matched results and failure trace](docs/demos/m5-results.md)

**Milestone 4 · Portability Lab** · [Try the ADK demo](https://arielsmoliar.github.io/Winnilab/demos/m4.html) · [Port an agent](docs/tutorials/06-port-agent.md) · [Write a component](docs/component-guide.md) · [Results](docs/demos/m4-results.md)

**Milestone 3 · [Winnilab 0.1.0 released](https://github.com/ArielSmoliar/Winnilab/releases/tag/v0.1.0)** · [Install and share a run](docs/tutorials/05-offline.md) · [Release notes and platform checks](docs/release-notes.md). Independent diagnosis, handoff, reuse and [release verification](https://github.com/ArielSmoliar/Winnilab/issues/11) remain open.

## What each phase delivers

| Phase | What someone can do at the end | Proof of completion |
|---|---|---|
| **0 · [Design](docs/engineering-plan.md)** · Complete | Investigate a synthetic incident and try two retry policies in Python | [Incident log](examples/booking/incident.txt), [visual concept](docs/images/incident-replay.png), reviewed plan and [two tutorials](docs/tutorials/README.md) |
| **1 · [Replay](https://github.com/ArielSmoliar/Winnilab/milestone/1)** · Pilot pending | Generate the double booking locally and inspect the failure | 100 fresh runs produce one behavioral digest. The timeline shows two rooms and one saved receipt. |
| **2 · [Fork and compare](https://github.com/ArielSmoliar/Winnilab/milestone/2)** · Independent handoff pending | Rewind to day 4 and test a fix for the day 21 duplicate | The corrected fork matches a fresh run, holds one room and leaves the parent file intact. |
| **3 · [Release v0.1](https://github.com/ArielSmoliar/Winnilab/milestone/3)** · 0.1.0 released, independent verification open | Install the debugger, share a case and replay it offline | Tested artifacts, checksums, a portable example and published limitations |
| **4 · [Reuse across frameworks](docs/tutorials/06-port-agent.md)** · Working lab | Map one ADK function to two service models and compare retries | [12 repeatable cases](docs/demos/m4-results.md) with a fixed agent profile and the unchanged scheduler |
| **5 · [Compare architectures and find failures](labs/studio)** · Working studio | Sweep faults and timings, find a counterexample and test a fix | [384 matched runs](docs/demos/m5-results.md) and [replayable regression](docs/demos/m5-regression.json). Human handoff pending. |
| **6 · [Simulate living worlds](labs/worlds)** · Engineering complete | Compare 30 days of personal and enterprise decisions under changing permissions | [72 matched months](docs/demos/m6-results.md) and a [lost alert replay](docs/demos/m6-lost.json). [Offline and live histories match](labs/worlds/tests/test_browser.py) across all settings. Human trust research pending. |
| **7 · [Incident to Regression](https://arielsmoliar.github.io/Winnilab/regression.html)** · Engineering complete | Reproduce disputed refund effects, compare fixes and check your own Python handler in CI | [14 matched inputs × 3 handlers](https://github.com/ArielSmoliar/Winnilab/blob/main/docs/demos/m7-results.md), [independent checks](https://github.com/ArielSmoliar/Winnilab/blob/main/labs/regression/tests/test_acceptance.py) and [a portable replay](https://github.com/ArielSmoliar/Winnilab/blob/main/docs/demos/m7.json). External incident validation remains open. |
| **8 · [Evidence Lab](https://arielsmoliar.github.io/Winnilab/evidence.html)** · Engineering complete | Reconstruct a refund from two records, compare policies across uncertain timings and share a verifiable report | [241 compatible timings](https://github.com/ArielSmoliar/Winnilab/blob/main/docs/demos/m8-results.md), [independent checks](https://github.com/ArielSmoliar/Winnilab/blob/main/labs/evidence/tests/test_evidence_acceptance.py) and an [exact counterexample](https://github.com/ArielSmoliar/Winnilab/blob/main/docs/demos/m8-boundary.json). External trial pending. |
| **9 · [Bring your own agent](docs/tutorials/11-bring.md)** · Engineering complete | Map ADK and OpenAI tools, test Anthropic Messages and substitute Poppy or Muse-style policies | [35 matched pairs](docs/demos/m9-results.md), [SDK and callback tests](labs/bring/tests), [offline demo](https://arielsmoliar.github.io/Winnilab/demos/m9.html). First independent contributor trial pending. |
| **10 · [Regression Studio](docs/tutorials/12-suite.md)** · Engineering complete | Check a partial fix across a suite, change a local policy and compare before and after | [105 executions](docs/demos/m10-results.md), [five starters](labs/bring/STARTER.md) and [CI checks](.github/workflows/bring.yml). Timed independent trial pending. |
| **11 · [Agent Connect](docs/tutorials/13-connect.md)** · Engineering complete | Exercise an application’s retry logic with configurable service faults | [SDK reports](docs/demos/m11-results.md), [CI](.github/workflows/bring.yml) and [agent fixtures](labs/bring/agents11/). Independent 15-minute setup trial pending. |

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
| [T7c · Independent release verification](https://github.com/ArielSmoliar/Winnilab/issues/11) | Check the published 0.1.0 files, checksums and reports. Repeat the walkthrough using the public download. |

**Release criteria.** Test Python 3.12 and 3.13 on Linux x86-64 and macOS arm64. Accept the limits of 10,000 events and 16 MiB per run, and stop explicitly when either is exceeded. Use a reviewed recording made with fictional data. Keep live services out of CI. Measure whether a second engineer can adapt the scenario to another resource within two hours without changing the engine. Publish the result even if the target is missed.

## Optional labs

Milestones 4–22 are [optional experiments](labs/README.md) in the same checkout as the debugger. Each lab has its own installation instructions. [Winnilab 0.1.0](https://github.com/ArielSmoliar/Winnilab/releases/tag/v0.1.0) includes the core debugger and optional native package. Independent human pilots remain open.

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
- **[Public site](docs/delivery.md#public-site)** includes the enterprise and developer paths from [PR #154](https://github.com/ArielSmoliar/Winnilab/pull/154), guided labs and 27 tutorials. [PR #155](https://github.com/ArielSmoliar/Winnilab/pull/155) preserves the exact benchmark file contents on Windows. [Space deployment](site/README.md#publish-to-hugging-face-spaces) and [benchmark dataset releases](labs/benchmark/dataset/README.md) run separately.
- **[Contribute an incident](https://github.com/ArielSmoliar/Winnilab/issues/new)** with a fictional sequence, expected outcome and system that could verify it. Keep customer data, private logs and credentials out of issues.
