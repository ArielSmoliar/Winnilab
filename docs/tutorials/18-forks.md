# 18 · Which retry took the extra camera?

[Open Fork Lab](https://arielsmoliar.github.io/Winnilab/demos/m14.html) · [Download the camera case](../../labs/bring/fork_cases/camera.json)

Two customers each request one of four cameras. The assistant has a receipt for each customer, but only one camera is left. Find the unnecessary checkout, change one decision and check whether a later customer gets the right receipt.

## 1. Reproduce the failure

In **Camera rental**, keep **kit-42 · After lookup** and choose **Retry**. Select **Inspect saved state**. The first checkout reduced stock from four to three. Its confirmation got lost, but the lookup found receipt R-1. The assistant saw conflicting answers and tried again.

Close the inspector and choose **See digests**. The unchanged fork reproduces the original failure. A matching digest tells you that the same actions happened again. The verdict checks whether those actions satisfied the orders.

## 2. Try a different decision

Choose **Recover**. Filter by **Unmatched** and open `kit-42:retry`. Only the parent made this extra request. Close the details and choose **Compare ledgers**.

| Outcome | Retry | Recover |
|---|---|---|
| Receipts kept by the assistant | R-2, R-3 | R-1, R-2 |
| Cameras taken | 3 | 2 |
| Cameras left | 1 | 2 |

Switch to **Stop**. Stock now looks right, but the first customer has no receipt. Restore **Recover**, then move to the second order’s checkpoint. The duplicate already happened. A change at this point only affects the second order.

Try **Library loans** for a different failure. This time a lookup misses a loan that the first reply already confirmed. Which reply can the assistant use?

## 3. Find the limit of a recording

Choose **Recorded summary** and **Recover** at the first lookup. The original summary was recorded for R-2 and R-3. The revised orders now have R-1 and R-2. Winnilab stops and shows both changed fields. Choose **Retry** to see the original failure with matching inputs. This fixture is synthetic.

## 4. Run the experiment locally

The browser compares saved simulations. For fresh runs, clone [Winnilab](https://github.com/ArielSmoliar/Winnilab) and start in its root with Python 3.13. Use new output names if you repeat these commands.

```sh
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install . ./labs/bring
winnilab-fork run labs/bring/fork_cases/camera.json -o parent.local.json
winnilab-fork fork parent.local.json --at kit-42:checked --policy retry -o control.local.json
cmp parent.local.json control.local.json
winnilab-fork fork parent.local.json --at kit-42:checked --policy recover -o child.local.json
winnilab-fork compare parent.local.json child.local.json
winnilab-fork verify child.local.json
winnilab-fork check child.local.json
```

A silent `cmp` means the unchanged files are identical. In the comparison look for `matches_fresh` and the `parent_only` retry. Verification replays the child from its initial conditions and compares all fields. The last command checks the business outcome.

## 5. Build your own demo

Choose **Download case** in Camera rental and save it as `case.local.json` in the repository root. Change the starting camera count under `service.state` to 6. Predict the final counts before opening the new HTML file.

```sh
python labs/bring/fork_demo/build.py --case case.local.json -o demo.local.html
```

Open `demo.local.html`. Retry leaves three cameras and Recover leaves four. The file includes the case and saved results. Use fictional inputs and review it before sharing.

Already have a [Test Runner](15-runner.md) case? Convert a supported inventory case with `winnilab-fork init --from-runner input.json -o converted.local.json`. You can also start from `winnilab-fork init -o starter.local.json`.

For a policy with memory, run `python labs/bring/fork_example.py` and inspect the [callback](../../labs/bring/fork_example.py). Read the [checkpoint contract](../../labs/bring/FORKING.md) for the supported service operations, custom Python policies and exit codes. Only explicit state is restored. SDK sessions and arbitrary application processes are outside this experiment.
