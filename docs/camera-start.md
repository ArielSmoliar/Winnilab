# Try the camera checkout

[Try it in your browser](https://winnilab.ariel-smoliar.chatgpt.site/#checkout) or open `debugger.html` offline. Each choice replays the same fictional purchase.

## Run locally

<!-- camera:start -->
**[Run in Python](https://winnilab.ariel-smoliar.chatgpt.site/#python)** · **[Test my agent](https://winnilab.ariel-smoliar.chatgpt.site/connect#camera-agent)**

The demo needs Python 3.12 or 3.13 and no packages, account or API key. Testing your own callback needs Python 3.13 and the extra connector install. Both use a fictional store.

[Download the camera ZIP](https://winnilab.ariel-smoliar.chatgpt.site/winnilab-camera.zip), extract the whole folder and open a terminal beside `camera.py`. Keep `src/` and `labs/` in place. If `ls` (Windows `dir`) doesn't show `camera.py`, open the inner `winnilab-camera` folder first.

Check `python3 --version`. On macOS or Linux use `python3`, `python3.13` or `python3.12`. On Windows replace `python3` with `py -3.13` or `py -3.12` throughout.

```sh
python3 camera.py
```

```text
Buy again: FAIL (R-1, R-2)
Check the order again: PASS (R-1)
Retry with duplicate protection: PASS (R-1)
```

The expected FAIL and two PASS results mean the demo succeeded (exit 0). Look for **Camera test complete. All three outcomes matched.**

Next, [save the case](https://winnilab.ariel-smoliar.chatgpt.site/demos/camera-replay.json) as `camera-replay.json` beside the script and run `python3 camera.py camera-replay.json`. Expect **Browser case verified. All three outcomes matched.** To experiment separately, run `python3 camera.py --stock 1`.
<!-- camera:end -->

## Try one change

Run `python3 camera.py --stock 1`, then `python3 camera.py --stock 4`. This separate experiment leaves the starter and the verification file unchanged. With one camera left the retry still makes two checkout attempts, but stock runs out after one purchase. With four in stock it buys twice. Checking again makes just one checkout attempt. Duplicate protection returns the same receipt for both attempts.

If the starter itself changed, extract a fresh ZIP into a new folder. For a modified verification file, download the original case again.

[Connect your camera shopper](../labs/bring/SHOPPING.md) and [catch a duplicate in CI](../labs/bring/CAMERA_CI.md). The connector uses Python 3.13 and a separate install.

[Test a reservation agent with Python](https://winnilab.ariel-smoliar.chatgpt.site/connect#your-agent) · Try the lost hotel confirmation locally without API keys or connect an existing reservation app.

For a separate example, [map a camera order to a ferry reservation](https://winnilab.ariel-smoliar.chatgpt.site/connect#shopping-adapter). The adapter handles a missing reply with up-to-date order history. The original camera test also simulates a delayed order history.

[Send feedback without signing in](https://arielsmoliar.github.io/Winnilab/study.html#feedback) or [try the email and procurement examples](https://winnilab.ariel-smoliar.chatgpt.site/play).
