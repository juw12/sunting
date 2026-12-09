"""Pack Sunting with Python into a program: Sunting.app on a Mac, Sunting\\Sunting.exe on Windows.

    pip install pyinstaller pywebview
    python scripts/build_app.py [--ffmpeg FOLDER] [--out FOLDER] [--dmg] [--zip]

--ffmpeg FOLDER  a folder holding ffmpeg and ffprobe to pack inside the app, so it needs no download and no
                 Python on the computer that runs it. Without it the app fetches ffmpeg on its first start
                 (Windows) or uses the one on PATH.
--dmg            on a Mac, also write Sunting-macOS.dmg next to the app.
--zip            on Windows, also write Sunting-Windows-App.zip next to the folder (the release download).

The build is for the kind of computer it runs on (an Intel Mac makes an Intel app). It is not signed with a
developer certificate: on another Mac, right-click the app and choose Open the first time.
"""

from __future__ import annotations

import argparse
import importlib.metadata
import os
import plistlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from sunting import __version__  # noqa: E402

# What ends up inside the program besides Sunting and Python. Their licence files are packed with them.
PACKED = ["numpy", "opencv-python", "faster-whisper", "ctranslate2", "onnxruntime", "av", "tokenizers", "huggingface-hub",
          "yt-dlp", "certifi", "pywebview", "pythonnet", "clr-loader", "bottle", "proxy-tools", "pyyaml", "tqdm"]


def mac_icon(work: Path) -> Path:
    """Sunting.icns from the 512 px icon (sips and iconutil are part of macOS)."""
    source = ROOT / "phone" / "icon-512.png"
    iconset = work / "Sunting.iconset"
    iconset.mkdir(parents=True, exist_ok=True)
    for size in (16, 32, 128, 256, 512):
        for scale in (1, 2):
            pixels = size * scale
            if pixels > 512:
                continue
            name = f"icon_{size}x{size}{'@2x' if scale == 2 else ''}.png"
            subprocess.run(["sips", "-z", str(pixels), str(pixels), str(source), "--out", str(iconset / name)],
                           check=True, capture_output=True)
    target = work / "Sunting.icns"
    subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(target)], check=True)
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ffmpeg", default="", help="folder with ffmpeg and ffprobe to pack inside the app")
    parser.add_argument("--out", default=str(ROOT / "dist"))
    parser.add_argument("--dmg", action="store_true")
    parser.add_argument("--zip", action="store_true")
    args = parser.parse_args()
    import PyInstaller.__main__

    out = Path(args.out).resolve()
    work = Path(tempfile.mkdtemp(prefix="sunting-build-"))
    mac = sys.platform == "darwin"
    icon = mac_icon(work) if mac else ROOT / "Sunting.ico"
    options = [
        str(ROOT / "scripts" / "sunting_app.py"), "--name", "Sunting", "--windowed", "--noconfirm",
        "--distpath", str(out), "--workpath", str(work / "work"), "--specpath", str(work),
        "--paths", str(ROOT), "--icon", str(icon),
        "--collect-data", "sunting", "--collect-data", "faster_whisper", "--collect-binaries", "ctranslate2",
        "--hidden-import", "sunting.desktop", "--hidden-import", "faster_whisper", "--hidden-import", "yt_dlp",
        "--hidden-import", "certifi",
        "--exclude-module", "tkinter", "--exclude-module", "pytest", "--exclude-module", "playwright",
        "--exclude-module", "PyInstaller",
        "--add-data", f"{ROOT / 'LICENSE'}{os.pathsep}.",
    ]
    for package in PACKED:  # each packed package keeps its own licence file next to it
        try:
            importlib.metadata.distribution(package)
        except importlib.metadata.PackageNotFoundError:
            continue
        options += ["--copy-metadata", package]
    if mac:
        options += ["--osx-bundle-identifier", "io.github.juw12.sunting"]
    if args.ffmpeg:
        suffix = ".exe" if os.name == "nt" else ""
        for tool in ("ffmpeg", "ffprobe"):
            path = Path(args.ffmpeg).resolve() / (tool + suffix)
            if not path.exists():
                parser.error(f"{path} not found")
            options += ["--add-binary", f"{path}{os.pathsep}bin"]
    PyInstaller.__main__.run(options)
    if mac:
        app = out / "Sunting.app"
        plist = app / "Contents" / "Info.plist"
        info = plistlib.loads(plist.read_bytes())
        info.update(CFBundleShortVersionString=__version__, CFBundleVersion=__version__,
                    CFBundleDisplayName="Sunting", LSApplicationCategoryType="public.app-category.video",
                    NSHumanReadableCopyright="MIT licence. ffmpeg keeps its own licence.")
        plist.write_bytes(plistlib.dumps(info))
        subprocess.run(["codesign", "--force", "--deep", "--sign", "-", str(app)], check=True, capture_output=True)
        print(f"made {app}")
        if args.dmg:
            dmg = out / "Sunting-macOS.dmg"
            subprocess.run(["hdiutil", "create", "-volname", "Sunting", "-srcfolder", str(app), "-ov",
                            "-format", "UDZO", str(dmg)], check=True, capture_output=True)
            print(f"made {dmg}")
    else:
        print(f"made {out / 'Sunting'}")
        if args.zip:
            packed = shutil.make_archive(str(out / "Sunting-Windows-App"), "zip", out, "Sunting")
            print(f"made {packed} ({Path(packed).stat().st_size // 1_000_000} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
