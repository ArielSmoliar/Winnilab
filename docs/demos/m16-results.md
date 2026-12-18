# Milestone 16 · Visual workspace

[Open workspace](https://arielsmoliar.github.io/Winnilab/demos/m16.html) · [Walkthrough](../tutorials/21-workspace.md) · [Example file](m16.json)

Two inventories, three first-order policies and three delivery settings give 18 original runs. Four decision checkpoints and three replacement policies per run give 216 forks. Each comparison was verified against a fresh run. The original camera order failed with three debits and one camera left. The recovered branch passed with two debits and two cameras left.

The [handoff test](../../labs/bring/verify_workspace_ui.py) runs a trusted Python policy against a six-camera inventory. It downloads the comparison, rejects altered alignment, opens the file in another offline browser session and checks its read-only state. It also exports camera and library regressions and verifies their agreement with Python. A custom file’s checksums help detect corruption. The local CLI needs the original callback to reproduce its behavior. Only the local engine runs new Python policies.

The [workflow](../../.github/workflows/workspace.yml) tests an installed package and byte-compares CLI output with the example file. The test simulates two roles. Independent adoption and human usability trials remain open.
