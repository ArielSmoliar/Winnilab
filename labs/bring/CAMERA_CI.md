# Catch a duplicate purchase in CI

Start in the folder containing `shopper.py` and the `Winnilab` checkout from the [shopping guide](SHOPPING.md). Use its activated Python 3.13 environment. If you already saved the failing `retry.json`, skip the second command. Otherwise expect exit 1 on that line and continue in the same terminal.

```sh
winnilab-camera doctor shopper:verify
winnilab-connect camera shopper:retry --report retry.json
winnilab-camera export retry.json --out camera-case.json
winnilab-camera check shopper:verify --case camera-case.json
```

Expect one purchase and R-1 on **both** lines of the check. The first store loses a reply and gives an empty lookup. The second delivers the reply immediately. Each starts with four cameras. The check reads the fresh ledger and the callback's observed receipt.

## Prove the test can fail

At the bottom of `shopper.py`, add `run = retry`. Run the following command after each edit, keeping the same function name and case file.

```sh
winnilab-camera check shopper:run --case camera-case.json
```

| Last line of shopper.py | Lost reply | Normal delivery | Exit |
|---|---|---|---|
| `run = retry` | Two purchases, R-2 | One purchase, R-1 | 1 |
| `run = verify` | One purchase, R-1 | One purchase, R-1 | 0 |
| Revert to `run = retry` | Two purchases, R-2 | One purchase, R-1 | 1 |

Restore `run = verify`. Commit the reviewed `camera-case.json` and your trusted callback. Keep the original local report private. On a later application or policy revision, rerun the same check **without exporting again**. A saved PASS describes an earlier run. The [installed example in CI](verify_camera_ci.py) exercises all three revisions and both blocking error states.

| Exit | Meaning | Next step |
|---|---|---|
| 0 | Both checks pass | Keep the fixture for the next change. |
| 1 | Purchase count, remaining stock or confirmation differs | Compare the two receipts. Check the order again before a second write. |
| 2 | Invalid setup, callback error or incompatible evidence | Run the doctor below and restore the reviewed file. |
| 3 | The agent missed the checkpoint | Check for a checkout followed by a lookup after the timeout. An untested recovery blocks CI. |

Only exit 0 passes CI. The separate ZIP demo `camera.py` exits 0 when it reproduces its planted FAIL and two PASS examples. It exercises built-in decisions. Use `winnilab-camera check` to exercise your current code.

## Diagnose setup

```sh
winnilab-camera doctor shopper:run --case camera-case.json
```

Check the interpreter, packages, folder, fixture and tool signature. Omit `--case` before export. If the command is missing, run `python3.13 -I Winnilab/labs/bring/bring/camera_ci.py doctor shopper:verify` from the same folder or repeat the [installation](SHOPPING.md#start-outside-the-checkout). For a project requiring a local SDK, add `--extra adk`, `openai`, `anthropic` or `mcp` to check that dependency. The example needs none.

The doctor imports your trusted module to check the signature without calling the agent. Imports can execute code. Use reviewed offline code in an isolated job with no secrets. The connector supplies fictional tools and restricts common network paths. It cannot sandbox arbitrary Python. Never point it at real customer operations.

Export replays the duplicate report and creates a versioned public scenario containing the task, checkpoint, expected service effects and failure. It omits callback names, paths, transcripts and credentials. Only the known scenario is accepted. Commands and callbacks come from your invocation. Export refuses to overwrite files. Choose new names for a fresh experiment.

## GitHub Actions

In your project, save this as `.github/workflows/camera.yml` with `shopper.py` and `camera-case.json` at the project root. The second checkout pins Winnilab to the reviewed implementation. Review any dependency update separately. If you use another module, replace `shopper:run` with your own trusted entry point. Run this workflow on trusted code without provider credentials.

```yaml
name: Camera regression
on: [push, pull_request]
permissions:
  contents: read
jobs:
  camera:
    runs-on: ubuntu-24.04
    timeout-minutes: 5
    steps:
      - uses: actions/checkout@de0fac2e4500dabe0009e67214ff5f5447ce83dd
        with:
          persist-credentials: false
      - uses: actions/checkout@de0fac2e4500dabe0009e67214ff5f5447ce83dd
        with:
          repository: ArielSmoliar/Winnilab
          ref: 247f1772a4e4a5a03a7674f8c6ef4de2d8016519
          path: Winnilab
          persist-credentials: false
      - uses: actions/setup-python@a309ff8b426b58ec0e2a45f0f869d46889d02405
        with:
          python-version: "3.13"
      - run: python -m pip install ./Winnilab ./Winnilab/labs/bring
      - run: winnilab-camera check shopper:run --case camera-case.json
```
