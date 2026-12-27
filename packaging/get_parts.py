#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Downloads everything FrameNotes is built on into parts/: Python, Perl, Qt, libvips and ExifTool, for Linux and Windows.
Needs pip and one of micromamba, mamba or conda. Takes about 2 GB of disk space."""
import hashlib, io, os, shutil, subprocess, sys, tarfile, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent; PARTS = HERE.parent / "parts"
PYTHON, PERL = "3.12.16", "5.44.0"
WHEELS = ["PySide6-Essentials==6.12.1", "shiboken6==6.12.1", "cffi==2.1.1", "pyvips-binary==8.18.8"]
XCB = ["xcb-util", "xcb-util-cursor", "xcb-util-image", "xcb-util-keysyms", "xcb-util-renderutil", "xcb-util-wm"]       # small libraries that some Linux systems lack
FILES = {"exiftool-linux": ("https://registry.npmjs.org/exiftool-vendored.pl/-/exiftool-vendored.pl-13.69.0.tgz", "08ec5f47d41a37662f31e084608e1ba3888c907eb5883ee350b393b67d3e7c6b"),
         "exiftool-windows": ("https://registry.npmjs.org/exiftool-vendored.exe/-/exiftool-vendored.exe-13.69.0.tgz", "b8317e9229eb48911d2eaf2fe56acac3bdd9c51cd08413c7c3078a5bb01bb663")}
PYVIPS = ("3.2.0", "5fa47cdce4e7f450747c118c12fde913e0710850c6015d8ec4f5af490003a347")


def run(*a, **k): print("+", *a, flush=True); subprocess.run([str(x) for x in a], check=True, **k)


def fetch(url, sha256):
    print("+ get", url, flush=True); b = urllib.request.urlopen(url, timeout=120).read()
    if hashlib.sha256(b).hexdigest() != sha256: sys.exit(f"The download has changed or is damaged: {url}")
    return tarfile.open(fileobj=io.BytesIO(b))


def main():
    import json
    conda = os.environ.get("CONDA_EXE") or next((p for n in ("micromamba", "mamba", "conda") if (p := shutil.which(n))), None)
    if not conda: sys.exit("Install micromamba, mamba or conda first: https://mamba.readthedocs.io")
    shutil.rmtree(PARTS, ignore_errors=True); PARTS.mkdir(); env = dict(os.environ, CONDA_PKGS_DIRS=str(PARTS / "packages"))
    for where, system, more in (("linux", "linux-64", [f"perl={PERL}", *XCB]), ("windows", "win-64", [])):
        run(conda, "create", "-y", "-q", "-p", PARTS / where, "--platform", system, "--override-channels", "-c", "conda-forge", f"python={PYTHON}", *more, env=env)
    for where, systems in (("linux", ["manylinux_2_34_x86_64", "manylinux_2_28_x86_64", "manylinux2014_x86_64"]), ("windows", ["win_amd64"])):
        run(sys.executable, "-m", "pip", "install", "-q", "--target", PARTS / f"packages-{where}", "--no-deps", "--no-compile", "--only-binary=:all:", "--implementation", "cp", "--python-version", "3.12", "--abi", "cp312", "--abi", "abi3", "--abi", "none", *(x for s in systems for x in ("--platform", s)), *WHEELS)
    for name, (url, sha) in FILES.items(): fetch(url, sha).extractall(PARTS / name, filter="data")
    info = json.load(urllib.request.urlopen(f"https://pypi.org/pypi/pyvips/{PYVIPS[0]}/json", timeout=60)); url = next(u["url"] for u in info["urls"] if u["packagetype"] == "sdist")
    fetch(url, PYVIPS[1]).extractall(PARTS / "pyvips", filter="data"); print("Done. Next: bash packaging/build.sh")


if __name__ == "__main__": main()
