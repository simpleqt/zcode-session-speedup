"""Back up local ZCode history via SQLite's online backup API."""

import os
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

from patches import require, digest


def backup(source, dest):
    require(
        source.is_file() and not dest.exists(), "Missing source or existing destination"
    )
    with (
        closing(
            sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)
        ) as src,
        closing(sqlite3.connect(dest)) as dst,
    ):
        src.backup(dst)
        require(
            dst.execute("PRAGMA quick_check").fetchall() == [("ok",)],
            "Backup check failed",
        )
    return digest(dest)


def main():
    os.umask(0o077)
    base = Path.home() / ".zcode"
    root = Path.home() / "zcode-session-backups"
    root.mkdir(mode=0o700, exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix="history-", dir=root))
    print("Private backup folder:", out)
    hashes = []
    for relative in ("cli/db/db.sqlite", "v2/tasks-index.sqlite"):
        source = base / relative
        hashes.append(backup(source, out / source.name) + "  " + source.name)
    (out / "SHA256SUMS").write_text("\n".join(hashes) + "\n")
    print("Both databases verified.")


if __name__ == "__main__":
    main()
