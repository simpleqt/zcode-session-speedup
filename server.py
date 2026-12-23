"""Opt-in Linux systemd user override. Never restarts a live service."""

import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile

from patches import LINUX, TUNED, digest, require, server


def build(source, out):
    data = server(source.read_bytes())
    with out.open("xb") as stream:
        stream.write(data)
    subprocess.run(
        [str(source.parent / "node"), "--check", str(out)],
        check=True,
        stderr=subprocess.DEVNULL,
    )
    require(digest(out) == TUNED, "Output mismatch")


def dropin(unit, home):
    require(
        re.fullmatch(r"com\.zhipu\.zcode\.server\.[A-Za-z0-9_-]+\.service", unit),
        "Expected a ZCode user unit",
    )
    return home / ".config/systemd/user" / (unit + ".d") / "60-session-speedup.conf"


def invoke(*args):
    return subprocess.check_output(["systemctl", "--user", *args], text=True).strip()


def launcher(runtime, folder):
    for path in [runtime, folder]:
        require(
            re.fullmatch(r"[/A-Za-z0-9_.-]+", str(path)),
            "Use standard paths without whitespace or shell characters",
        )
    return f"""#!/bin/sh
set -eu
runtime=${{ZCODE_SERVER_RUNTIME_ROOT:-}}
if [ -z "$runtime" ]; then
    runtime=$(dirname "$(readlink -f /proc/$PPID/exe)")
fi
bundle="$runtime/zcode.cjs"
override='{folder}/zcode.cjs'
if [ "$runtime" = '{runtime}' ] &&
    printf '%s  %s\\n' '{LINUX}' "$bundle" '{TUNED}' "$override" | /usr/bin/sha256sum --check --status; then
    bundle="$override"
fi
exec "$runtime/node" "$bundle" "$@"
"""


def configure(action, unit, source):
    home = Path.home()
    config = dropin(unit, home)
    folder = home / ".local/share/zcode-session-speedup" / unit
    agent = folder / "agent"
    expected = f'[Service]\nEnvironment="ZCODE_AGENT_SERVER_COMMAND={agent}"\n'

    def prop(key):
        return invoke("show", unit, "-p", key, "--value")

    require(prop("LoadState") == "loaded", "Unit not loaded")
    if action == "restore":
        require(
            not config.is_symlink() and config.read_text() == expected,
            "Unknown override, leaving it unchanged",
        )
        config.unlink()
        invoke("daemon-reload")
    else:
        require(
            source and source.name == "zcode.cjs",
            "Specify --source /path/to/runtime/zcode.cjs",
        )
        source = source.resolve(strict=True)
        require(digest(source) == LINUX, "Unsupported CLI")
        require(not config.exists() and not config.is_symlink(), "Override exists")
        require(
            "ZCODE_AGENT_SERVER_COMMAND=" not in prop("Environment"),
            "Another CLI override is active",
        )
        script = launcher(source.parent, folder)
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        config.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            temp = Path(tmp)
            build(source, temp / "zcode.cjs")
            for name in ("node_modules", "packages", "tools", "package.json"):
                (temp / name).symlink_to(source.parent / name)
            (temp / "agent").write_text(script)
            (temp / "agent").chmod(0o700)
            subprocess.run(["sh", "-n", str(temp / "agent")], check=True)
            for path in temp.iterdir():
                os.replace(path, folder / path.name)
        with config.open("x") as f:
            f.write(expected)
        try:
            invoke("daemon-reload")
            require(
                f"ZCODE_AGENT_SERVER_COMMAND={agent}" in prop("Environment").split(),
                "Override not loaded",
            )
        except Exception:
            if config.read_text() == expected:
                config.unlink()
                invoke("daemon-reload")
            raise
    print("Configuration updated. Restart the user service manually when idle.")


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["build", "install", "restore"])
    p.add_argument("--unit")
    p.add_argument("--source", type=Path)
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    if a.action == "build":
        require(
            a.source and a.out and a.out.suffix == ".cjs",
            "Specify --source and a new --out file ending in .cjs",
        )
        build(a.source, a.out)
        print("Verified", TUNED)
    else:
        require(a.unit, "Pass --unit explicitly")
        configure(a.action, a.unit, a.source)


if __name__ == "__main__":
    main()
