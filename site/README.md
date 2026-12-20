# Winnilab tutorials on GitHub Pages

The [live site](https://arielsmoliar.github.io/Winnilab/) includes the [tester brief](https://arielsmoliar.github.io/Winnilab/test.html), the [M24 preview](https://arielsmoliar.github.io/Winnilab/grok-bot.html) and the [agent comparison](https://arielsmoliar.github.io/Winnilab/benchmark.html). The published source is in [draft #45](https://github.com/ArielSmoliar/Winnilab/pull/45). Main builds the 26 M1–M22 lessons. The draft adds Tutorial 27 and the camera exercise.

[Open the site](https://arielsmoliar.github.io/Winnilab/) · [Report a tutorial problem](https://github.com/ArielSmoliar/Winnilab/issues/new?template=field-test.yml)

Use Python 3.12 or 3.13 from the repository root. The builder reads all twenty-seven lessons, demos and fictional records from the current checkout. A shallow clone or extracted source archive works offline with the Python standard library. The labs are optional.

```sh
python3 site/build.py
python3 -m http.server --directory dist/site --bind 127.0.0.1 8080
```

Visit [the preview](http://127.0.0.1:8080/), or open `dist/site/index.html` directly. Edit the exercises in `site/lessons.py`. When refreshing lab examples, regenerate the corresponding demo in `docs/demos` and verify each lesson against its saved run. The hero reads room counts and receipts from the release and handoff fixtures. The retry exercise reads all six cases from the comparison report.

## M24 preview

Open `grok-bot.html` to share the camera case directly, including preview metadata. [Tutorial 27](../docs/tutorials/27-agent-security.md) is at `agent-security.html`. The guide link uses a pinned revision while M24 is in draft. Open `demos/m24-debugger.html#camera` for the featured checkout or `demos/m24-debugger.html` for the day 12 comparison. The [standalone builder](../labs/security/debugger.py) generates the same self-contained HTML for the site and starter. Regenerate the checked-in copy with `python3 -I -S labs/security/debugger.py docs/demos/m24-debugger.html`. Run the [browser evidence checks](../labs/security/DEBUGGER.md#reproduce-the-browser-evidence) before publishing.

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
