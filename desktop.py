"""Build, install and restore a local Windows ZCode renderer patch."""

import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

from patches import WINDOWS, digest, renderer, require

ENTRY = "out/renderer/assets/styles-7PG7NJkP.js"
PATCHED = "107bd85ab0aa01c78d2d144bf98ba4dc85adf4f68b1367af45d687da31a83878"


def entries(tree, prefix=""):
    for name, item in tree["files"].items():
        if "files" in item:
            yield from entries(item, prefix + name + "/")
        elif "offset" in item:
            yield prefix + name, item


def header(f):
    marker, size, inner, n = struct.unpack("<4I", f.read(16))
    require(
        marker == 4 and size == inner + 4 and n <= size - 8 and size < 32 * 1024 * 1024,
        "Bad ASAR header",
    )
    return json.loads(f.read(n)), 8 + size


def encode(tree):
    raw = json.dumps(tree, ensure_ascii=False, separators=(",", ":")).encode()
    aligned = (len(raw) + 3) // 4 * 4
    return (
        struct.pack("<4I", 4, aligned + 8, aligned + 4, len(raw))
        + raw
        + bytes(aligned - len(raw))
    )


def check_archive(path):
    with path.open("rb") as f:
        tree, start = header(f)
        f.seek(start)
        for name, meta in sorted(entries(tree), key=lambda x: int(x[1]["offset"])):
            if not meta["size"]:
                continue
            require(
                f.tell() == start + int(meta["offset"]), f"Unexpected offset for {name}"
            )
            data = f.read(meta["size"])
            require(
                len(data) == meta["size"]
                and hashlib.sha256(data).hexdigest() == meta["integrity"]["hash"],
                f"Check failed for {name}",
            )
        require(not f.read(1), "Trailing data")


def build(source, out):
    require(
        digest(source) == WINDOWS, "Expected the original supported Windows archive"
    )
    with source.open("rb") as f:
        tree, start = header(f)
        files = dict(entries(tree))
        target = files[ENTRY]
        offset = int(target["offset"])
        old = target["size"]
        f.seek(start + offset)
        content = renderer(f.read(old))
        for item in files.values():
            if int(item["offset"]) > offset:
                item["offset"] = str(int(item["offset"]) + len(content) - old)
        target["size"] = len(content)
        integrity = target["integrity"]
        step = integrity["blockSize"]
        require(
            integrity["algorithm"] == "SHA256" and step > 0,
            "Unsupported integrity format",
        )
        integrity["hash"] = hashlib.sha256(content).hexdigest()
        integrity["blocks"] = [
            hashlib.sha256(content[i : i + step]).hexdigest()
            for i in range(0, len(content), step)
        ]
        with tempfile.TemporaryDirectory() as work:
            js = Path(work) / "renderer.mjs"
            js.write_bytes(content)
            subprocess.run(
                ["node", "--check", str(js)], check=True, stderr=subprocess.DEVNULL
            )
        with out.open("xb") as g:
            g.write(encode(tree))
            f.seek(start)
            remaining = offset
            while remaining:
                chunk = f.read(min(remaining, 1024**2))
                require(chunk, "Unexpected end of archive")
                g.write(chunk)
                remaining -= len(chunk)
            g.write(content)
            f.seek(start + offset + old)
            shutil.copyfileobj(f, g, 1024**2)
    check_archive(out)
    require(digest(out) == PATCHED, "Unexpected build output")


def idle():
    require(os.name == "nt", "Install and restore require Windows")
    result = subprocess.check_output(
        ["tasklist.exe", "/FO", "CSV", "/NH", "/FI", "IMAGENAME eq ZCode.exe"]
    )
    require(
        not any(
            row and row[0].lower() == "zcode.exe"
            for row in csv.reader(result.decode(errors="replace").splitlines())
        ),
        "Exit ZCode from the tray first",
    )


def change(app, restore):
    expected, desired = (PATCHED, WINDOWS) if restore else (WINDOWS, PATCHED)
    idle()
    require(
        app.is_file() and not app.is_symlink() and digest(app) == expected,
        "Wrong version or already modified",
    )
    folder = Path.home() / "zcode-session-backups" / WINDOWS[:16]
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    backup = folder / "app.asar"
    if not restore and not backup.exists():
        with tempfile.TemporaryDirectory(dir=folder) as d:
            temp = Path(d) / "backup"
            shutil.copyfile(app, temp)
            require(digest(temp) == WINDOWS, "Backup failed")
            temp.rename(backup)
    require(digest(backup) == WINDOWS, "Original backup unavailable")
    with tempfile.TemporaryDirectory(dir=app.parent) as d:
        candidate = Path(d) / "stage.asar"
        if restore:
            shutil.copyfile(backup, candidate)
        else:
            build(backup, candidate)
        require(
            digest(candidate) == desired and digest(app) == expected,
            "File changed, aborting",
        )
        idle()
        os.replace(candidate, app)
        require(digest(app) == desired, "Post-install check failed")
    print("Verified. Original archive:", backup)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["check", "build", "install", "restore"])
    p.add_argument("archive", type=Path)
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    if a.action == "check":
        h = digest(a.archive)
        require(h in (WINDOWS, PATCHED), "Unknown version, no changes made")
        print("original" if h == WINDOWS else "patched")
    elif a.action == "build":
        require(
            a.out and not a.out.exists(),
            "Specify a new --out file outside the installation",
        )
        build(a.archive, a.out)
        print("Verified", digest(a.out))
    else:
        change(a.archive, a.action == "restore")


if __name__ == "__main__":
    main()
