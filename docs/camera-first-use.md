# First-use study · Camera

Give participants only this task and their assigned starting link. Ask permission before timing. Keep one private row per attempt outside the checkout. No recordings, contact details, keys, or application logs are needed.

> Someone asked an agent to order one camera. The store did not reply. Use Winnilab to investigate what happened. Explain your finding in your own words, then reproduce the case locally and show a change that works. If you can, make a test that catches the problem if the change is undone. Tell us when you get stuck or want to stop.

## Facilitator notes

Use two fresh groups of ten developers. In each group start five at [GitHub](https://github.com/ArielSmoliar/Winnilab) and five at the [website](https://arielsmoliar.github.io/Winnilab/). Start one clock on arrival before installation. Record first explanations before offering help. Leave missed steps blank and note why. Use an opaque attempt number for retests and retain the original row.

```csv
attempt,group,entry,revision,os,python,explanation_seconds,local_repair_seconds,own_callback_seconds,first_ci_verdict_seconds,first_ci_exit,ci_failure_seconds,ci_repair_seconds,ci_revert_seconds,ci_revert_exit,first_blocker,help_at_seconds,help_given,stopped_at_seconds,retest_of
```

Count participants who independently explain the duplicate by 120 seconds **and** run the repaired example by 300 seconds. Target 18 of all 20 original starts. Keep assisted, blocked and abandoned attempts in that denominator. Report counts by entry route. Share only consented aggregates.

Keep the arrival clock running through the first check against current code. Record the first exit even if setup fails. For each stage note help given and its time. Count unassisted developers with both a failing duplicate and a passing repair within 1,800 seconds. Target 16 of all 20 starts. Verify the same case fails on revert and report that count separately. A ZIP demonstration or stored verdict cannot qualify.

For [later reuse](https://github.com/ArielSmoliar/Winnilab/issues/30), keep a separate private record per independent team. Use a team code, original revision, later application or policy revision, unchanged fixture reference, rerun date, outcome and help requested. Target two of three teams. A same-session revert does not qualify.

Measure real application setup and later reuse separately under [independent validation](../labs/validation/SETUP.md) and [team adoption](../labs/pilot/README.md). Never count an automated check as a participant.
