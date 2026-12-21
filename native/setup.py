"""Build the two optional extensions together, with no runtime compilation."""
import os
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
if sys.platform == "darwin" and os.environ.get("MACOSX_DEPLOYMENT_TARGET"):
    # Some CPython builds inject a lower -mmacosx-version-min than the
    # installed simdjson library supports. Align both steps with the wheel.
    target = "-mmacosx-version-min=" + os.environ["MACOSX_DEPLOYMENT_TARGET"]
    flags.append(target)
    link_flags.append(target)

setup(ext_modules=[
    Extension("winnilab_native._engine", ["engine.cpp"], language="c++", extra_compile_args=flags, extra_link_args=link_flags),
    Extension("winnilab_native._checker", ["checker.cpp"], language="c++", extra_compile_args=flags,
              libraries=["simdjson"], extra_link_args=link_flags, **paths),
])
