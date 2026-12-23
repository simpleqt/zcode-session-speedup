import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import backup
import desktop
import patches
import server
import timings


class Tests(unittest.TestCase):
    def setUp(self):
        scope = TemporaryDirectory()
        self.addCleanup(scope.cleanup)
        self.root = Path(scope.name)

    def test_wrong_release(self):
        app = self.root / "app.asar"
        app.write_bytes(b"unknown")
        with self.assertRaises(ValueError):
            desktop.build(app, self.root / "output")
        self.assertFalse((self.root / "output").exists())
        with self.assertRaises(ValueError):
            patches.server(b"unknown")

    def test_rollback_preserves_newer_version(self):
        app = self.root / "app.asar"
        app.write_bytes(b"other")
        with patch.object(desktop, "idle"), self.assertRaises(ValueError):
            desktop.change(app, True)
        self.assertEqual(app.read_bytes(), b"other")

    def test_install_and_restore(self):
        app = self.root / "app.asar"
        app.write_bytes(b"original")
        other = self.root / "new"
        other.write_bytes(b"new")
        with (
            patch.object(desktop, "idle"),
            patch.object(Path, "home", return_value=self.root),
            patch.object(desktop, "WINDOWS", patches.digest(app)),
            patch.object(desktop, "V1_ARCHIVE", patches.digest(other)),
            patch.object(desktop, "build", lambda src, out: out.write_bytes(b"new")),
        ):
            desktop.change(app, False)
            self.assertEqual(app.read_bytes(), b"new")
            desktop.change(app, True)
            self.assertEqual(app.read_bytes(), b"original")

    def test_synthetic_archive(self):
        f = self.root / "sample"
        data = b"abc"
        import hashlib

        tree = {
            "files": {
                "item": {
                    "offset": "0",
                    "size": 3,
                    "integrity": {"hash": hashlib.sha256(data).hexdigest()},
                }
            }
        }
        f.write_bytes(desktop.encode(tree) + data)
        desktop.check_archive(f)
        f.write_bytes(desktop.encode(tree) + b"xyz")
        with self.assertRaises(ValueError):
            desktop.check_archive(f)

    def test_wal(self):
        src = self.root / "example"
        dest = self.root / "copy"
        with closing(sqlite3.connect(src)) as db:
            db.execute("pragma journal_mode=wal")
            db.execute("create table test(x)")
            db.execute("insert into test values (123)")
            db.commit()
            backup.backup(src, dest)
            with self.assertRaises(ValueError):
                backup.backup(src, dest)
        with closing(sqlite3.connect(dest)) as c:
            self.assertEqual(c.execute("select x from test").fetchone(), (123,))

    def test_unit_boundary(self):
        for name in (
            "ssh.service",
            "../example.service",
            "com.zhipu.zcode.server.x/../y.service",
        ):
            with self.assertRaises(ValueError):
                server.dropin(name, self.root)

    def test_metrics(self):
        lines = [
            '[renderer] v4 local open time {"event":"v4.local.open_time","status":"success","totalMs":45,"openKind":"cold","sessionId":"private"}',
            '[renderer] v4 conversation store connect completed {"mode":"resume"}',
            "[renderer] {bad",
        ]
        result = timings.summary(lines)
        self.assertEqual(result["counts"]["resume"], 1)
        self.assertEqual(result["ms"]["cold.totalMs"]["median"], 45)
        self.assertNotIn("private", str(result))
