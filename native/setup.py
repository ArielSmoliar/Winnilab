"""Build the two optional extensions together, with no runtime compilation."""
import os
import platform
import sys
from pathlib import Path

from setuptools import Extension, setup

prefix = os.environ.get("SIMDJSON_PREFIX")
paths = {}
if prefix:
    root = Path(prefix).resolve()
    paths = dict(include_dirs=[str(root / "include")], library_dirs=[str(root / "lib")])

flags = ["-std=c++17", "-O3"]
link_flags = []
options = {}
if sys.platform == "darwin":
    # A universal2 interpreter may request both slices even when the local
    # simdjson library is single-architecture. Keep the binaries and tag aligned.
    arch = platform.machine()
    host = platform.mac_ver()[0].split(".")[0] + ".0"
    target = os.environ.get("MACOSX_DEPLOYMENT_TARGET") or host
    link_flags = ["-arch", arch, "-mmacosx-version-min=" + target]
    flags.extend(link_flags)
    options["bdist_wheel"] = {"plat_name": f"macosx-{target}-{arch}"}

setup(options=options, ext_modules=[
    Extension("winnilab_native._engine", ["engine.cpp"], language="c++",
              extra_compile_args=flags, extra_link_args=link_flags),
    Extension("winnilab_native._checker", ["checker.cpp"], language="c++",
              extra_compile_args=flags, extra_link_args=link_flags, libraries=["simdjson"], **paths),
])
