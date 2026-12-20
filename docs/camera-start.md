# Try the camera checkout

[Try it in your browser](https://arielsmoliar.github.io/Winnilab/#checkout) or open `debugger.html` offline. Each choice replays the same fictional purchase.

## Run locally

Extract the entire ZIP. Run only `camera.py` for this exercise. Keep `labs/` and `src/` in place for the simulator and sample data. The HTML demos and `play.py` are optional.

Open a terminal in the extracted folder containing `camera.py`. Check `python3 --version`. Use Python 3.12 or 3.13, with no packages or API keys. If needed, replace `python3` with `python3.13` or `python3.12` on macOS or Linux. On Windows use `py -3.13` or `py -3.12`.

```sh
python3 camera.py
```

The first row fails because retrying creates a duplicate. Checking again finds the original receipt. With duplicate protection the store recognizes a repeat purchase. Look for **Camera test complete. All three outcomes matched.**

## Verify all three camera outcomes

[Download the case](https://arielsmoliar.github.io/Winnilab/demos/camera-replay.json) and save it beside `camera.py` as `camera-replay.json`. Leave the store configuration in `labs/bring/services/camera.json` unchanged. Older downloads named `camera.json` also work when you pass their path. The replay file contains all three outcomes regardless of your browser choice. You can also pass the downloaded file’s actual name or path instead.

```sh
python3 camera.py camera-replay.json
```

Look for **Browser case verified. All three outcomes matched.** This confirms that the file matches the simulation, including the original failure. A missing or edited file exits with code 2.

## Try one change

Run `python3 camera.py --stock 1`, then `python3 camera.py --stock 4`. This separate experiment leaves the starter and the verification file unchanged. With one camera left the retry still makes two checkout attempts, but stock runs out after one purchase. With four in stock it buys twice. Checking again makes just one checkout attempt. Duplicate protection returns the same receipt for both attempts.

If the starter itself changed, extract a fresh ZIP into a new folder. For a modified verification file, download the original case again.

[Test your own agent with Python](https://arielsmoliar.github.io/Winnilab/connect.html#your-agent) · Try the lost hotel confirmation locally without API keys or connect an existing reservation app.

For a shopping agent, [map a camera order to a ferry reservation](https://arielsmoliar.github.io/Winnilab/connect.html#shopping-adapter). The adapter handles a missing reply with up-to-date order history. The original camera test also simulates a delayed order history.

[Send feedback without signing in](https://arielsmoliar.github.io/Winnilab/#feedback) or [try the email and procurement examples](https://arielsmoliar.github.io/Winnilab/play.html).
