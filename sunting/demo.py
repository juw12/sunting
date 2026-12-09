"""Sample footage made with ffmpeg, so the editor can be tried (and tested) without a camera."""

from __future__ import annotations

import os
import subprocess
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


def speak(text: str, target: Path) -> bool:
    """Spoken test audio from the Windows voice. Returns False where there is none."""
    if os.name != "nt":
        return False
    script = (
        "Add-Type -AssemblyName System.Speech; "
        "$voice = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        f"$voice.SetOutputToWaveFile('{target}'); $voice.Speak('{text}'); $voice.Dispose()"
    )
    done = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True,
                          creationflags=core.NO_WINDOW)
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
