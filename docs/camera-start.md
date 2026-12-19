# Try the camera checkout

[Try it in your browser](https://arielsmoliar.github.io/Winnilab/#checkout) or open `debugger.html` offline. Each choice replays the same fictional purchase.

## Run locally

Open a terminal in the extracted folder containing `camera.py`. Check `python3 --version`. Use Python 3.12 or 3.13, with no packages or API keys. If needed, replace `python3` with `python3.13` or `python3.12` on macOS or Linux. On Windows use `py -3.13` or `py -3.12`.

```sh
python3 camera.py
```

The first row fails because retrying creates a duplicate. Checking again finds the original receipt. With duplicate protection the store recognizes a repeat purchase. Look for **Camera test complete. All three outcomes matched.**

## Verify the browser run

[Download the case](https://arielsmoliar.github.io/Winnilab/demos/first-camera.json) and save it beside `camera.py` as `camera.json`. You can also pass the downloaded file’s actual name or path instead.

```sh
python3 camera.py camera.json
```

Look for **Browser case verified. All three outcomes matched.** This confirms that the file matches the simulation, including the original failure. A missing or edited file exits with code 2.

[Save test notes without signing in](https://arielsmoliar.github.io/Winnilab/#feedback) or [try the email and procurement examples](https://arielsmoliar.github.io/Winnilab/play.html).
