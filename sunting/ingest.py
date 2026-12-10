"""Find camera clips, read their metadata (incl. Sony sidecar XML) and make proxies."""

from __future__ import annotations

import hashlib
import os
import re
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path

from . import color, core

VIDEO_EXT = {".mp4", ".mov", ".mts", ".m2ts", ".m4v", ".mkv"}
PROXY_HEIGHT = 540


def clip_id(path: Path) -> str:
    stat = path.stat()
    return hashlib.sha1(f"{path.name}|{stat.st_size}|{int(stat.st_mtime)}".encode()).hexdigest()[:10]


EMBEDDED_WINDOW = 256 * 1024


def embedded_xml(path: Path) -> str:
    """The same XML that Sony writes as a sidecar is also stored inside the MP4, near its end.

    This keeps the camera model and picture profile known when only the MP4 was copied off the card.
    """
    size = path.stat().st_size
    with open(path, "rb") as handle:
        chunks = []
        if size > EMBEDDED_WINDOW:
            handle.seek(size - EMBEDDED_WINDOW)
            chunks.append(handle.read(EMBEDDED_WINDOW))
            handle.seek(0)
        chunks.append(handle.read(EMBEDDED_WINDOW))
    for chunk in chunks:
        start = chunk.find(b"<NonRealTimeMeta")
        end = chunk.find(b"</NonRealTimeMeta>", start)
        if start >= 0 and end > start:
            return chunk[start:end + len(b"</NonRealTimeMeta>")].decode("utf-8", "replace")
    return ""


def read_sidecar(path: Path) -> dict:
    """Sony XAVC S writes C0001M01.XML next to C0001.MP4 with camera model and gamma."""
    sidecar = path.with_name(path.stem + "M01.XML")
    try:
        if sidecar.exists():
            tree = ET.parse(sidecar)
        else:
            text = embedded_xml(path)
            if not text:
                return {}
            tree = ET.ElementTree(ET.fromstring(text))
    except (ET.ParseError, OSError):
        return {}
    found = {}
    for node in tree.iter():
        tag = node.tag.rsplit("}", 1)[-1]
        if tag == "Device":
            found["camera"] = node.get("modelName", "")
        elif tag == "CreationDate":
            found["created"] = node.get("value", "")
        elif tag == "Item" and node.get("name") == "CaptureGammaEquation":
            found["gamma"] = node.get("value", "")
        elif tag == "Item" and node.get("name") == "CaptureColorPrimaries":
            found["primaries"] = node.get("value", "")
    return found


# The 16-byte labels a Sony camera writes after tag 0x3210 in its timed data track. Only labels read off real files are listed.
RTMD_GAMMA = {
    bytes.fromhex("060e2b34040101060e06040101010508"): "s-log2",  # ILCE-7SM2, picture profile with S-Log2
}


def gamma_from_packet(packet: bytes) -> str:
    at = packet.find(b"\x32\x10\x00\x10")  # tag 0x3210 (capture gamma), 16 bytes long
    return RTMD_GAMMA.get(packet[at + 4:at + 20], "") if at >= 0 else ""


def realtime_gamma(path: Path) -> str:
    """Some Sony bodies (an a7S II from 2015, for one) name the camera in the XML but leave the picture profile out.

    It is still in the first packet of the camera's timed data track.
    """
    with tempfile.TemporaryDirectory(prefix="sunting-rtmd-") as folder:
        first = Path(folder) / "first.bin"
        try:
            core.ffmpeg(["-i", str(path), "-map", "0:d:0", "-c", "copy", "-frames:d", "1", "-f", "data", str(first)])
            return gamma_from_packet(first.read_bytes())
        except (RuntimeError, OSError):  # no data track
            return ""


TRANSFORM_IDS = ("rec709", "slog2", "slog3", "hlg", "applelog")


def transform_for(gamma: str, transfer: str = "", primaries: str = "", vcodec: str = "", make: str = "") -> str:
    """Which input transform a clip needs before grading.

    Sony clips say it in the sidecar's gamma. iPhone clips say it in the stream's colour tags: HDR video is
    HLG in BT.2020 (Dolby Vision 8.4 rides on top of it). Apple Log has no transfer tag of its own, so it is
    inferred: an Apple ProRes clip in BT.2020 that is not HLG or PQ. The Footage page lets you correct it.
    """
    text = (gamma or "").lower()
    if "s-log2" in text or "slog2" in text:
        return "slog2"
    if "s-log3" in text or "slog3" in text:
        return "slog3"
    if "hlg" in text or transfer == "arib-std-b67":
        return "hlg"
    if (make or "").lower() == "apple" and vcodec == "prores" and primaries == "bt2020" and transfer != "smpte2084":
        return "applelog"
    return "rec709"


