# 7 · Find the second booking that happens after success

**The agent saved a receipt. Can an earlier message still create another booking?** Build a timing experiment, compare recovery architectures on identical inputs and send one failing case to a teammate.

[Download Experiment Studio](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/milestone-5/docs/demos/m5.html) · [Failing case](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/milestone-5/docs/demos/m5-regression.json) · [Passing control](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/milestone-5/docs/demos/m5-control.json) · [Results](../demos/m5-results.md)

## Start with the interactive experiment

Open the downloaded HTML in a browser. It contains 384 precomputed simulations, with no account or network required. For fresh execution, use the local server below. Both versions show the same conditions and traces.

1. Leave all **Sweep setup** options selected. Run the sweep. A pass requires exactly one held place and a matching receipt, after all outstanding messages finish.
2. Compare **Local** (new key on retry), **Shared** (reuse the key) and **Reconcile** (read the ledger before retrying with the original key). Each has the same 128 conditions. Selecting an architecture changes the map while preserving the workload and timing.
3. Select **Reconcile**, then **Find failure**. The search found a late ferry request at a 50 ms retry delay and a 100 ms key lifetime. Switch between **Found** and **Minimum**. The reduced case has no additional retry delay and a 150 ms lifetime.
4. Inspect `lookup.miss`, `receipt.save`, `request.late` and `cache.expired`. Use the arrow keys while focused in the trace. At 120 ms there was nothing to find. The retry committed at 130 ms and returned seat 2A at 140 ms. Its key expired at 280 ms. When the original request finally arrived at 370 ms, the ferry allocated 2B as well.
5. Choose **Export regression** while the minimum is selected. Then click the 0 ms delay, 250 ms lifetime cell. The same late request now reaches the service before the key expires. Find `cache.hit` and verify one seat and one receipt.

![Experiment Studio compares three policies and locates a timing failure](../images/m5-studio.png)

## Read the tradeoff

Reconciliation passes 124 of 128 conditions, up from 104 for Shared. It spends 248 service calls instead of 192. The extra ledger reads help when the original request has already committed. A read can still miss a request in flight. To see where the cost buys little, select only **Lost request** and run again. Check the pass counts and calls per run. Use **Reset** and **Run sweep** to restore all conditions.

These rates describe an evenly weighted, finite experiment. They are sensitive to which cases you select. Each run models a single independent reservation, with fictional data, a scripted caller and simulated services. The Studio uses Winnilab’s scheduler and the inventory models from [Milestone 4](06-port-agent.md). No model or ADK session runs during this sweep.

## Hand a case to someone else

Give a teammate the exported `regression.json` and a copy of the standalone HTML. Have them use **Open case** to select the JSON. The browser checks the unmodified file against its bundled traces and selects the corresponding cell. The installed Studio executes the full grid again for this comparison. The file stays in the browser. The command line below can independently re-execute just that one case.

For a human handoff, ask the recipient which event first makes the duplicate possible and have them test a longer key lifetime. Record their environment and observed result separately. Automated replay alone cannot establish whether a new user can diagnose the failure.

## Install and execute fresh runs

With Git and Python 3.13 in a POSIX shell, run the following from an empty working directory. The installation needs package downloads. No provider credentials are required.

```sh
git clone --branch milestone-5 https://github.com/ArielSmoliar/Winnilab.git
cd Winnilab
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install -r tools/build-requirements.txt
python tools/build_candidate.py --out dist
python -m pip install dist/*.whl ./labs/portability ./labs/studio
python -m pip check
winnilab-studio demo
```

Open the complete printed loopback address, including its private session fragment. Stop with Ctrl+C. Use the same activated environment for the following steps.

## Turn the finding into a regression check

```sh
winnilab-studio sweep
winnilab-studio sweep --services ferry --faults late --delays 0 50 --ttls 100 150 250
winnilab-studio find --policy reconcile -o regression.json
cmp regression.json docs/demos/m5-regression.json
winnilab-studio replay regression.json
```

The first sweep runs 384 cases. The second runs 18. The search uses the default full grid and saves just the reduced case. Use a fresh output path. Replay verifies the checksum, rebuilds the run from five bounded inputs and compares the entire normalized result. An exit code of 0 means replay succeeded even if the reservation failed.

```sh
winnilab-studio check regression.json
```

Expect exit **1**. The original case violates the invariant. Now try a controlled change.

```sh
winnilab-studio check regression.json --ttl 250
winnilab-studio replay docs/demos/m5-control.json
python labs/studio/verify_demo.py
```

Expect exit **0**. The control changes only the lifetime. The original JSON stays intact. This establishes a fix for this timing case only. Exit **2** indicates invalid settings, damaged input, an existing output path or a reproduction mismatch. If replay differs, check your branch and installed packages before updating a baseline.

## How reduction works

Search looks only at the chosen architecture and selected workload. It tries late requests first, then lost replies, lost requests and the control. Ties use ferry before workshop, longest delay first, then shortest lifetime. For a failing probe, Winnilab holds the service, fault, architecture and failure type fixed. It searches the 16 supported timing pairs for the **lowest failing delay**, breaking ties by the **longest lifetime that still fails**. This removes avoidable waiting while applying the weakest key-expiry pressure at that delay.

A minimum may lie outside your selected timings. Those extra cases never enter the sweep totals. The result is minimal under this ordering on the supported grid. Timing effects can be nonmonotonic, so the search checks candidates directly. See the [implementation and test commands](../../labs/studio/README.md).
