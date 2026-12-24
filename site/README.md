# Winnilab on GitHub Pages

The [live site](https://arielsmoliar.github.io/Winnilab/) includes the [tester brief](https://arielsmoliar.github.io/Winnilab/test.html), the [M24 preview](https://arielsmoliar.github.io/Winnilab/grok-bot.html) and the [agent comparison](https://arielsmoliar.github.io/Winnilab/benchmark.html). Main includes all 27 tutorials and the camera exercise from [#45](https://github.com/ArielSmoliar/Winnilab/pull/45).

[Open the site](https://arielsmoliar.github.io/Winnilab/) · [Report a tutorial problem](https://github.com/ArielSmoliar/Winnilab/issues/new?template=field-test.yml)

Use Python 3.12 or 3.13 from the repository root. The builder reads all twenty-seven lessons, demos and fictional records from the current checkout. A shallow clone or extracted source archive works offline with the Python standard library. The labs are optional.

```sh
python3 site/build.py
python3 -m http.server --directory dist/site --bind 127.0.0.1 8080
```

Visit [the preview](http://127.0.0.1:8080/), or open `dist/site/index.html` directly. Edit the exercises in `site/lessons.py`. When refreshing lab examples, regenerate the corresponding demo in `docs/demos` and verify each lesson against its saved run. The hotel comparison reads room counts and receipts from the release and handoff fixtures. The retry exercise reads all six cases from the comparison report.

The final build step in `site/hosted.py` applies shared colors, keyboard focus, mobile target sizes and accessible markup to the website copies of the labs. It runs after packaging the offline starter. Each standalone page keeps its own styles and scripts. When updating a lab template, check the corresponding markup in the build step and run the browser checks below.

## Homepage paths

The [homepage](paths.html) leads enterprises to `support.html` and developers to `index.html#checkout`. The demand buttons use the same normal and rush results as the simulator for one generalist, one specialist and threshold 80. The selected demand follows the visitor into the simulator. The cost report has its own example settings.

The agent and store views show the first three calls from the verified camera replay. The tester link `index.html?brief=1` bypasses these previews so the store record stays hidden until the tester makes a choice. [Browser checks](check_paths.py) cover the two paths on mobile and desktop.

## Customer support simulator

[Try a rush of requests](https://arielsmoliar.github.io/Winnilab/support.html). Change the number of generalists from one to two, then compare resolutions, staff time and how many people left. Choose a single request type to check its service targets. Copy link always uses the public simulator address with the settings and request type. Local file paths and query parameters stay private. The CSV covers all five types and totals for the selected setup.

[The builder](support.py) runs the [fictional M27 support example](../labs/deployment/SIMULATION.md) across three arrival or staffing conditions, three generalist counts, two specialist counts and three confidence thresholds. Every setup uses the same 100 cases in three modes. The page embeds aggregate results only and works offline. These are scripted alternatives for the same cases. Never pool the 54 setups as independent observations or use them to forecast staffing cuts.

When changing the model, check the wording, service thresholds and pinned source link in the page. Rebuild and run the browser suite below. It exercises every combination, keyboard controls, filtering, share links, reset and CSV downloads.

## Updating the agent comparison

The first table in [the report](../docs/benchmark.md) supplies the page counts. The builder checks the totals and writes the aggregate download. Keep the observed lookup denominators separate from the assigned counts. Verify every change against the scored store records before publishing. Keep order logs, app captures and access details private.

## External sessions

Share the [first-time tester brief](https://arielsmoliar.github.io/Winnilab/test.html) before showing any results. The launch link opens the browser exercise with short task reminders. The optional Python task follows the camera exercise. A visit without `?brief=1` stays self-guided. Step reminders use the tab’s browser history and send no analytics. Print the page to save a one-page handout. Keep tester notes private. The brief contains no tracking or form of its own.

## First test

The [browser test](https://arielsmoliar.github.io/Winnilab/#checkout) starts with one camera and a missing reply. [Run in Python](https://arielsmoliar.github.io/Winnilab/#python) opens the starter directly. The walkthrough stays closed until requested so the expected results do not give away the first choice. The build generates `demos/camera-replay.json` with the same fork simulator used by the debugger, verifies it and embeds the same JSON for offline downloads. The downloadable file contains all three branches. The homepage keeps only the fictional choice in session storage so it survives navigation in that tab. Start over clears the choice. While `FEEDBACK_API` is empty, the send button is hidden and the form explicitly offers local notes. With the write-only service configured, sending a note requires an explicit action on the public page. Each submission contains the camera scenario, the choice (or none), a note up to 1,000 characters and a random retry ID. Saving a text file is local. Opening a public GitHub issue is a separate action.

For a fresh check, download the camera ZIP and JSON from the Python section. Save `camera-replay.json` beside the extracted `camera.py`. Run `python3 camera.py` and `python3 camera.py camera-replay.json`. Expect two receipts for the failing retry and one for each repair. Run `python3 camera.py --stock 1` to distinguish a blocked retry from a safe decision. Compare with `--stock 4`. The older `winnilab-starter.zip` remains unchanged for M24 release verification.

Existing links to `demos/first-camera.json` still return the same replay. Pass an older filename or a renamed duplicate in quotes, for example `python3 camera.py "camera-replay (1).json"`. Leave the service configuration in `labs/bring/services/camera.json` unchanged.

## M24 preview

Open `grok-bot.html` to share the camera case directly, including preview metadata. [Tutorial 27](../docs/tutorials/27-agent-security.md) is at `agent-security.html`. The public guide links to the revision used for the preview. Open `demos/m24-debugger.html#camera` for the featured checkout or `demos/m24-debugger.html` for the day 12 comparison. The [standalone builder](../labs/security/debugger.py) generates the same self-contained HTML for the site and camera starter. The M24 release ZIP keeps its [original JSON comparison](m24-compact.js) for release verification. Regenerate the checked-in copy with `python3 -I -S labs/security/debugger.py docs/demos/m24-debugger.html`. Run the [browser evidence checks](../labs/security/DEBUGGER.md#reproduce-the-browser-evidence) before publishing.

Open `play.html` from the build. [The preview builder](quickstart.py) runs the two local simulation modules, embeds their records in the page and packages an explicit list of source files in `winnilab-starter.zip`. The zip includes a [quick start](../docs/quickstart.md). Verify a fresh extraction with `python3 play.py` before publishing. The [browser checks](check.py) compare displayed decisions and spending with the generated evidence.

## Check the site

Use the [contributor environment](../CONTRIBUTING.md#run-the-core-tests) with Playwright and Chromium installed. Set `WINNILAB_CHROMIUM` for a custom Chromium executable.

```sh
python site/check.py
```

Review the desktop and phone layouts, follow each lesson’s controls and try navigating by keyboard. Confirm that the issue form opens without submitting a report. The site has no analytics, sign-in or upload endpoint. Share only synthetic records.

## Publish an update

GitHub Pages serves the root of `gh-pages`. Build into a fresh `dist/site` and check the generated files. To update the published branch, clone it separately, copy only the reviewed output including `.nojekyll`, remove any retired pages from that clone, and review the staged diff before committing. Keep the source changes on `main`. Do not publish the repository root or a personal browser profile.

After the Pages deployment succeeds, run `python site/check.py https://arielsmoliar.github.io/Winnilab/`. The site and Python release have independent publication steps.

The GitHub banner uses `banner.svg` and the transparent illustration of Winni in `docs/images/winni.png`. Render it in a browser at 1440 × 372 CSS pixels with a scale factor of 1.75 to refresh `docs/images/winnilab.png`.

The debugger and lab headers use a 96 px copy of the same illustration in `src/winnilab/viewer/winni.png`. The local servers serve this packaged file. The offline exporters embed it in both the header and browser icon. When changing the portrait, refresh both sizes, rebuild the packages, regenerate the demos and recapture the screenshots before publishing. The browser check compares every standalone demo with the packaged PNG.
