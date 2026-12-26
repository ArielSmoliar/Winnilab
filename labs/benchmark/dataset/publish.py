"""Publish a tagged checkout. Manual dispatch exercises the read-only path."""
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from .export import FILES, build
from .replays import DATASET, verify_files

REPO = dict(repo_id=DATASET, repo_type="dataset")
VERSION = re.compile(r"v(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){1,2}")


def release_version(tag):
    version = tag.removeprefix("benchmark-")
    if version == tag or not VERSION.fullmatch(version):
        raise ValueError("Use a stable benchmark-vMAJOR.MINOR or benchmark-vMAJOR.MINOR.PATCH release")
    return version


def order(version):
    parts = [int(n) for n in version[1:].split(".")]
    return (*parts, *([0] * (3 - len(parts))))


def matches(api, folder, revision):
    for name in FILES:
        remote = api.hf_hub_download(**REPO, filename=name, revision=revision)
        if Path(remote).read_bytes() != (folder / name).read_bytes():
            return False
    return True


def sync(api, folder, version, *, publish=False):
    tags = {t.name for t in api.list_repo_refs(**REPO).tags if VERSION.fullmatch(t.name)}
    head = api.dataset_info(DATASET).sha
    if version in tags:
        revision = api.dataset_info(DATASET, revision=version).sha
        if not matches(api, folder, revision):
            raise ValueError(f"Refusing to replace existing dataset tag {version}")
        print(f"{version} already matches {revision}")
        return

    latest = max(tags, key=order)
    if order(version) <= order(latest):
        raise ValueError(f"Release {version} must be newer than {latest}")
    # Resolve annotated tags to commits. Refuse unrelated edits on the Hub.
    base = api.dataset_info(DATASET, revision=latest).sha
    if head != base and not matches(api, folder, head):
        raise ValueError("Review the untagged Hub changes before publishing")
    if not publish:
        print(f"Preview only: would publish {version} after {latest}. No Hub writes.")
        return
    # A retry after upload but before tagging can finish the same snapshot.
    if head == base:
        commit = api.upload_folder(**REPO, folder_path=folder, allow_patterns=list(FILES),
                                   parent_commit=head, commit_message=f"Publish Winnilab benchmark {version}")
        head = commit.oid
    if not matches(api, folder, head):
        raise ValueError("Uploaded dataset differs from the release build")
    api.create_tag(**REPO, tag=version, revision=head)
    if api.dataset_info(DATASET, revision=version).sha != head:
        raise ValueError("Dataset tag did not resolve to the verified commit")
    print(f"Verified https://huggingface.co/datasets/{DATASET}/tree/{version} at {head}")


def main():
    from huggingface_hub import DatasetCard, HfApi

    tag = os.environ["BENCHMARK_TAG"]
    version = release_version(tag)
    publish = os.environ["GITHUB_EVENT_NAME"] == "release"
    if publish and os.environ["GITHUB_REF"] != f"refs/tags/{tag}":
        raise ValueError("Release tag does not match the triggering ref")
    with TemporaryDirectory() as temp:
        folder = Path(temp)
        build(folder, version, os.environ["GITHUB_SHA"])
        verify_files(lambda path: (folder / path).read_bytes())
        DatasetCard.load(folder / "README.md").validate()
        if publish:
            os.environ["HF_OIDC_RESOURCE"] = f"datasets/{DATASET}"
        sync(HfApi(token=publish), folder, version, publish=publish)


if __name__ == "__main__":
    main()
