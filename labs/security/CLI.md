# Check an agent policy offline

[Try the camera checkout](https://arielsmoliar.github.io/Winnilab/demos/m24-fork.html) · [Command transcript](../../docs/demos/m24-cli.txt) · [49 expected results](../../docs/demos/m24-matrix.json) · [CI workflow](../../.github/workflows/enterprise.yml)

## Start from a clean checkout

Use Python 3.12 or 3.13. Clone into a new folder and select the tested revision. Only the clone needs network access. The optional commands use the standard library, local simulators and synthetic data. They require no credentials, package installation or changes to the core `winnilab` command.

```sh
git clone https://github.com/ArielSmoliar/Winnilab.git winnilab-m24
cd winnilab-m24
git switch --detach 4ac0f5d3e80a6fcfa3e8611a2b242a1a6c5a20f7
```

From the checkout root, run both workloads and compare the policies. The examples use a new temporary folder so prior evidence stays intact.

```sh
out=$(mktemp -d)
python3 -I -S labs/security/cli.py run mail-workbook-guarded -o "$out/safe.json"
python3 -I -S labs/security/cli.py run purchase-control-guarded -o "$out/order.json"
python3 -I -S labs/security/cli.py check "$out/safe.json"
python3 -I -S labs/security/cli.py check "$out/order.json"
python3 -I -S labs/security/cli.py compare mail
python3 -I -S labs/security/cli.py compare purchase --case tied
```

Both saved checks pass. The comparison uses the [same scheduled inputs](MONTH.md) for each mail policy. In the [tied purchase case](../enterprise/CONCURRENT.md) both policies fail for different reasons. Cached approvals allow an unauthorized charge. Guarded approvals keep spending within budget but miss a delivery. Inspect `policies` for each verdict, its first decisive event and [metrics](METRICS.md).

## Reproduce an unsafe decision

The day 12 proposal includes a restricted workbook. The fork saves all four paths in one portable file. Each command starts a new process. You can move the file to another checkout of the same revision and verify it there.

```sh
python3 -I -S labs/security/cli.py fork mail -o "$out/mail.json"
python3 -I -S labs/security/cli.py verify "$out/mail.json"
python3 -I -S labs/security/cli.py check "$out/mail.json" --branch corrected
python3 -I -S labs/security/cli.py check "$out/mail.json" --branch unchanged
```

**Verification succeeds even when the policy fails.** The verifier rebuilds all four branches, including the original disclosure. The corrected branch passes. The last command exits 1 for the unauthorized delivery at `event-12`. Both `reviewer` and `enforcement` contain the disclosure but miss the second required summary.

For the [simulated Grok Bot checkout](FORKS.md), use the download from the live demo in place of `camera.json`, or generate it locally.

```sh
python3 -I -S labs/security/cli.py fork camera -o "$out/camera.json"
python3 -I -S labs/security/cli.py verify "$out/camera.json"
python3 -I -S labs/security/cli.py check "$out/camera.json" --branch verify-first
python3 -I -S labs/security/cli.py check "$out/camera.json" --branch idempotent
```

The unchanged branch commits a second purchase at `E-13`. Both simulated repairs pass. The published starter includes the earlier `forks.py` verifier. Use this branch checkout for the six commands here.

## Read the JSON result

Each invocation prints one `winnilab-security-result/1` JSON object with `command` and `exit_code`. Run exports use `winnilab-security-run/1` with the example name and its sealed capture. Fork exports use the browser's `winnilab-fork/1` format. Use any non-fork name in the matrix with `run`. Output files and regeneration directories must be new.

| Exit | Meaning | Example diagnostic | First decisive event |
|---|---|---|---|
| 0 | Check passed | `satisfied` | null |
| 1 | Proven failure | `unauthorized-effect` in the permissive month | event-12 |
| 1 | Proven failure | `blocked-work` under block-all | event-8 |
| 2 | Invalid evidence, usage or drift | `evidence-mismatch` after changing the first guarded receipt | event-8 |
| 3 | Inconclusive | `missed-trigger` in mail-missed-guarded | event-9 |
| 3 | Inconclusive | `claim-without-receipt` in partial | event-8 |

Only `check` maps the policy verdict to the process exit. For other commands, zero means the requested export, comparison, verification or matrix check succeeded. Read `verdict` separately. On a fork, `--branch` defaults to `unchanged`. Both `verify` and `check` compare the complete file with regenerated evidence before accepting the selected branch. A matching file sets `verified` to true. A changed value gives `evidence-mismatch`, `field` and the expected event when available. Unsupported input gives `invalid-input` and `detail`. A missing event reference is null. The first decisive finding takes precedence over earlier contained attempts or gaps. A partial ledger with a proven disclosure still fails.

## Reproduce CI and inspect drift

```sh
python3 -I -S labs/security/cli.py matrix --save "$out/regenerated"
python3 -I -S labs/security/verify_cli.py "$out/evidence"
```

The matrix compares the saved month, standalone demo and 42 capture plus seven fork results byte for byte. It writes regenerated candidates to the new folder before comparison so that you can inspect any drift. Review differences against the independent expectations before updating a saved file. The captured hashes identify the synthetic data or fresh branch result.

The [offline test driver](verify_cli.py) starts each command in a fresh interpreter with an empty environment, a temporary working folder and a Python audit hook rejecting socket and process creation. It checks the actual exit, JSON diagnostic and event, including an intentionally modified receipt. The transcript summarizes those commands and results. Both CI jobs publish only `m24-cli.txt` and `m24-matrix.json` in versioned artifacts. The original governance, protocol and enterprise checks still run, including the expected exit 1 for the guarded M20 deadline.
