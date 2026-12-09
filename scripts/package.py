"""Build the Windows and macOS downloads: the app with its launcher, as a zip. Run: python scripts/package.py"""

from __future__ import annotations

import hashlib
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
SHARED = ["README.md", "LICENSE", "CHANGELOG.md", "SECURITY.md", "requirements.txt", "Sunting.ico"]
LAUNCHER = {"Sunting-Windows.zip": "Sunting.bat", "Sunting-macOS.zip": "Sunting.command"}


def tracked() -> list[str]:
    """Only files git knows about, so nothing local (projects, caches) can slip into a download."""
    out = subprocess.run(["git", "ls-files", "sunting"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return [line for line in out.splitlines() if line]


def build() -> list[Path]:
    DIST.mkdir(exist_ok=True)
    made = []
    for name, launcher in LAUNCHER.items():
        target = DIST / name
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
            for relative in [*SHARED, launcher, *tracked()]:
                info = zipfile.ZipInfo.from_file(ROOT / relative, "Sunting/" + relative)
                info.compress_type = zipfile.ZIP_DEFLATED
                if relative.endswith(".command"):
                    info.external_attr = (0o100755 & 0xFFFF) << 16  # keeps the launcher double-clickable on a Mac
                archive.writestr(info, (ROOT / relative).read_bytes())
        made.append(target)
    return made


if __name__ == "__main__":
    for path in build():
        print(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}  {path.stat().st_size // 1024} KB")
