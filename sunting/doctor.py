"""Check what the editor needs on this computer and fetch ffmpeg when it is missing."""

from __future__ import annotations

import importlib.util
import os
import shutil
import urllib.request
import zipfile
from pathlib import Path

from . import core

# gyan.dev "essentials" build (GPL, x264 + libass), served from its GitHub mirror.
FFMPEG_ZIP = "https://github.com/GyanD/codexffmpeg/releases/download/8.0/ffmpeg-8.0-essentials_build.zip"


def have(module: str) -> bool:
    return importlib.util.find_spec(module) is not None


def check() -> dict:
    """What works right now. Used by the CLI and by the app's status strip."""
    status = {}
    for name in ("ffmpeg", "ffprobe"):
        try:
            status[name] = core.tool(name)
        except core.ToolMissing:
            status[name] = ""
    status["whisper"] = have("faster_whisper")
    status["ytdlp"] = have("yt_dlp")
    status["opencv"] = have("cv2")
    status["node"] = shutil.which("node") or ""
    status["data"] = str(core.data_root())
    status["titles"] = bool(status["ffmpeg"]) and core.can_burn_titles()
    status["ready"] = bool(status["ffmpeg"] and status["ffprobe"] and status["opencv"] and status["titles"])
    return status


def fetch_ffmpeg(echo=print) -> str:
    """Download ffmpeg + ffprobe into the app's bin folder (Windows). Resumes a partial file."""
    if os.name != "nt":
        raise RuntimeError("Install ffmpeg with your package manager (macOS: brew install ffmpeg-full).")
    bin_dir = core.data_root() / "bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    archive = bin_dir / "ffmpeg-download.zip"
    for attempt in range(1, 6):
        start = archive.stat().st_size if archive.exists() else 0
        request = urllib.request.Request(FFMPEG_ZIP, headers={"Range": f"bytes={start}-", "User-Agent": "sunting"})
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                resumed = response.status == 206
                with open(archive, "ab" if resumed else "wb") as handle:
                    shutil.copyfileobj(response, handle, 1 << 20)
            with zipfile.ZipFile(archive) as bundle:
                for member in bundle.namelist():
                    leaf = Path(member).name
                    if leaf in ("ffmpeg.exe", "ffprobe.exe"):
                        (bin_dir / leaf).write_bytes(bundle.read(member))
            archive.unlink()
            echo(f"ffmpeg ready in {bin_dir}")
            return str(bin_dir)
        except zipfile.BadZipFile:
            archive.unlink(missing_ok=True)
            echo(f"attempt {attempt}: archive was damaged, starting over")
        except OSError as error:
            if getattr(error, "code", 0) == 416:  # nothing left to fetch, yet not a zip
                archive.unlink(missing_ok=True)
            echo(f"attempt {attempt}: {error}")
    raise RuntimeError("could not download ffmpeg; put ffmpeg.exe and ffprobe.exe in " + str(bin_dir))


def report(fix: bool = False) -> int:
    status = check()
    if fix and not (status["ffmpeg"] and status["ffprobe"]):
        fetch_ffmpeg()
        status = check()
    lines = [
        ("ffmpeg", status["ffmpeg"] or "MISSING  -> python -m sunting doctor --fix"),
        ("ffprobe", status["ffprobe"] or "MISSING  -> python -m sunting doctor --fix"),
        ("titles", "ok" if status["titles"] else "MISSING  -> this ffmpeg has no libass (macOS: brew install ffmpeg-full)" if status["ffmpeg"] else "needs ffmpeg"),
        ("opencv", "ok" if status["opencv"] else "MISSING  -> pip install opencv-python numpy"),
        ("whisper", "ok" if status["whisper"] else "off (captions disabled)  -> pip install faster-whisper"),
        ("yt-dlp", "ok" if status["ytdlp"] else "off (Style Lab links disabled)  -> pip install yt-dlp"),
        ("node", status["node"] or "off (Remotion / HyperFrames titles disabled)"),
        ("data folder", status["data"]),
    ]
    for name, value in lines:
        print(f"{name:12} {value}")
    return 0 if status["ready"] else 1
