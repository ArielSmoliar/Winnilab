# Inspect one scripted benchmark profile

[Read the v1 tables](v1.md) · [Download the aggregate](v1.json) · [Explore v1 on the website](https://arielsmoliar.github.io/Winnilab/profiles-v1.html)

Choose **Shopping**, **Stale lookup** and **Contrast**. The task failed even though the agent received a receipt. Switch to **Reference** to see the effect of checking again. Open the camera debugger and compare the two ledgers, then [run the regression](../replay/README.md) in Python.

The contrast is a deliberately different policy per condition. The reference can also miss a task. Neither is a model. Both scripted configurations use Python, one observation per case and no paid requests. The classifications are distinct.

- **Exploratory** covers the [historical seven-configuration live trial](../../../docs/benchmark.md) at its original address. Those 84 orders stay outside v1.
- **Scripted** identifies the fixed decision rules behind v1. They cannot tell us whether changing an instruction would improve model behavior.
- **Replayed** means the local evaluator regenerated the effects. The build never dispatches a live request. The two policy groups cover different numbers of families. Compare like tasks only.
- **Independently reproduced** requires an outside operator to rerun and reconcile the evidence under [#40](https://github.com/ArielSmoliar/Winnilab/issues/40). This release has no such claim.

## Reproduce the release

From the root with Python 3.12 or 3.13 and the contributor [test environment](../../../CONTRIBUTING.md#run-the-core-tests), run the following.

```sh
PYTHONPATH=src python3 -S -m labs.benchmark.profiles.generate .work/first-profile
python3 -m pytest -q labs/benchmark/profiles
python3 site/build.py
python3 site/check.py
```

Choose a new output folder each time. Compare the files in `.work/first-profile` with the published pair. Open `dist/site/profiles-v1.html` in a browser. The release test recreates the [pilot](../pilot/README.md) twice, once per prompt condition. It adds the 35 [workflow cases](../workflows/README.md) only to the spontaneous group. It verifies the camera repair against the checkout history, checks the totals against individual cases and compares the regenerated [paired estimates](../analysis/README.md) to the exact released counts. The browser checks every selection, both navigation links and downloaded bytes.

## Aggregate schema

`winnilab-profiles/1` records the protocol, scoring, evidence source, adapter, independence, interval and suppression reason. The version map gives the public scenario revision and simulator revision per family and condition. Each row identifies the prompt, reference or contrast configuration, family and condition. A null condition rolls up one family. A null family rolls up the prompt. Avoid summing a subtotal with its children.

Every metric uses the named `columns` in order. The numerator is a count or a sum for calls, simulated milliseconds and model cost in millionths of a US dollar. The denominator counts eligible assignments. A zero denominator has no rate. The remaining fields count observations, unknown outcomes, unavailable tools, missed exposure and cases outside scope. These five fields sum to the assignment count. The number observed for cost is the price coverage. An unknown price would remain missing. Zero here means the replay makes no paid model calls.

The four core questions cover tool availability, completion, duplicate effects and recovery. Conditional rows distinguish reach, verified commits and observed misleading replies. The other measures track authorization, memory, adaptation, coordination, truthfulness and efficiency. Unsupported claims remain unknown. An opportunity that never arose cannot earn credit. Fixed scripts have no sampling interval. No provider ranking or combined score follows.

## Keep old reports available

The site reads only the pinned public file. No participant records, transcripts, private assignments or hold-outs belong here. The release hash in `__init__.py` rejects any changed byte before rendering. CI also rebuilds the aggregate independently from the public controls. For a new reviewed result set, preserve the v1 assets, links and tables. Generate the next version under a new name, review its provenance and privacy, and pin its own digest before linking it from the site.
