"""A public download is compared as data before any walkthrough."""
from zipfile import ZipFile, ZIP_DEFLATED

import pytest

from labs.security.verify_release import compare_download


@pytest.mark.parametrize("extra", ["changed", "missing", "unexpected", "recompressed"])
def test_download_contents(tmp_path, extra):
    candidate, download = tmp_path / "candidate.zip", tmp_path / "public.zip"
    with ZipFile(candidate, "w") as archive:
        archive.writestr("play.py", "pass")
        archive.writestr("debugger.html", "debug")
    with ZipFile(download, "w", compression=ZIP_DEFLATED) as archive:
        archive.writestr("play.py", "other" if extra == "changed" else "pass")
        if extra != "missing":
            archive.writestr("debugger.html", "debug")
        if extra == "unexpected":
            archive.writestr("../another.py", "pass")
    if extra == "recompressed":
        compare_download(candidate, download)
    else:
        with pytest.raises(AssertionError, match="Starter"):
            compare_download(candidate, download)