def scan(folder: str | Path) -> list[Path]:
    folder = Path(folder)
    if folder.is_file():
        return [folder] if folder.suffix.lower() in VIDEO_EXT else []
    if not folder.is_dir():
        raise FileNotFoundError(f"folder not found: {folder}")
    return sorted(p for p in folder.rglob("*") if p.suffix.lower() in VIDEO_EXT and p.is_file())


# Where cameras keep video on a card. A Sony a6400 writes XAVC S to PRIVATE/M4ROOT/CLIP; DCIM/100MSDCF on the same
# card holds its photos (Sony's Help Guide for the ILCE-6400, "Importing images to the computer"). Sony's plain MP4
# lies one folder deep (MP_ROOT/100ANV01), and so does DCIM, which is looked at last, for phones and other cameras.
CARD_FOLDERS = (("PRIVATE/M4ROOT/CLIP", "Sony XAVC S"), ("PRIVATE/AVCHD/BDMV/STREAM", "Sony AVCHD"), ("MP_ROOT", "Sony MP4"), ("DCIM", "camera"))


def card_roots() -> list[Path]:
    """The places a camera card can show up on this computer. SUNTING_CARD_ROOTS, joined like PATH, replaces them."""
    given = os.environ.get("SUNTING_CARD_ROOTS")
    if given is not None:
        return [Path(part) for part in given.split(os.pathsep) if part]
    if sys.platform == "win32":
        import ctypes
        import string

        kernel = ctypes.windll.kernel32
        mask = kernel.GetLogicalDrives()
        letters = [letter for bit, letter in enumerate(string.ascii_uppercase) if mask >> bit & 1]
        # 2 is a removable drive, 3 a fixed one (some card readers say so). Network and disc drives can take long.
        return [Path(letter + ":\\") for letter in letters if kernel.GetDriveTypeW(letter + ":\\") in (2, 3)]
    if sys.platform == "darwin":
        return sorted(Path("/Volumes").glob("*"))
    return sorted(Path("/media").glob("*/*")) + sorted(Path("/run/media").glob("*/*"))


def card_clips(folder: Path, deep: bool) -> list[Path]:
    folders = [folder] + ([sub for sub in sorted(folder.iterdir()) if sub.is_dir()] if deep else [])
    return [p for one in folders for p in sorted(one.iterdir()) if p.suffix.lower() in VIDEO_EXT and not p.name.startswith(".") and p.is_file()]


def find_cards(roots: list[Path] | None = None) -> list[dict]:
    """Camera cards (or copies of one) with video on them, newest first: the folder to read, how many clips, the newest."""
    found = []
    for root in card_roots() if roots is None else roots:
        for sub, kind in CARD_FOLDERS:
            folder = Path(root) / sub
            try:
                clips = card_clips(folder, deep=sub in ("MP_ROOT", "DCIM")) if folder.is_dir() else []
                newest = max((clip.stat().st_mtime for clip in clips), default=0.0)
            except OSError:
                continue  # a card pulled out, or a drive that does not answer
            if clips:
                found.append({"path": str(folder), "kind": kind, "clips": len(clips), "at": newest,
                              "newest": time.strftime("%Y-%m-%d %H:%M", time.localtime(newest))})
    return sorted(found, key=lambda card: card["at"], reverse=True)


# The folder a camera keeps its video in is called the same on every card (CLIP, STREAM, 100ANV01, 100APPLE),
# so it is no name for a project: every card read with the name left empty was called "CLIP".
CAMERA_FOLDER = re.compile(r"^(CLIP|STREAM|MP_ROOT|DCIM|\d{3}[A-Z0-9_]{5})$", re.IGNORECASE)


def default_name(folder: str | Path) -> str:
    """The name of a project nobody named: the folder's own, or for a camera's folder the day of its newest clip."""
    folder = Path(folder)
    if not CAMERA_FOLDER.match(folder.name):
        return folder.name
    try:
        newest = max((clip.stat().st_mtime for clip in scan(folder)), default=0.0)
    except OSError:
        newest = 0.0
    name = "Card " + time.strftime("%Y-%m-%d", time.localtime(newest)) if newest else "Card"
    taken = {project["name"] for project in core.list_projects()}
    unique, counter = name, 2
    while unique in taken:
        unique = f"{name} ({counter})"
        counter += 1
    return unique


