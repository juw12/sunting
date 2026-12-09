"""Sample footage made with ffmpeg, so the editor can be tried (and tested) without a camera."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from . import core

LINES = [
    "Day twelve. Today we finally ship the first version to three real customers.",
    "The hardest part was not the code. It was deciding what to leave out.",
    "The hardest part was not the code. It was deciding what to leave out.",
    "Tomorrow I call every one of them and ask what broke.",
]

SIDECAR = """<?xml version="1.0" encoding="UTF-8"?>
<NonRealTimeMeta xmlns="urn:schemas-professionalDisc:nonRealTimeMeta:ver.2.00">
 <CreationDate value="2026-12-07T09:30:00+07:00"/>
 <Device manufacturer="Sony" modelName="ILCE-6400" serialNo="0"/>
 <AcquisitionRecord><Group name="CameraUnitMetadataSet">
  <Item name="CaptureGammaEquation" value="{gamma}"/>
  <Item name="CaptureColorPrimaries" value="rec709"/>
 </Group></AcquisitionRecord>
</NonRealTimeMeta>
"""


def powershell() -> str:
    """Windows PowerShell by its full path, so a program started with a short PATH still finds it."""
    known = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    return str(known) if known.exists() else "powershell"


def speak(text: str, target: Path) -> bool:
    """Spoken test audio from the system's own voice (Windows, macOS). Returns False where there is none or
    it cannot be started."""
    if sys.platform == "darwin":
        try:  # say is part of macOS; a .wav name with a data format writes a plain 16-bit WAV
            done = subprocess.run(["/usr/bin/say", "-o", str(target), "--data-format=LEI16@22050", text],
                                  capture_output=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired):
            return False
        return done.returncode == 0 and target.exists() and target.stat().st_size > 2000
    if os.name != "nt":
        return False
    script = (
        "Add-Type -AssemblyName System.Speech; "
        "$voice = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        f"$voice.SetOutputToWaveFile('{target}'); $voice.Speak('{text}'); $voice.Dispose()"
    )
    try:
        done = subprocess.run([powershell(), "-NoProfile", "-Command", script], capture_output=True,
                              creationflags=core.NO_WINDOW)
    except OSError:  # no PowerShell to start: the caller falls back to tone bursts
        return False
    return done.returncode == 0 and target.exists() and target.stat().st_size > 2000


def make(folder: str | Path, size: str = "1920x1080") -> Path:
    """Write eight short clips: five scenery shots (one blurred, one log gamma) and three talking clips."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    video = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p"]
    audio = ["-c:a", "aac", "-b:a", "128k", "-ar", "48000"]
    scenes = [
        ("C0001", f"testsrc2=s={size}:r=25", ""),
        ("C0002", f"mandelbrot=s={size}:r=25", ""),
        ("C0003", f"life=s={size}:r=25:mold=10:ratio=0.1:death_color=#C83232:life_color=#00ff00,scale={size.replace('x', ':')}:flags=neighbor", ""),
        ("C0004", f"testsrc2=s={size}:r=25", ",gblur=sigma=12"),
        ("C0005", f"mandelbrot=s={size}:r=25:start_scale=1.5", ",eq=contrast=0.5:saturation=0.4"),
    ]
    for name, source, extra in scenes:
        target = folder / f"{name}.MP4"
        if target.exists():
            continue
        core.ffmpeg(
            ["-f", "lavfi", "-t", "7", "-i", source, "-f", "lavfi", "-t", "7", "-i", "anoisesrc=c=pink:a=0.02:r=48000",
             "-vf", f"format=yuv420p{extra}", *video, *audio, str(target)]
        )
    (folder / "C0005M01.XML").write_text(SIDECAR.format(gamma="s-log2"), encoding="utf-8")
    (folder / "C0001M01.XML").write_text(SIDECAR.format(gamma="rec709-xvycc"), encoding="utf-8")
    spoken = [LINES[0], LINES[1] + " " + LINES[2], LINES[3]]
    for number, text in enumerate(spoken, 6):
        target = folder / f"C{number:04d}.MP4"
        if target.exists():
            continue
        voice = folder / f"voice{number}.wav"
        picture = ["-f", "lavfi", "-i", f"smptehdbars=s={size}:r=25"]
        if speak(text, voice):
            core.ffmpeg([*picture, "-i", str(voice), "-af", "adelay=600:all=1,apad=pad_dur=1.2", "-shortest",
                         "-vf", "format=yuv420p", *video, *audio, str(target)])
            voice.unlink()
        else:
            # No system voice: tone bursts stand in for speech so the cut logic still has something to find.
            bursts = "sine=f=220:r=48000,volume='if(lt(mod(t,3),2),0.5,0)':eval=frame"
            core.ffmpeg([*picture, "-f", "lavfi", "-t", "8", "-i", bursts, "-shortest",
                         "-vf", "format=yuv420p", *video, *audio, str(target)])
    return folder


