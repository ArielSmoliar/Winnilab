from pathlib import Path
from runpy import run_path
import tarfile
import zipfile

import pytest

from winnilab import bundle, cli, sample

ROOT = Path(__file__).resolve().parents[1]
CHECK = run_path(str(ROOT / "tools/check_candidate.py"))


def test_sample_is_original_replayable_model_run(tmp_path):
    path = tmp_path / "sample.json"
    assert cli.main(["sample", "-o", str(path)]) == 0
    assert path.read_bytes() == (ROOT / "docs/demos/release.json").read_bytes()
    result = cli.replay(path)
    assert result["lineage"] is None and result["version"] == 2
    assert result["recordings"][0]["source"] == "model"


def test_reject_synthetic_substitute(tmp_path, monkeypatch):
    monkeypatch.setattr(sample, "files", lambda _: tmp_path)
    (tmp_path / "data").mkdir()
    (tmp_path / "data/release.json").write_bytes((ROOT / "docs/demos/parent.json").read_bytes())
    with pytest.raises(bundle.ContractError, match="model recording"):
        sample.example()


@pytest.mark.parametrize("archive", ["wheel", "source"])
@pytest.mark.parametrize("missing", ["data/return.json", "viewer/viewer.js", "data/recordings-real.json", "data/release.json"])
def test_incomplete_archive_is_blocked(tmp_path, archive, missing):
    name = CHECK["NAME"]
    with zipfile.ZipFile(tmp_path / CHECK["WHEEL"], "w") as wheel, tarfile.open(
            tmp_path / CHECK["SDIST"], "w:gz") as source:
        wheel.write(ROOT / "LICENSE", f"{name}.dist-info/licenses/LICENSE")
        source.add(ROOT / "LICENSE", f"{name}/LICENSE")
        for asset in CHECK["ASSETS"]:
            file = Path(asset).name
            if asset.startswith("viewer/"):
                path = ROOT / "src/winnilab" / asset
            elif file == "return.json":
                path = ROOT / "examples/interventions" / file
            elif file in ("parent.json", "release.json"):
                path = ROOT / "docs/demos" / file
            else:
                path = ROOT / "examples/booking" / file
            if archive != "wheel" or asset != missing:
                wheel.write(path, f"winnilab/{asset}")
            if archive != "source" or asset != missing:
                source.add(path, f"{name}/src/winnilab/{asset}")
    with pytest.raises(ValueError, match=f"missing .*{missing}"):
        CHECK["verify_archives"](tmp_path)


def test_changed_portable_sample_invalidates_checksums(tmp_path):
    for file in (CHECK["WHEEL"], CHECK["SDIST"], "release.json"):
        (tmp_path / file).write_bytes(b"original")
    (tmp_path / "SHA256SUMS").write_bytes(CHECK["checksums"](tmp_path))
    (tmp_path / "release.json").write_bytes(b"altered")
    with pytest.raises(ValueError, match="checksum mismatch"):
        CHECK["check"](tmp_path)
