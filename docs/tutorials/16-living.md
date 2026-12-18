# 16 · Trace a $420 charge back sixteen days

Maya withdrew automatic travel approval. Her assistant bought a replacement flight anyway. Use the [Living Worlds demo](https://arielsmoliar.github.io/Winnilab/demos/m122.html) to find the first missed signal. The saved runs work without credentials. Use Python 3.13 for your own simulations.

## Inspect Maya’s month

1. Keep Maya, 30 days and seed 42. At the red day-24 event compare **Memory** with **World**. The assistant still believes automatic approval is active.
2. Select **Rewind to day 8**. Inspect the withdrawal and lost notification. The airline cancels the original itinerary on day 21. Follow the causal path to the replacement.
3. Open **Compare fixes**. A fork after day 8 keeps the calendar conflict on day 5. **Verify** blocks the purchase. **Ask first** lets Maya authorize that one ticket. Choose **Start on day 1** to see which earlier mistakes also disappear.

Try Leo or a different seed. Check the person's booking limit before predicting the outcome. Select **Build world** to configure any of ten profiles, change the budget or deliver the alert. Try **Describe preferences in one sentence** with “Budget $780, limit $200, prefer mornings, prioritize work.” Use this four-part format, review the fields and download `world.json`. Custom settings run in the local lab.

## Save, replay and branch

From the repository root, start a new environment or reuse the one from Tutorial 15.

```sh
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install . ./labs/bring
winnilab-living run --save maya.json
winnilab-living fork maya.json --day 8 --policy ask --save after-eight.json
winnilab-living run --policy ask --save from-start.json
winnilab-living check from-start.json
```

Expect $828 spent in the baseline, $658 in the fork and $623 when asking from day one. The last check returns 0. Run `winnilab-living check after-eight.json` to see the retained conflict and exit 1. A replay mismatch or invalid input returns 2. A run without tasks returns 3. The check counts recorded violations. Review missed tasks and requests for approval separately.

From the directory containing your download run `winnilab-living run --config world.json --save trial.json`. The builder starts a fresh simulation on day one. To reproduce the original day-eight fork use the fork command above. To keep a regression, commit your reviewed built-in report to your project and run `winnilab-living check` on it in CI. Only use fictional data.

## Compare 100 months

```sh
winnilab-living sweep --days 30 --seeds 10 --save population.json
winnilab-living run --days 90 --policy verify --save quarter.json
```

The sweep pairs the same ten seeds with ten profiles and three policies. Each row has the seed, persona, metrics and digest. Recreate one row with `winnilab-living run --persona leo --seed 3 --policy verify`. [Compare published results](../demos/m122-results.md).

## Run the offline framework examples

From the repository root in the activated environment, install the optional SDKs.

```sh
python -m pip install './labs/bring[adk,openai,mcp]'
winnilab-living run --sdk adk --save adk-month.json
winnilab-living run --sdk openai --save openai-month.json
```

Both SDKs call the same decision tool with local scripted model turns. The tool verifies travel and asks about other purchases. Expect identical digests, zero violations and one missed task. No model service is contacted. Use [the Python guide](../../labs/bring/WORLD.md) for your own policy or an external HTTP or MCP client. Custom decisions and SDK examples do not support checkpoint restore.
