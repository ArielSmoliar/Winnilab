# Winnilab tutorials on GitHub Pages

[Open the site](https://arielsmoliar.github.io/Winnilab/) · [Report a tutorial problem](https://github.com/ArielSmoliar/Winnilab/issues/new?template=field-test.yml)

Use a full Git clone of `main` and Python 3.12 or 3.13. The builder reads the first five exercises from the checkout and retrieves the lab HTML and two fictional records from a pinned commit on `milestone-8` using local Git objects. In a shallow clone, fetch the lab history first. The build needs no API keys or remote services.

```sh
python3 site/build.py
python3 -m http.server --directory dist/site --bind 127.0.0.1 8080
```

Visit [the preview](http://127.0.0.1:8080/), or open `dist/site/index.html` directly. Edit the exercises in `site/lessons.py`. When refreshing lab examples, update `LABS` in `site/build.py` and verify each lesson against its saved run. The hero reads room counts and receipts from the release and handoff fixtures. The retry exercise reads all six cases from the comparison report.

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

The debugger and lab headers use a 96 px copy of the same illustration in `src/winnilab/viewer/winni.png`. The local servers serve this packaged file. The offline exporters embed it in both the header and browser icon. When changing the portrait, refresh both sizes, rebuild the packages, regenerate the demos and recapture the screenshots before updating the lab revision. The browser check compares every standalone demo with the packaged PNG.
