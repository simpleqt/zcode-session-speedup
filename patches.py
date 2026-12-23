"""Byte coordinates in successive edit states of the one supported release."""

from pathlib import Path
import hashlib

HERE = Path(__file__).resolve().parent
WINDOWS = "38617e26ec69dc92c448d32209fc02cd29e09718b173f9aabf09885059335aa4"
RENDERED = "3a7e78702fbdea958202b8d96a1e1da08b829a95d4df2fffc4f85bff057bb0f3"
LINUX = "9241ffb15cec3daeea518936fe6ce9d64fb9963b51b9c6c9f006a3773eeb0f31"
TUNED = "1a3356fec1f6a2ab6618a3a4abbc69029c65e43facf2a6fa4c49b94d437d7edd"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    with Path(path).open("rb") as stream:
        h = hashlib.sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
        return h.hexdigest()


def verify(data, expected):
    require(
        hashlib.sha256(data).hexdigest() == expected,
        "Unsupported bytes. Check the build and patch files.",
    )
    return data


def server(data):
    verify(data, LINUX)
    for pos, width, value in (
        (16003970, 3, b"72e5"),
        (16003948, 2, b"48"),
        (16003926, 1, b"24"),
    ):
        data = data[:pos] + value + data[pos + width :]
    return verify(data, TUNED)


def javascript(name):
    return b"\n" + (HERE / name).read_text(encoding="utf-8").strip().encode() + b"\n"


def renderer(data):
    # Keep original newlines and expressions, even inside template literals.
    def insert(pos, code):
        nonlocal data
        data = data[:pos] + code + data[pos:]

    insert(364994, javascript("cache.js"))
    insert(366273, b"remoteView=e.remoteView===true,this.")
    insert(370672, b',remoteView:!!(o||e.workspaceIdentity?.startsWith("remote:"))')
    insert(367596, b"retainZView(this,e,t.store),")
    insert(368081, b"clearZView(this,t);")
    insert(368427, b"clearZView(this),")
    insert(366871, b",retainedView:clearZView(this,t)")
    insert(343820, b"??e.retainedView)")
    insert(343801, b"(")
    insert(345491, b",...(n===e.retainedView?{snapshot:n}:{})")
    for pos in (369847, 369988):
        insert(pos, b"e.layer.remoteView?635000:")
    insert(
        5048090,
        b';try{const metrics={event:"v4.local.open_time",status:e.status,openKind:e.openKind};for(const key of ["totalMs","rendererPrepareMs","hostPrepareMs","cliRequestMs","initialFrameTransportMs","rendererSnapshotApplyMs","reactRenderMs","paintToInteractiveMs","snapshotRowCount"])if(Number.isFinite(e[key]))metrics[key]=Math.round(e[key]);q.lifecycle.info("v4 local open time",metrics)}catch{}',
    )
    insert(6322810, javascript("lazy.js"))
    # Wrap both the child view and directory. The original JSX stays intact.
    for pos, width in ((6453781, 176), (6454057, 47)):
        insert(pos + width, b"},a.id)")
        insert(pos, b"(0,$.jsx)(ZDeferredChildView,{visible:!!i&&a.id===Je,children:")
    return verify(data, RENDERED)
