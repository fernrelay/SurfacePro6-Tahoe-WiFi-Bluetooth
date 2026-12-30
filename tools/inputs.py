"""Pinned downloads and isolated extraction for the SP6 S2 build."""

# SPDX-License-Identifier: GPL-2.0-only
import hashlib
import json
import os
import shutil
import tempfile
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCK = json.loads((ROOT / "sources.lock.json").read_text(encoding="utf-8"))
SOURCE = ("tahoe.zip", "itl.zip", "sdk.zip")
MAX_BYTES = 96 * 1024 * 1024


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fetch(directory, names, offline=False):
    """Keep only files with the pinned digest. Refuse to overwrite a bad cache."""
    for name in names:
        record = LOCK[name]
        url = record["url"]
        parsed = urllib.parse.urlsplit(url)
        require(
            parsed.scheme == "https"
            and parsed.hostname in ("codeload.github.com", "archive.ubuntu.com"),
            "Unexpected download host",
        )
        require(name == Path(name).name, "Expected a single filename")
        target = directory / name
        require(not target.is_symlink(), f"Symlink in cache: {name}")
        if target.exists():
            require(
                target.is_file() and digest(target) == record["sha256"],
                f"Cache mismatch for {name}. Move it aside and check the source.",
            )
            continue
        require(not offline, f"Offline cache is missing {name}")
        directory.mkdir(exist_ok=True, parents=True)
        print(f"Fetching {name}", flush=True)
        with tempfile.TemporaryDirectory(dir=directory) as td:
            part = Path(td) / name
            with urllib.request.urlopen(url, timeout=90) as body, part.open("xb") as out:
                require(body.geturl().startswith("https://"), "Insecure redirect")
                while block := body.read(1024 * 128):
                    require(out.tell() + len(block) <= MAX_BYTES, "Unexpected archive size")
                    out.write(block)
            require(digest(part) == record["sha256"], f"Upstream hash mismatch for {name}")
            os.replace(part, target)
    print(f"Verified {len(names)} pinned inputs", flush=True)


def unpack(cache, names, dest):
    """Retain upstream notices and the two relative ARM header links in cctools."""
    for name in names:
        path = cache / name
        require(digest(path) == LOCK[name]["sha256"], f"Archive changed: {name}")
        top = dest / path.stem
        top.mkdir(parents=True)
        with zipfile.ZipFile(path) as z:
            revision = LOCK[name]["url"].split("/")[-1]
            require(z.comment == revision.encode(), f"Wrong source revision in {name}")
            require(sum(m.file_size for m in z.infolist()) < 2 * MAX_BYTES, name)
            for member in z.infolist():
                if member.is_dir():
                    continue
                parts = Path(member.filename).parts
                require(len(parts) > 1 and parts[0].endswith("-" + revision), member.filename)
                out = top.joinpath(*parts[1:])
                require(out.resolve().is_relative_to(top.resolve()), member.filename)
                out.parent.mkdir(exist_ok=True, parents=True)
                if member.external_attr >> 28 == 10:
                    require(
                        name == "cctools.zip"
                        and z.read(member) == b"i386/"
                        and out.relative_to(top).as_posix()
                        in ("cctools/include/foreign/arm", "cctools/include/foreign/mach/arm"),
                        "Unexpected source link",
                    )
                    out.symlink_to("i386", target_is_directory=True)
                    continue
                with z.open(member) as src, out.open("xb") as f:
                    shutil.copyfileobj(src, f)
                if (member.external_attr >> 16) & 0o111:
                    out.chmod(0o755)
