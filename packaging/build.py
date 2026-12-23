"""Build and smoke-test the native patch kit without touching a ZCode installation."""

import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
WINDOWS = os.name == "nt"
COMMON = ["LICENSE", "README.md", "EN.md", "backup.py", "patches.py", "timings.py"]
PLATFORM = "windows" if WINDOWS else "linux-x64"
INSTALLER = "install.cmd" if WINDOWS else "install.sh"
TOOLS = ["desktop.py", "cache.js", "lazy.js"] if WINDOWS else ["server.py"]


def build(output):
    files = {name: ROOT / name for name in COMMON + TOOLS}
    files[INSTALLER] = ROOT / "packaging" / INSTALLER
    folder = f"zcode-session-speedup-{PLATFORM}"
    output.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="test kit ") as tmp:
        if WINDOWS:
            package = output / (folder + ".zip")
            with zipfile.ZipFile(package, "w", zipfile.ZIP_DEFLATED) as archive:
                for name, source in files.items():
                    if name == INSTALLER:
                        archive.writestr(
                            f"{folder}/{name}", source.read_text().replace("\n", "\r\n")
                        )
                    else:
                        archive.write(source, f"{folder}/{name}")
            with zipfile.ZipFile(package) as archive:
                archive.extractall(tmp)
            command = ["cmd.exe", "/d", "/c", f"{folder}\\{INSTALLER}", "--help"]
        else:
            package = output / (folder + ".tar.gz")
            with tarfile.open(package, "w:gz") as archive:
                for name, source in files.items():
                    archive.add(source, f"{folder}/{name}", recursive=False)
            with tarfile.open(package) as archive:
                archive.extractall(tmp, filter="data")
            command = [str(Path(tmp) / folder / INSTALLER), "--help"]
        kit = Path(tmp) / folder
        if {p.name for p in kit.iterdir()} != set(files):
            raise RuntimeError("Unexpected archive contents")
        for name, source in files.items():
            if (kit / name).read_text("utf-8") != source.read_text("utf-8"):
                raise RuntimeError(f"Archive mismatch: {name}")
        subprocess.run(command, cwd=tmp, check=True)
        print("Verified", package)


if __name__ == "__main__":
    build(ROOT / "dist")
