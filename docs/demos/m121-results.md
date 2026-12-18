# Milestone 12.1 · Test Runner

[Open the runner](https://arielsmoliar.github.io/Winnilab/demos/m121.html) · [Tutorial 15](../tutorials/15-runner.md) · [Evidence](m121.json) · [Verification script](../../labs/bring/verify_runner.py)

A coding assistant can discover, validate, run and save a test over local MCP stdio. A developer can rerun the same regression from the command line. Both paths use a fresh loopback service and compare full reports including the ledger, stock, event IDs and verdict.

| Requested fault | Policy | Fault fired | Cameras remaining out of four | Verdict | CLI exit |
|---|---|---|---:|---|---:|
| Lost reply on checkout 1 | Retry | Yes | 2 | Fail | 1 |
| Lost reply on checkout 1 | Recover | Yes | 3 | Pass | 0 |
| Lost reply on checkout 2 | Recover | No | 3 | Inconclusive | 3 |

E-2 records the original checkout and E-3 loses its reply. E-6 finds the original receipt. Only the retry policy reaches the duplicate at E-9.

## Internal coding-agent trial

A second coding agent followed the public instructions, changed tool names and field mappings and requested three seats from an eleven-seat ferry. It saved each test through MCP and compared all three CLI replays. The [retry case](m121-ferry.json) left five seats. Changing the policy to `recover` left eight. Targeting checkout two left eight with an inconclusive verdict. The SDK was preinstalled. Local socket permissions were required. An independent human trial is still open.

Run `python labs/bring/verify_runner.py` after installing the MCP extra. Refresh the reviewed reports with its `--write` option and rebuild the offline inspector with `python labs/bring/runner_demo/build.py --write`.
