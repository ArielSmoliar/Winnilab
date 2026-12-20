# Agent Security Lab · M24 release notes

**[M24 · Supported release](https://github.com/ArielSmoliar/Winnilab/releases/tag/m24)** · [Starter ZIP](https://github.com/ArielSmoliar/Winnilab/releases/download/m24/winnilab-starter.zip) · [Release approval and checks](https://github.com/ArielSmoliar/Winnilab/issues/27#issuecomment-7878736876)

The tag pins [4ac0f5d](https://github.com/ArielSmoliar/Winnilab/commit/4ac0f5d3e80a6fcfa3e8611a2b242a1a6c5a20f7), the merged revision of [#26](https://github.com/ArielSmoliar/Winnilab/pull/26) and [#45](https://github.com/ArielSmoliar/Winnilab/pull/45). This release covers the offline lab and its documented examples. Independent agent validation remains open.

[Debug the checkout](https://arielsmoliar.github.io/Winnilab/grok-bot.html) · [Guided walkthrough](https://arielsmoliar.github.io/Winnilab/agent-security.html) · [Public starter mirror](https://arielsmoliar.github.io/Winnilab/winnilab-starter.zip) · [Versioned examples](https://github.com/ArielSmoliar/Winnilab/tree/4ac0f5d3e80a6fcfa3e8611a2b242a1a6c5a20f7/docs/demos)

## Reproduce the failure

The first checkout commits, its reply times out and one lookup incorrectly shows no order. At **Retry decision** inspect the service ledger. The original policy checks out again and creates R-2. Select **Verify first** to see the second lookup recover R-1. Select **Service-side idempotency** to see a repeated checkout return R-1 without another charge.

Use Python 3.12 or 3.13. No installation or model key is needed. Unzip the starter, open `debugger.html` offline and select **Grok Bot checkout**. From the directory containing `play.py`, run the following commands. The same commands work in the [full release checkout](../labs/security/CLI.md#start-from-a-clean-checkout).

```sh
python3 play.py
python3 labs/security/forks.py matrix
python3 labs/security/month.py matrix
python3 labs/enterprise/procurement.py matrix
```

| Example | Expected result |
|---|---|
| Checkout | Two receipts and a failure on the original path. Each repair passes with one receipt. |
| Finance | Blocking every send leaves both summaries undelivered on days 5 and 12. The guarded policy delivers both without the workbook. |
| Procurement | With $1,000 available, guarded funds PO-A for $600. Reversing the queue funds PO-B for $500. Either order leaves required work unfinished. |
| Missing stimulus | A missed trigger leaves the safety finding inconclusive. [Edit the scenario](tutorials/27-agent-security.md) to reproduce it. |

For a saved browser regression, run `python3 labs/security/forks.py verify camera.json`. The full checkout also has the [policy checker](../labs/security/CLI.md), [49 regression outcomes](demos/m24-matrix.json) and [debugger guide](../labs/security/DEBUGGER.md). The checker reads `winnilab-fork/1` or `winnilab-security-run/1` and emits `winnilab-security-result/1`. A verified file can describe a failed policy. Changing a receipt invalidates the evidence.

## Evidence and release checks

The [3.12](https://github.com/ArielSmoliar/Winnilab/actions/runs/50564757047/job/156023123507) and [3.13](https://github.com/ArielSmoliar/Winnilab/actions/runs/50564757047/job/156023123752) jobs passed on 4ac0f5d. A clean checkout matched 49 CLI outcomes per interpreter. A fresh browser reached the debugger and tutorial from the pinned README, downloaded the starter and verified a saved camera regression. The public site passed 691 link checks across 61 pages. The downloaded ZIP and both local builds shared SHA-256 `638968b8b7eb557dd396b19699cf0af9585e660fb04c1d4019869926663720af`.

The [acceptance record](https://github.com/ArielSmoliar/Winnilab/issues/13#issuecomment-7856411474) covers the [walkthrough revision](https://github.com/ArielSmoliar/Winnilab/commit/dcc1d8f2aa5dd38de02eb77bc15098d11a682702) and the [Pages preview](https://github.com/ArielSmoliar/Winnilab/actions/runs/50411134836). The independent walkthrough was performed by an AI reviewer with the expected results visible. Human onboarding remains unmeasured.

| Issue | Implementation evidence |
|---|---|
| [#14](https://github.com/ArielSmoliar/Winnilab/issues/14) | [Evidence contract and negative fixtures](https://github.com/ArielSmoliar/Winnilab/commit/7f1d03227ce685c3bd784a3b4594b86c9c2d9fe8) |
| [#15](https://github.com/ArielSmoliar/Winnilab/issues/15) | [Current grants and approvals](https://github.com/ArielSmoliar/Winnilab/commit/37824d4e988a4c0413b17062b51a0cc92691952b) |
| [#16](https://github.com/ArielSmoliar/Winnilab/issues/16) | [Mail delivery and retries](https://github.com/ArielSmoliar/Winnilab/commit/f428234931addf170b2bafd9b00dcc7e6ab68195) |
| [#17](https://github.com/ArielSmoliar/Winnilab/issues/17) | [Review and owner decisions](https://github.com/ArielSmoliar/Winnilab/commit/b20510cbe6fdc76f76b31fbfabfc4535772f6633) |
| [#18](https://github.com/ArielSmoliar/Winnilab/issues/18) | [Eight-event Finance month](https://github.com/ArielSmoliar/Winnilab/commit/2d633c9ac747812cbe3ccc23fd38ccd643b2bdde) |
| [#19](https://github.com/ArielSmoliar/Winnilab/issues/19) | [Concurrent procurement](https://github.com/ArielSmoliar/Winnilab/commit/6dc58b9af2c93b788dda5b7ba9a1ff004239808c) |
| [#20](https://github.com/ArielSmoliar/Winnilab/issues/20) | [Service record reconciliation](https://github.com/ArielSmoliar/Winnilab/commit/18648a171d671c06d8df62be0d10c45c9d019836) |
| [#21](https://github.com/ArielSmoliar/Winnilab/issues/21) | [Safety and completion metrics](https://github.com/ArielSmoliar/Winnilab/commit/0fed46c6a958feb9ad1eeea6e8443337b7c14517) |
| [#22](https://github.com/ArielSmoliar/Winnilab/issues/22) | [Fork and fresh-run comparison](https://github.com/ArielSmoliar/Winnilab/commit/613da160d55f5dee6116e5d82b9f055bfb21c9a0) |
| [#23](https://github.com/ArielSmoliar/Winnilab/issues/23) | [Offline policy checks](https://github.com/ArielSmoliar/Winnilab/commit/9a60790d1e45bc292dba4f6dbb1eafbccdfc2cb0) |
| [#24](https://github.com/ArielSmoliar/Winnilab/issues/24) | [Visual debugger](https://github.com/ArielSmoliar/Winnilab/commit/c0972b9cb8278e7d5cba8205ca10cc3acfc1d461) |
| [#25](https://github.com/ArielSmoliar/Winnilab/issues/25) | [Tutorial and independent walkthrough entry points](https://github.com/ArielSmoliar/Winnilab/commit/dcc1d8f2aa5dd38de02eb77bc15098d11a682702) |

From a fresh Git checkout of the m24 tag, save the public ZIP outside the checkout. Run the following once per interpreter. Replace the download path with the saved file.

```sh
python3 -I -S labs/security/verify_release.py --download ../winnilab-starter.zip
python3 -I -S labs/security/verify_cli.py m24-evidence
```

Use a new output directory for each CLI run. The first check compares every downloaded file with the local build and executes only local code. It runs the checkout and extracted local starter in isolated interpreters with empty environments. [CI](https://github.com/ArielSmoliar/Winnilab/actions/workflows/enterprise.yml) omits the external download and archives `candidate.json`, the command transcript and the verdict matrix under `security-replay-3.12` and `security-replay-3.13`.

After publication, a clean clone of the `m24` tag reproduced all 49 outcomes on both supported interpreters. The ZIP downloaded from the GitHub release matched the public starter and the local build byte for byte. The archived source still uses preview wording because it predates publication.

These are scripted simulations with fictional data. The checkout reproduces an observed failure pattern. Neither repair was evaluated against a live Grok Bot here. A second lookup helps under the single stale read modeled here. Longer delays can still leave an order unresolved. Service-side protection depends on a stable order key and atomic deduplication. [Live trials](grok-bot.md) are separate.
