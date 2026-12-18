# 26 · Did the fault actually fire?

[Open Validation Lab](https://arielsmoliar.github.io/Winnilab/demos/m22.html) · [Rehearsal results](../demos/m22-results.md) · [Run the independent trial](../../labs/validation/README.md)

A ferry agent can leave exactly one booking because it recovered correctly, or because the test never interrupted it. In this five-minute exercise you will tell those cases apart. The browser uses saved Google ADK and OpenAI Agents SDK runs with scripted model turns. The setup inputs are fictional.

## Compare the evidence

1. Leave **Google ADK** and **First attempt** selected. Open **Lost reply**. At 10 ms the service committed the first seat and lost its confirmation. The retry booked a second seat. Compare this with **Drop before commit**. The retry there creates the only booking.
2. Switch the fault target to **Second attempt**. The normal request works on the first try. No retry means no second write to interrupt. Four cases now show **Inconclusive**. Switch to **OpenAI Agents SDK** and inspect the same rows.
3. Enter **900** seconds for setup, then **901**. Try an adapter edit or a blocked setup. The published score stays at 14/18. Export the practice JSON to see which rows and rehearsal settings you selected. The download stays on your device.

![Validation Lab showing the reservation evidence and a lost reply](../images/m22-validation.png)

## Read the longer experiment

In **Living Worlds**, compare the number of unauthorized bookings, missed tasks and interruptions. Asking prevented unauthorized bookings and missed tasks, but interrupted the user 990 times across 100 simulated months. Open the replay details. Compare the fresh and forked policy digests. A change introduced after day 8 keeps the earlier history, so its result can differ from a policy used from day 1.

## Reproduce the examples

From the repository root, install the optional lab into a fresh Python 3.13 environment.

```sh
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install . './labs/bring[adk,openai,mcp]'
python labs/validation/demo.py --recompute
```

This runs the offline controls and compares fresh synthetic results with the public evidence. It does not submit results or count as an independent trial.

## Bring an existing agent

[Volunteer on GitHub](https://github.com/ArielSmoliar/Winnilab/issues/12) or read the [private recording procedure](../../labs/validation/README.md). Use existing applications and separate clean environments. Start each timer **before** installing Winnilab. Keep test changes, setup help and blocked attempts visible. Never submit code, raw reports or a practice download to a public issue.
