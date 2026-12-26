# Publish a benchmark release

[Dataset on Hugging Face](https://huggingface.co/datasets/arielsmoliar/winnilab-agent-benchmark) · [GitHub Actions runs](https://github.com/ArielSmoliar/Winnilab/actions/workflows/benchmark-dataset.yml)

Publishing a **stable GitHub Release** tagged `benchmark-v1.3` publishes dataset revision `v1.3`. Use `benchmark-vMAJOR.MINOR` or `benchmark-vMAJOR.MINOR.PATCH`. A tag push alone, an ordinary commit, a package release, a draft or a prerelease leaves the dataset unchanged. The [Space](../../../site/README.md#publish-to-hugging-face-spaces) updates separately.

1. Prepare the reviewed benchmark sources on the release commit. Follow the [profile release rules](../profiles/README.md#keep-old-reports-available) and preserve older revisions. Update the [card template](card.md) when the interpretation, example or study changes.
2. Optionally use **Run workflow** on the intended branch with the proposed tag. This runs the tests and rebuilds the data, checks the dataset card and reads the Hub version history. Manual runs cannot publish.
3. [Publish a GitHub Release](https://github.com/ArielSmoliar/Winnilab/releases/new) with that tag on the reviewed commit. The [workflow](../../../.github/workflows/benchmark-dataset.yml) checks out the exact release SHA, verifies the registration and replays the approved scripted profiles. It uploads only the card, license, six JSONL tables and two public replay fixtures, checks the bytes on the Hub and tags the verified commit.
4. Check the workflow summary and the [Hub revisions](https://huggingface.co/datasets/arielsmoliar/winnilab-agent-benchmark/commits/main). Pass the matching `revision` to `load_dataset` to reproduce a release. Earlier snapshots remain available as `v1.0`, `v1.1` and `v1.2`.

The release number versions the dataset snapshot. The tagged code selects the registered protocol and reviewed profile digest. A new filename alone does not change that selection. The historical camera study remains aggregate-only. A change in schema or study design may require updating [the exporter](export.py) and its tests.

## Verify paired comparisons

The [comparison suite](../comparisons/README.md) rebuilds two scripted comparisons on 50 registered cases and checks the full evidence digest before publication. Only the projected public rows enter `agent_comparisons`. CI checks the playground, SDK, offline bundle and CI reports. Never upload local developer reports. Build the [v1.3 release](v1.3.md) with `PYTHONPATH=src:site python3.13 -S -m labs.benchmark.dataset.archive` from its clean tag. The ZIP and outer checksum appear in `dist/benchmark-v1.3/`.

## Verify evaluator controls

[Rebuild all 48 controls](../evaluators/README.md) from the public simulation. The publisher compares the generated JSONL with the SDK snapshot and its pinned SHA-256 before upload. CI checks all five browser reports against Python. The public [v1.2 release notes](v1.2.md) include offline instructions.

To reproduce the offline v1.2 ZIP from a clean checkout of `benchmark-v1.2`, run `PYTHONPATH=src:site python3.13 -S -m labs.benchmark.dataset.archive`. The ZIP and external SHA256SUMS appear in `dist/benchmark-v1.2/`.

## Verify a replay in CI

Use Python 3.13 in the repository root at the [benchmark-v1.1 tag](https://github.com/ArielSmoliar/Winnilab/tree/benchmark-v1.1). The following command downloads the two public JSON fixtures and the six-row table from that version, then compares them with fresh offline simulations. It needs no account, API key or installed dependencies.

```sh
PYTHONPATH=src python3.13 -S -m labs.benchmark.dataset.replays --revision v1.1
```

For an offline run, extract the [release ZIP](https://github.com/ArielSmoliar/Winnilab/releases/download/benchmark-v1.1/winnilab-benchmark-v1.1.zip) and point `PACK` at its folder containing `data/` and `replays/`. The first check verifies the entire replay subset. The loop then demonstrates how CI distinguishes an expected failure from a repair.

```sh
set -eu
export PYTHONPATH=src
python3.13 -S -m labs.benchmark.dataset.replays --directory "$PACK"
for family in shopping reservations; do
  fixture="$PACK/replays/$family.json"
  status=0
  python3.13 -S -m labs.benchmark.replay check "$fixture" --branch baseline || status=$?
  test "$status" -eq 1
  python3.13 -S -m labs.benchmark.replay check "$fixture" --branch verify
  python3.13 -S -m labs.benchmark.replay check "$fixture" --branch idempotent
done
```

The branch checker returns 0 for a confirmed single effect, 1 for a failed regression, 2 for invalid evidence and 3 when the intended fault never occurred. Use `--without-stale` to test that last path. [Inspect the replay contract](../replay/README.md) before adapting it. The baseline and both repairs share the first two calls. Only the service-side repair changes the duplicate protection guarantee.

## Recover a failed run

If the Hub tag API returns HTTP 401 during trusted publishing, the job tries a Git tag push with the same short-lived credential. It only pushes the verified commit to the requested tag and never forces an update. Both paths check the resulting Hub revision.

Re-run the original release job after a transient error. Matching tags are left alone. If the upload succeeded but tagging failed, a retry can finish tagging the same files. A conflicting tag, an older version or unexpected untagged edits stop the job. Inspect the Hub history before resolving an unexpected change. For corrected source files publish a higher version. Versions `v1.1` and `v1.1.0` have equal precedence.

Hugging Face [Trusted Publishing](https://huggingface.co/docs/hub/trusted-publishers) grants content write access for this dataset only. The issuer is GitHub Actions. The publisher matches repository `ArielSmoliar/Winnilab` (ID `1501045866`), event `release`, ref prefix `refs/tags/benchmark-v` and workflow ref prefix `ArielSmoliar/Winnilab/.github/workflows/benchmark-dataset.yml@refs/tags/benchmark-v`. Keep release tag creation limited to trusted maintainers. No stored Hub token is required.

Run the offline checks from the repository root with Python 3.13.

```sh
PYTHONPATH=src:site python3.13 -m unittest labs.benchmark.dataset.test_release
```
