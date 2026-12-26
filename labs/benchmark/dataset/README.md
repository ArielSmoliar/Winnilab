# Publish a benchmark release

[Dataset on Hugging Face](https://huggingface.co/datasets/arielsmoliar/winnilab-agent-benchmark) · [GitHub Actions runs](https://github.com/ArielSmoliar/Winnilab/actions/workflows/benchmark-dataset.yml)

Publishing a **stable GitHub Release** tagged `benchmark-v1.1` publishes dataset revision `v1.1`. Use `benchmark-vMAJOR.MINOR` or `benchmark-vMAJOR.MINOR.PATCH`. A tag push alone, an ordinary commit, a package release, a draft or a prerelease leaves the dataset unchanged. The [Space](../../../site/README.md#publish-to-hugging-face-spaces) updates separately.

1. Prepare the reviewed benchmark sources on the release commit. Follow the [profile release rules](../profiles/README.md#keep-old-reports-available) and preserve older revisions. Update the [card template](card.md) when the interpretation, example or study changes.
2. Optionally use **Run workflow** on the intended branch with the proposed tag. This runs the tests and rebuilds the data, checks the dataset card and reads the Hub version history. Manual runs cannot publish.
3. [Publish a GitHub Release](https://github.com/ArielSmoliar/Winnilab/releases/new) with that tag on the reviewed commit. The [workflow](../../../.github/workflows/benchmark-dataset.yml) checks out the exact release SHA, verifies the registration and replays the approved scripted profiles. It uploads only the card, license and three public JSONL tables, checks the bytes on the Hub and tags the verified commit.
4. Check the workflow summary and the [Hub revisions](https://huggingface.co/datasets/arielsmoliar/winnilab-agent-benchmark/commits/main). Pass the matching `revision` to `load_dataset` to reproduce a release. The original dataset remains available as `v1.0`.

The release number versions the dataset snapshot. The tagged code selects the registered protocol and reviewed profile digest. A new filename alone does not change that selection. The historical camera study remains aggregate-only. A change in schema or study design may require updating [the exporter](export.py) and its tests.

## Recover a failed run

Re-run the original release job after a transient error. Matching tags are left alone. If the upload succeeded but tagging failed, a retry can finish tagging the same files. A conflicting tag, an older version or unexpected untagged edits stop the job. Inspect the Hub history before resolving an unexpected change. For corrected source files publish a higher version. Versions `v1.1` and `v1.1.0` have equal precedence.

Hugging Face [Trusted Publishing](https://huggingface.co/docs/hub/trusted-publishers) grants content write access for this dataset only. The issuer is GitHub Actions. The publisher matches repository `ArielSmoliar/Winnilab` (ID `1501045866`), event `release`, ref prefix `refs/tags/benchmark-v` and workflow ref prefix `ArielSmoliar/Winnilab/.github/workflows/benchmark-dataset.yml@refs/tags/benchmark-v`. Keep release tag creation limited to trusted maintainers. No stored Hub token is required.

Run the offline checks from the repository root with Python 3.13.

```sh
PYTHONPATH=src:site python3.13 -m unittest labs.benchmark.dataset.test_release
```
