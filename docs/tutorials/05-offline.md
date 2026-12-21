# Share and verify a Winnilab run offline

One engineer reproduces a booking failure, fixes it and sends a child run to a second engineer. The recipient checks the bytes and reruns it without the original parent, account, model weights or network connection.

**[Winnilab 0.1.0 preview](https://github.com/ArielSmoliar/Winnilab/releases/tag/v0.1.0-rc.1)** For the standalone browser preview, [download the demo](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/main/docs/demos/m3.html) and open the saved HTML file. It uses precomputed branches. The installed viewer executes forks locally.

## 1. Obtain and verify the downloads

Use CPython 3.12 or 3.13 with `venv` and `pip` on Linux x86-64 or macOS arm64. Download the assets from the [Winnilab 0.1.0 preview](https://github.com/ArielSmoliar/Winnilab/releases/tag/v0.1.0-rc.1) release into one empty folder. The two automatic GitHub source snapshots are unnecessary. The attached tutorial and notes preserve their original build-time status. Use this page for the published installation steps.

Compare the wheel and source archive hashes with the [build log](https://github.com/ArielSmoliar/Winnilab/actions/runs/50718648588). Disconnect from the network and run these commands in the download folder.

```sh
shasum -a 256 -c SHA256SUMS
shasum -a 256 -c EXTRAS.sha256
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --no-index --no-deps ./winnilab-0.1.0-py3-none-any.whl
winnilab sample -o parent.json
cmp release.json parent.json
winnilab replay parent.json
winnilab view parent.json
```

Expect `match: fail` and 33 events. Replay succeeded. The agent failed its one-room requirement. Open the entire private URL printed by the viewer, including the session fragment. No browser extension or hosted service is involved.

## 2. Export and verify the correction

1. Inspect event **2**. The planner decision was recorded from a local Qwen model on fictional data. The hotel and workers remain scripted.
2. Click **Rewind to day 4**, choose **Shared** and select **Fork & compare**. In the offline HTML preview select **Compare saved fork**.
3. The child has two calls, one room and receipt HH-831. Choose **Export child**, then **Verify file** and select the downloaded JSON. The browser checks the file locally against the displayed SHA-256. Select the parent instead to see a mismatch.
4. Give the recipient the child JSON and the expected SHA-256 through a trusted channel. Stop the local viewer with **Ctrl+C**.

To generate the same file from this shell, run the following commands. The shipped `handoff.json` is a reference child for comparison.

```sh
winnilab fork parent.json --policy shared -o winnilab-shared.json
cmp handoff.json winnilab-shared.json
winnilab compare parent.json winnilab-shared.json
shasum -a 256 winnilab-shared.json
```

For this release the child file digest is `0a1b47b2f9a439db84be0f0b91a3e55430d2c64c6c2925a9016a0f6fd1802e86`. The first changed field is `output.key` at event 6.

## 3. Recipient on another machine

Use a fresh directory containing only the verified wheel and the received child, named `winnilab-shared.json`. Check the wheel against the build log and the child against the sender's hash. Stop if either differs.

```sh
shasum -a 256 winnilab-0.1.0-py3-none-any.whl winnilab-shared.json
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --no-index --no-deps ./winnilab-0.1.0-py3-none-any.whl
winnilab replay winnilab-shared.json
winnilab view winnilab-shared.json
```

Look for `match: pass`, one room and HH-831. The child embeds the planner recording, five inherited events and the recomputed history. It may be inspected and replayed. Further forks require the original parent. Stop the server with **Ctrl+C**.

## If something differs

* A file checksum mismatch can be caused by a single added newline. Transfer the original bytes again. The behavioral digest describes the history and is separate from the file checksum.
* If an output already exists, use a fresh directory or choose a new filename. The CLI refuses to replace files.
* For a component mismatch, use the matching wheel. For a stopped recording, inspect the event and field named in the error.
* Never share a viewer session URL or a real customer's private data. Inspect any example before sharing it.

[Release notes](../release-notes.md) · [Try another resource](../../examples/ferry/README.md) · [Tutorials](README.md)
