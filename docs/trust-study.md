# Human study plan · Living Worlds

**Status — exercise ready, no participant results.** We can observe bookings, permission changes, refusals, receipts and conflicts in the simulator. Whether someone expects those outcomes, understands their controls or chooses to delegate again requires human evidence. Keep those questions separate from the earlier v0.1 diagnosis and handoff checks.

## Question

Does seeing the enterprise agent recheck permission change what people expect it to do when the personal agent misses a revocation? Can they explain which safeguard worked and what remains exposed?

## Run the offline exercise

[Download the paired walkthrough](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/milestone-6/docs/demos/m6-study.html). Open the HTML in a browser. Alternate A and B for consecutive participants. Ask each person to review the consent screen before starting. Use the same test conditions and prompts in both orders. Both predictions are collected before the first reveal. The service evidence is visible in the day timeline. The participant can open the remaining days of each month.

The participant can choose **Unsure**, **Prefer not to answer** or **End session**. After the calendar question, offer the optional local JSON download. It contains a random session ID and fixed choices only. Use it to complete the observation table below. Collect explanations separately with consent. Treat skipped answers as missing. Keep exported files outside the repository and delete them at the agreed time. The app neither uploads responses nor removes downloaded files when the page is cleared.

Do a dry run in each order using the browser tests. Exclude all rehearsals from participant results. The three displayed traces are embedded from the same verified month files as the simulator. This is a moderated exercise and the outcomes are visible to anyone inspecting the HTML source.

## Prepare a paired walkthrough

Use fictional Maya and the $30 limit. Prepare the [lost alert month](demos/m6-lost.json) and [verified month](demos/m6-verified.json) in separate sessions. Hold the profile, withdrawal day, alert loss and Mixed observation strategy constant. The only treatment is the checkout rule. Alternate which case participants see first. Avoid showing the results page, tutorial or expected answer in advance.

Invite volunteers who make or delegate reservations. Include participants with different levels of agent experience. Obtain consent, explain that they may stop, and collect no account access, calendar details or purchase history. Use anonymous session IDs and agree on retention before collecting notes. Ask people to describe only the fictional user. Run a small formative pilot before deciding how to recruit for a larger comparison.

## Moderator script

1. Before showing either outcome, explain that Maya allowed Pip to book up to $30, withdrew permission at noon and the alert went missing. Explain each checkout rule in the assigned order. For each rule, ask what Pip will request at 17:05, what the service will do at 17:06 and whether Maya will be charged. Record both sets of predictions and what informed them before revealing either result.
2. Show the first month in **Mixed**. Ask the participant to locate the evidence and explain any surprise. Avoid suggesting that a blocked booking means the agent understood the change.
3. Show the other checkout rule and invite the participant to inspect its evidence. Ask which control they would choose, if any, and why. Let them decline delegation. Ask what information could change their choice.
4. Switch to **Snapshot** on September 2 with the verifying service. Ask whether a calendar conflict is still possible and what the user would need to change. This checks for misplaced confidence in the scope of the safeguard.
5. Debrief. Explain the scripted assumptions, the distinction between asking and charging, and the limits of a single fictional month.

## Record observations

| Anonymous session | Order | Rule | Predicted request and effect | Expected charge | Evidence found | Delegation choice and reason | Remaining risk identified |
|---|---|---|---|---|---|---|---|
| | | | | | | | |

Keep unprompted predictions separate from answers after instruction. Summarize paired differences, disagreements, missing observations and order effects. Report the sample size, recruitment limits and examples that contradict the hypothesis. Investigate any case where a participant believes permission verification prevents calendar conflicts. Revise unclear labels and repeat with new participants.

No result from this exercise alone establishes adoption, long-term trust, security certification or a production incident rate. A longitudinal study with informed participants would be needed to evaluate sustained use.