PHONE_PLACE = "+01.2345+103.8765+012.000/"  # a made-up place, written the way a phone writes where a clip was shot


def make_phone(folder: str | Path, size: str = "640x360") -> Path:
    """Three clips built like an iPhone 15 Pro's files, for trying and testing without a phone.

    IMG_0001.MOV: HDR video (HEVC 10-bit, HLG in BT.2020) held upright, so it is stored lying down with a
    rotation flag; its frame times wobble and it has a data track. IMG_0002.MOV: ProRes 422 HQ in Apple Log.
    IMG_0003.MOV: normal video at 60 frames a second. All three carry the phone's QuickTime tags, a place
    included. They are test patterns, not recordings: they show how a phone clip is read, not how it looks.
    """
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    apple = ["-movflags", "use_metadata_tags", "-metadata", "com.apple.quicktime.make=Apple",
             "-metadata", "com.apple.quicktime.model=iPhone 15 Pro", "-metadata", "com.apple.quicktime.software=17.1",
             "-metadata", "com.apple.quicktime.creationdate=2026-12-07T10:15:00+0700",
             "-metadata", f"com.apple.quicktime.location.ISO6709={PHONE_PLACE}"]
    sound = ["-f", "lavfi", "-t", "4", "-i", "sine=f=330:r=48000"]
    hdr = "log-level=error:colorprim=bt2020:transfer=arib-std-b67:colormatrix=bt2020nc"
    if not (folder / "IMG_0001.MOV").exists():
        flat = folder / "flat.mov"
        core.ffmpeg(["-f", "lavfi", "-t", "4", "-i", f"testsrc2=s={size}:r=30", *sound,
                     "-vf", "setpts='(N+0.2*sin(N*1.7))/30/TB'", "-fps_mode", "passthrough",
                     "-video_track_timescale", "600", "-c:v", "libx265", "-preset", "ultrafast", "-x265-params", hdr,
                     "-tag:v", "hvc1", "-pix_fmt", "yuv420p10le", "-color_primaries", "bt2020",
                     "-color_trc", "arib-std-b67", "-colorspace", "bt2020nc", "-c:a", "aac", "-shortest", str(flat)])
        core.ffmpeg(["-display_rotation", "90", "-i", str(flat), "-map", "0", "-c", "copy",
                     "-timecode", "00:00:00:00", *apple, str(folder / "IMG_0001.MOV")])
        flat.unlink()
    if not (folder / "IMG_0002.MOV").exists():
        core.ffmpeg(["-f", "lavfi", "-t", "4", "-i", f"smptebars=s={size}:r=30", *sound,
                     "-vf", "setparams=color_primaries=bt2020:color_trc=bt709:colorspace=bt2020nc", "-c:v", "prores_ks",
                     "-profile:v", "3", "-pix_fmt", "yuv422p10le",
                     # The colour tags twice: older ffmpeg takes them from these options, newer from the filter.
                     # All three are stated (a plain transfer, as the clip is not HDR): with one missing, older
                     # ffmpeg writes its own guess of all three into the file.
                     "-color_primaries", "bt2020", "-color_trc", "bt709", "-colorspace", "bt2020nc",
                     "-c:a", "pcm_s16le", "-shortest", *apple,
                     str(folder / "IMG_0002.MOV")])
    if not (folder / "IMG_0003.MOV").exists():
        core.ffmpeg(["-f", "lavfi", "-t", "4", "-i", f"testsrc=s={size}:r=60", *sound,
                     "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-color_primaries", "bt709",
                     "-color_trc", "bt709", "-colorspace", "bt709", "-c:a", "aac", "-shortest", *apple,
                     str(folder / "IMG_0003.MOV")])
    return folder
