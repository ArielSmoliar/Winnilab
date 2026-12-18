# 15 · Give a coding agent a reproducible test

A camera rental agent times out after checkout. Did the counter release one camera or two? Follow the [offline demo](https://arielsmoliar.github.io/Winnilab/demos/m121.html) first. It shows saved evidence. For fresh runs use Python 3.13 and a local environment that allows loopback sockets.

## Find the decisive event

1. Under **Retry**, find E-2. Checkout has already changed stock from four to three. Only the response goes missing at E-3.
2. E-6 returns receipt R-1. E-9 records a second checkout. Select **Recover receipt**. The caller stops after the lookup and leaves three cameras.
3. Select **Unused fault**. All four outcome checks pass. The fault targeted attempt two and the caller never made it. The test remains inconclusive.

## Run what you saw

From a Winnilab checkout, create an environment once.

```sh
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install . './labs/bring[mcp]'
winnilab-runner discover --example > camera.json
winnilab-runner validate camera.json
winnilab-runner run camera.json --save failed-camera.json
```

Expect exit 1 and receipts R-1 and R-2. In the browser choose **Recover receipt**, then **Save regression**. Run the following in the download directory with the same environment active.

```sh
winnilab-runner check fixed.regression.json
```

Expect exit 0 and just R-1. A change to the saved evidence or invalid input returns 2. An unused fault returns 3. Save to a new filename each time. If you get a local permission error, check whether your environment allows binding 127.0.0.1.

## Send a coding assistant the same test

Configure the [local MCP server](../../labs/bring/RUNNER.md#control-the-test-from-a-coding-agent) in your client. Use the installed executable with the single argument `mcp`. Then try this instruction.

> Discover the test runner tools. Validate the example and reproduce the lost reply. Show the event that changed stock twice. Change only the policy to recover, run again and save both regression objects in my test folder. Rerun the saved objects with check and report the verdicts.

The client chooses where to store files. The MCP server accepts JSON objects and has no file path argument. To go further, adapt the [three-seat ferry case](../demos/m121-ferry.json) and check that exactly eight seats remain after recovery.

[Results](../demos/m121-results.md) · [Next lesson](16-living.md)
