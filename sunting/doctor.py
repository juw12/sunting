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

# What the app window is doing about a missing ffmpeg, for the start page: "" (nothing), "fetching", or "failed"
# with a note that says what to do by hand.
FETCH = {"state": "", "note": ""}


def have(module: str) -> bool:
    return importlib.util.find_spec(module) is not None


def check() -> dict:
    """What works right now. Used by the CLI and by the app's status strip."""
    # How the fetch stands is read first. The first look at a new ffmpeg takes seconds, and the fetch can end in
    # them: an answer with "ffprobe missing" from before and "nothing being fetched" from after is true of no
    # moment, and the start page stopped asking on it (seen with the released 0.11.1 on an office PC).
    fetch, note = FETCH["state"], FETCH["note"]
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
    try:
        status["titles"] = bool(status["ffmpeg"]) and core.can_burn_titles()
    except OSError:  # it is there but cannot be started this moment: the page gets an answer and asks again
        status["titles"] = False
    # ffmpeg is there and has not answered yet (new on the disk, or held by a scanner for a moment): not a no.
    # The page shows that it is being looked at and asks again (seen twice on a first start).
    status["settling"] = bool(status["ffmpeg"]) and status["ffmpeg"] not in core._TITLES
    status["ready"] = bool(status["ffmpeg"] and status["ffprobe"] and status["opencv"] and status["titles"])
    status["fetch"], status["fetch_note"] = fetch, note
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
            with core.open_url(request, timeout=30) as response:
                resumed = response.status == 206
                with open(archive, "ab" if resumed else "wb") as handle:
                    shutil.copyfileobj(response, handle, 1 << 20)
            with zipfile.ZipFile(archive) as bundle:
                for member in bundle.namelist():
                    leaf = Path(member).name
                    if leaf in ("ffmpeg.exe", "ffprobe.exe"):
                        # Under another name until it is whole: the start page asks for ffmpeg while this runs,
                        # and a program that is still being written cannot be started (seen on a first start).
                        part = bin_dir / (leaf + ".part")
                        part.write_bytes(bundle.read(member))
                        os.replace(part, bin_dir / leaf)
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


def fetch_for_window(echo=print) -> bool:
    """The app window's own fetch. The start page reads FETCH and shows it, instead of a command to type."""
    FETCH.update(state="fetching", note="")
    try:
        fetch_ffmpeg(echo)
    except Exception as error:  # no network, a blocked site, or a system with no download
        FETCH.update(state="failed", note=str(error))
        echo(f"ffmpeg could not be fetched: {error}")
        return False
    FETCH.update(state="", note="")
    return True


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
