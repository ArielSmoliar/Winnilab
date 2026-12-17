# Why did one confirmation hide two reservations?

Reproduce a failed booking in a fresh process and follow the evidence back to the handoff. Allow five minutes. Everything runs locally with fictional data. No account, API key or live model is involved.

**For a quick look**, download [the single-page demo](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/main/docs/demos/m1.html) and open the saved HTML file in a browser. It contains the [generated history](../demos/booking.json) and the same inspector as the local server. Skip to step 3. To generate new events, use the CLI below.

## 1. Run the booking

Use Git, a browser and Python 3.12 or 3.13 in a macOS or Linux shell. Only cloning needs network access. Start in a directory without a Winnilab checkout.

```sh
git clone https://github.com/ArielSmoliar/Winnilab.git
cd Winnilab
export PYTHONPATH=src
python3 -m winnilab run examples/booking/scenario.json -o booking.local.json
```

Expect `fail: 2 rooms held for one request (32 events)`, two digests and exit code 1. The command completed and wrote the history. The hotel violated the one-room requirement. A passing run returns 0. Invalid or inconclusive runs return 2.

## 2. Recompute and inspect

```sh
python3 -m winnilab replay booking.local.json
python3 -m winnilab view booking.local.json
```

Look for `match: fail`. Replay returns 0 because the recomputed history matches, including the original failure. Compare the behavioral digest with the [100-run report](../demos/results.md). Open the full loopback URL printed by `view` in your browser, including the part after `#`. Keep the terminal running. That part is a session credential, so keep the URL private.

## 3. Work backward from the failed check

1. At event **32**, compare the hotel's two $198 records with the one saved receipt, HH-832. The summary describes the final result. The inspector describes the selected event.
2. Press **←** to select **31**. Inspect the receipt change. Step back to **30**. Both reservations exist, yet the agent has saved neither receipt.
3. Step back through **29–26**. The backup used `worker-B`. The primary used `worker-A`. After the first hotel commit the primary crashed before saving anything. Recovery began exactly two virtual seconds after the crash.
4. Select **25**. Follow the inspector's link to **5**, the day 4 handoff. Compare the incoming key `trip-482` with the missing output key. The hotel treats new keys as new requests. The day 12 backup sync copied the omission.
5. Use **End** to return to the failed check. Press **Ctrl+C** in the terminal to stop the server.

The original [handwritten exercise](../../examples/booking/incident.txt) starts recovery at 09:00:02.000. The engine starts it at 09:00:02.190, exactly 2,000 ms after the crash. Event numbers and outcomes match.

## 4. Try one change

Edit a copy of the [scenario](../../examples/booking/scenario.json), changing only `"policy": "local"` to `"policy": "shared"`. Save it as `shared.local.json` at the repository root.

```sh
python3 -m winnilab run shared.local.json -o fixed.local.json
python3 -m winnilab view fixed.local.json
```

Expect one room, one saved HH-831 receipt and two calls using the same key. This is a fresh simulation. Checkpoint forks are planned for [milestone 2](../../ROADMAP.md#2--change-one-decision).

## Troubleshooting

* **Output already exists** — choose a new `-o` filename and use it in both subsequent commands. Winnilab protects existing files.
* **No module named winnilab** — return to the repository root and repeat `export PYTHONPATH=src` in this terminal.
* **Replay unavailable** — restart `view` and open the complete new URL. A saved URL expires when the server stops.
* **Integrity mismatch** — regenerate from the scenario. Never repair a changed run by editing its checksums.

[All tutorials](README.md) · [Run format](../run-format.md) · [Milestone evidence](../demos/README.md)
