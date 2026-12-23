"""Exercise the shipped model bindings on synthetic JavaScript and ASAR data."""

import hashlib
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import desktop as app


def archive(path, tail=b"end"):
    tree = {"files": {}}
    payload = bytearray()
    for name, data in [
        ("prefix", b"before"),
        (app.HOST, b"registry" + app.REMOTE_EDITS[app.HOST][0] + b"memory);"),
        ("middle", b"middle"),
        (app.ENTRY, b"let " + app.REMOTE_EDITS[app.ENTRY][0] + b";"),
        ("suffix", tail),
    ]:
        tree["files"][name] = {
            "size": len(data),
            "offset": str(len(payload)),
            "integrity": {
                "algorithm": "SHA256",
                "blockSize": 32,
                "hash": hashlib.sha256(data).hexdigest(),
                "blocks": [
                    hashlib.sha256(data[i : i + 32]).hexdigest()
                    for i in range(0, len(data), 32)
                ],
            },
        }
        payload.extend(data)
    path.write_bytes(app.encode(tree) + payload)


class RemoteModels(unittest.TestCase):
    def test_catalog(self):
        host = app.REMOTE_EDITS[app.HOST][1].decode()
        renderer = app.REMOTE_EDITS[app.ENTRY][1].decode()
        script = """
        const assert = require('node:assert/strict');
        const es=1, Ki=2, sa=3;
        const remote={getView:()=>42,onDidChange:fn=>fn(43),write:()=>assert.fail()};
        const n=(_,read)=>read({modelSelectionService:remote});
        const registry={register(key,value){this[key]=value;return this}};
        registryHOST_BINDINGnull);
        const model = registry[Ki];
        assert.deepEqual(Object.keys(model).sort(),['getView','onDidChange']);
        assert.equal(model.getView(),42);
        assert.equal(model.onDidChange(x=>x),43);
        const re={rpcReady:true,services:{modelSelectionService:'workspace'}};
        function choose(U,R){
           const mG=(catalog,ready)=>ready && catalog;
           let RENDER_BINDING;
           return se;
        }
        const device={unscopedServices:{modelSelectionService:model}};
        assert.equal(choose(true,device),model);
        assert.equal(choose(false,device),'workspace');
        assert.equal(choose(true,null),undefined);
        re.rpcReady=false;
        assert.equal(choose(true,device),false);
        """.replace("HOST_BINDING", host).replace("RENDER_BINDING", renderer)
        subprocess.run(["node", "-e", script], check=True)

    def test_ambiguous_or_missing_binding(self):
        for name, (old, new) in app.REMOTE_EDITS.items():
            for data in [b"", old + old, old + new, new]:
                with self.assertRaises(ValueError):
                    app.edit_remote(name, data)

    def test_archive_upgrade_restore_and_reject_unrelated_changes(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "app.asar"
            archive(target)
            original = target.read_bytes()
            v1 = root / "v1"

            def speedup(data):
                return b"/* speedup */" + data

            v1.write_bytes(
                b"".join(
                    app.rewrite(
                        target, lambda k, d: speedup(d) if k == app.ENTRY else d
                    )
                )
            )
            with (
                patch.object(app, "idle"),
                patch.object(Path, "home", return_value=root),
                patch.object(app, "WINDOWS", app.digest(target)),
                patch.object(app, "V1_ARCHIVE", app.digest(v1)),
                patch.object(app, "renderer", speedup),
            ):
                app.change(target, False)
                upgraded = target.read_bytes()
                app.check_patched(target)
                app.change(target, True)
                self.assertEqual(target.read_bytes(), original)
                target.write_bytes(v1.read_bytes())
                app.change(target, False)
                self.assertEqual(target.read_bytes(), upgraded)
                app.change(target, True)
                self.assertEqual(target.read_bytes(), original)
                archive(target, b"other")
                target.write_bytes(
                    b"".join(
                        app.rewrite(
                            target,
                            lambda k, d: app.edit_remote(
                                k, speedup(d) if k == app.ENTRY else d
                            ),
                        )
                    )
                )
                with self.assertRaisesRegex(ValueError, "Unknown patched archive"):
                    app.change(target, True)
