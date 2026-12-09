"""Shared fixtures: a throwaway data folder and a tiny synthetic shoot, made once per test run."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

from sunting import core

# Find ffmpeg with the real data folder first, then point Sunting at a temporary one so tests never
# touch real projects.
try:
    FFMPEG = core.tool("ffmpeg")
except core.ToolMissing:
    FFMPEG = shutil.which("ffmpeg") or ""
if FFMPEG:
    os.environ["PATH"] = str(Path(FFMPEG).parent) + os.pathsep + os.environ.get("PATH", "")
HOME = Path(tempfile.mkdtemp(prefix="sunting-test-"))
os.environ["SUNTING_HOME"] = str(HOME)

SIDECAR = """<?xml version="1.0" encoding="UTF-8"?>
<NonRealTimeMeta xmlns="urn:schemas-professionalDisc:nonRealTimeMeta:ver.2.00">
  <CreationDate value="2026-12-07T09:30:00+08:00"/>
  <Device manufacturer="Sony" modelName="ILCE-6400" serialNo="0"/>
  <AcquisitionRecord><Group name="CameraUnitMetadataSet">
    <Item name="CaptureGammaEquation" value="{gamma}"/>
    <Item name="CaptureColorPrimaries" value="rec709"/>
  </Group></AcquisitionRecord>
</NonRealTimeMeta>
"""

# name, picture source (ffmpeg lavfi), sound (ffmpeg lavfi), gamma written in the sidecar
CLIPS = [
    ("C0001.MP4", "testsrc2=s=640x360:r=25", "anullsrc=r=48000:cl=stereo", "rec709"),
    ("C0002.MP4", "smptebars=s=640x360:r=25,noise=alls=12:allf=t", "anullsrc=r=48000:cl=stereo", "rec709"),
    ("C0003.MP4", "testsrc2=s=640x360:r=25,gblur=sigma=14,eq=brightness=-0.35", "anullsrc=r=48000:cl=stereo", "rec709"),
    ("C0004.MP4", "testsrc=s=640x360:r=25", "anullsrc=r=48000:cl=stereo", "s-log2"),
    ("C0005.MP4", "rgbtestsrc=s=640x360:r=25,noise=alls=8:allf=t", "sine=f=220:r=48000", "rec709"),
]
SECONDS = 4


@pytest.fixture(scope="session", autouse=True)
def home():
    if not FFMPEG:
        pytest.skip("ffmpeg is not installed: python -m sunting doctor --fix")
    yield HOME
    shutil.rmtree(HOME, ignore_errors=True)


@pytest.fixture(scope="session")
def footage(home) -> Path:
    folder = home / "shoot"
    folder.mkdir()
    for name, picture, sound, gamma in CLIPS:
        subprocess.run(
            [FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-t", str(SECONDS), "-i", picture, "-f", "lavfi", "-t", str(SECONDS),
             "-i", sound, "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
             str(folder / name)],
            check=True,
        )
        (folder / (Path(name).stem + "M01.XML")).write_text(SIDECAR.format(gamma=gamma), encoding="utf-8")
    return folder


@pytest.fixture(scope="session")
def project(footage) -> dict:
    """The shoot, read and analysed (speech recognition off, so no model download)."""
    from sunting import analyze, ingest

    made = ingest.new_project("test shoot", str(footage))
    ingest.ingest(made, core.QuietJob())
    analyze.analyze(made, core.QuietJob(), "off", None)
    return made


@pytest.fixture(scope="session")
def planned(project) -> dict:
    from sunting import planner, style

    look = style.get_style("founder-pov")
    template = planner.get_template("day-diary")
    params = {"day": "7", "title": "test hook", "outro": "bye", "target": 12}
    project["style"], project["template"], project["params"] = look["id"], template["id"], params
    project["edl"] = planner.plan(project, look, template, params)
    core.save_project(project)
    return project