def describe(path: Path) -> dict:
    info = core.media_info(path)
    if not info["has_video"]:
        raise ValueError(f"no video stream in {path.name}")
    side = read_sidecar(path)
    gamma = side.get("gamma", "") or (realtime_gamma(path) if side.get("camera") else "")
    transfer = info.get("transfer", "")
    phone = (info.get("make", "") or "").lower() == "apple"
    return {
        "id": clip_id(path),
        "name": path.name,
        "path": str(path),
        "duration": round(info["duration"], 3),
        "width": info["width"],
        "height": info["height"],
        "fps": info["fps"],
        "vcodec": info["vcodec"],
        "bitrate": info["bitrate"],
        "has_audio": info["has_audio"],
        "created": side.get("created") or info["created"]
        or time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(path.stat().st_mtime)),
        "camera": side.get("camera") or info.get("model", ""),
        "gamma": gamma,
        # A phone has no sidecar: its colour space is what the stream says. A Sony clip keeps the sidecar's.
        "primaries": side.get("primaries", "") or (info.get("primaries", "") if phone else ""),
        "transform": transform_for(gamma, transfer, info.get("primaries", ""), info["vcodec"], info.get("make", "")),
        "hdr": transfer in ("arib-std-b67", "smpte2084"),
        "portrait": info["height"] > info["width"],
        "variable": bool(info.get("variable")),
        "steady": info.get("steady", ""),
    }


def write_thumb(clip: dict, proxy: Path | str, target: Path) -> None:
    """One still of the clip, a third of the way in, in the colour the clip is read as."""
    core.ffmpeg(
        [
            "-ss", f"{clip['duration'] / 3:.2f}", "-i", str(proxy),
            "-frames:v", "1", "-q:v", "4",
            "-vf", ",".join(["scale=-2:270", *color.filters(clip["transform"], clip.get("primaries", ""))]), str(target),
        ]
    )


def refresh_thumb(clip: dict) -> None:
    """Draw the clip's still again (its colour was changed). The old one stays until the new one is whole,
    so the page never asks for a picture that is not there."""
    thumb = Path(clip["thumb"])
    fresh = thumb.with_name(thumb.stem + ".new" + thumb.suffix)
    write_thumb(clip, clip["proxy"], fresh)
    os.replace(fresh, thumb)


def make_proxy(clip: dict, folder: Path) -> None:
    """A small H.264 copy for fast analysis and preview, one thumbnail and a 16 kHz mono WAV.

    The proxy has a constant frame rate (phones record a variable one), is upright (ffmpeg applies the
    phone's rotation), holds the first picture and sound track only (phones add data tracks) and carries
    none of the source's tags, so where a clip was shot never travels into a render.
    """
    proxy = folder / "proxies" / f"{clip['id']}.mp4"
    thumb = folder / "thumbs" / f"{clip['id']}.jpg"
    wav = folder / "audio" / f"{clip['id']}.wav"
    for path in (proxy, thumb, wav):
        path.parent.mkdir(parents=True, exist_ok=True)
    if not proxy.exists():
        audio = ["-c:a", "aac", "-b:a", "128k", "-ac", "2"] if clip["has_audio"] else ["-an"]
        core.ffmpeg(
            [
                "-i", clip["path"],
                "-map", "0:v:0", "-map", "0:a:0?", "-dn", "-sn", "-map_metadata", "-1", "-map_chapters", "-1",
                "-vf", f"scale=-2:{PROXY_HEIGHT}" + (f",fps={clip['steady']}" if clip.get("steady") else ""),
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "25", "-pix_fmt", "yuv420p",
                "-g", "12", *audio, "-movflags", "+faststart", str(proxy),
            ]
        )
    if not thumb.exists():
        write_thumb(clip, proxy, thumb)
    if clip["has_audio"] and not wav.exists():
        core.ffmpeg(["-i", str(proxy), "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(wav)])
    clip["proxy"] = str(proxy)
    clip["thumb"] = str(thumb)
    clip["wav"] = str(wav) if clip["has_audio"] else ""


def new_project(name: str, footage: str) -> dict:
    base = core.slugify(name)
    project_id = base
    counter = 2
    while (core.projects_dir() / project_id).exists():
        project_id = f"{base}-{counter}"
        counter += 1
    project = {
        "id": project_id,
        "name": name.strip() or project_id,
        "footage": str(footage),
        "clips": [],
        "style": "founder-pov",
        "template": "day-diary",
        "params": {},
        "edl": None,
        "renders": [],
        "created": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    core.save_project(project)
    return project


def ingest(project: dict, job: core.Job) -> dict:
    """Add every new clip in the footage folder to the project. Existing clips are kept."""
    folder = core.project_dir(project["id"])
    paths = scan(project["footage"])
    if not paths:
        raise FileNotFoundError(f"no video files in {project['footage']}")
    known = {clip["id"]: clip for clip in project["clips"]}
    clips = []
    for index, path in enumerate(paths):
        job.update(index / len(paths) * 0.98, f"reading {path.name} ({index + 1}/{len(paths)})")
        try:
            clip = known.get(clip_id(path)) or describe(path)
            make_proxy(clip, folder)
        except (RuntimeError, ValueError, KeyError) as error:
            print(f"skipped {path.name}: {error}", flush=True)
            continue
        clips.append(clip)
    if not clips:
        raise RuntimeError("no clip could be read")
    project["clips"] = sorted(clips, key=lambda c: (c["created"], c["name"]))
    core.save_project(project)
    return {"clips": len(clips), "skipped": len(paths) - len(clips)}
