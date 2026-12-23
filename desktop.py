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
V1_ARCHIVE = "107bd85ab0aa01c78d2d144bf98ba4dc85adf4f68b1367af45d687da31a83878"


def entries(tree, prefix=""):
    for name, item in tree["files"].items():
        if "files" in item:
            yield from entries(item, prefix + name + "/")
        elif "offset" in item:
            yield prefix + name, item


def header(f):
    prefix = f.read(16)
    require(len(prefix) == 16, "Truncated ASAR header")
    marker, size, inner, n = struct.unpack("<4I", prefix)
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
        f.seek(0)
        require(f.read(start) == encode(tree), "Unexpected ASAR encoding")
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
            if name in REMOTE_EDITS:
                info = meta["integrity"]
                step = info["blockSize"]
                require(
                    step > 0
                    and info["blocks"]
                    == [
                        hashlib.sha256(data[i : i + step]).hexdigest()
                        for i in range(0, len(data), step)
                    ],
                    "Invalid block hashes",
                )
        require(not f.read(1), "Trailing data")


HOST = "out/host/index.js"
# Only expose the catalog and its change event on the selected device's settings port.
REMOTE_EDITS = {
    HOST: (
        b".register(es,n(es,r=>r.subagentsService)).register(sa,",
        b".register(es,n(es,r=>r.subagentsService))"
        b".register(Ki,((svc)=>({getView:()=>svc.getView(),onDidChange:fn=>svc.onDidChange(fn)}))"
        b"(n(Ki,r=>r.modelSelectionService))).register(sa,",
    ),
    ENTRY: (
        b"se=mG(U?null:re.services.modelSelectionService,re.rpcReady,U?`missing-target`:`remote-waiting`)",
        b"se=mG(U?R?.unscopedServices?.modelSelectionService:re.services.modelSelectionService,"
        b"re.rpcReady,`remote-waiting`)",
    ),
}


def edit_remote(name, data, reverse=False):
    old, new = REMOTE_EDITS[name]
    if reverse:
        old, new = new, old
    require(
        data.count(old) == 1 and new not in data, f"Unexpected model binding in {name}"
    )
    return data.replace(old, new)


def rewrite(source, transform):
    """Yield the updated header and payload, preserving order and untouched bytes."""
    with source.open("rb") as f:
        tree, start = header(f)
        files = dict(entries(tree))
        replacements = {}
        for name in REMOTE_EDITS:
            require(name in files, f"Missing {name}")
            item = files[name]
            f.seek(start + int(item["offset"]))
            replacements[name] = transform(name, f.read(item["size"]))
        spans = []
        delta = 0
        for name, item in sorted(
            files.items(), key=lambda pair: int(pair[1]["offset"])
        ):
            offset = int(item["offset"])
            item["offset"] = str(offset + delta)
            if name not in replacements:
                continue
            data = replacements[name]
            spans.append((start + offset, item["size"], data))
            delta += len(data) - item["size"]
            item["size"] = len(data)
            info = item["integrity"]
            step = info["blockSize"]
            require(
                info["algorithm"] == "SHA256" and step > 0,
                "Unsupported integrity format",
            )
            info["hash"] = hashlib.sha256(data).hexdigest()
            info["blocks"] = [
                hashlib.sha256(data[i : i + step]).hexdigest()
                for i in range(0, len(data), step)
            ]
        yield encode(tree)
        f.seek(start)
        for position, old_size, data in spans:
            require(position >= f.tell(), "Overlapping entries")
            while f.tell() < position:
                chunk = f.read(min(1024**2, position - f.tell()))
                require(chunk, "Unexpected end of archive")
                yield chunk
            f.seek(old_size, 1)
            yield data
        while chunk := f.read(1024**2):
            yield chunk


def check_patched(path):
    # Undo just the two bindings in memory. Every resulting byte must match v1.0.0.
    check_archive(path)
    h = hashlib.sha256()
    for chunk in rewrite(
        path, lambda name, data: edit_remote(name, data, reverse=True)
    ):
        h.update(chunk)
    require(h.hexdigest() == V1_ARCHIVE, "Unknown patched archive")


def build(source, out):
    require(
        digest(source) == WINDOWS, "Expected the original supported Windows archive"
    )
    with tempfile.TemporaryDirectory() as work:

        def transform(name, data):
            content = edit_remote(name, renderer(data) if name == ENTRY else data)
            js = Path(work) / "candidate.mjs"
            js.write_bytes(content)
            subprocess.run(
                ["node", "--check", str(js)], check=True, stderr=subprocess.DEVNULL
            )
            return content

        with out.open("xb") as g:
            for chunk in rewrite(source, transform):
                g.write(chunk)
    check_patched(out)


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
    idle()
    require(app.is_file() and not app.is_symlink(), "Expected a regular archive")
    expected = digest(app)
    if restore:
        if expected != V1_ARCHIVE:
            require(expected != WINDOWS, "Already original")
            check_patched(app)
    else:
        require(expected in (WINDOWS, V1_ARCHIVE), "Wrong version or already modified")
    folder = Path.home() / "zcode-session-backups" / WINDOWS[:16]
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    backup = folder / "app.asar"
    if expected == WINDOWS and not backup.exists():
        with tempfile.TemporaryDirectory(dir=folder) as d:
            temp = Path(d) / "backup"
            shutil.copyfile(app, temp)
            require(digest(temp) == WINDOWS, "Backup failed")
            temp.rename(backup)
    require(
        backup.is_file() and digest(backup) == WINDOWS, "Original backup unavailable"
    )
    with tempfile.TemporaryDirectory(dir=app.parent) as d:
        candidate = Path(d) / "stage.asar"
        if restore:
            shutil.copyfile(backup, candidate)
            desired = WINDOWS
        else:
            build(backup, candidate)
            desired = digest(candidate)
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
        if h == WINDOWS:
            print("original")
        elif h == V1_ARCHIVE:
            print("patched v1.0.0 (upgrade available)")
        else:
            check_patched(a.archive)
            print("patched with remote subagent models")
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
