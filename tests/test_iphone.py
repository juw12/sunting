"""iPhone 15 Pro footage, checked on synthetic clips built like the phone's files. Run: python -m pytest

The clips (sunting.demo.make_phone) carry what makes a phone clip different from a camera clip: a .MOV with
QuickTime tags (make, model, local time, where it was shot), HEVC 10-bit HDR (HLG in BT.2020), a rotation
flag instead of upright pixels, a frame rate that wobbles, a data track, and ProRes in Apple Log.
They are not real iPhone recordings: no test here says how a real clip looks, only how it is read.
"""

from __future__ import annotations

import json
import subprocess
import threading
from pathlib import Path

import numpy as np
import pytest

from sunting import analyze, color, core, demo, ingest, planner, render, server, style
from test_sunting import ask, frame_count

from conftest import FFMPEG


@pytest.fixture(scope="module")
def phone_footage(home) -> Path:
    """Three phone clips and one camera clip in one folder, a mixed shoot."""
    have = subprocess.run([FFMPEG, "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
    if "libx265" not in have or "prores_ks" not in have:
        pytest.skip("this ffmpeg cannot write HEVC or ProRes test clips")
    folder = demo.make_phone(home / "phone-shoot")
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-t", "4", "-i", "rgbtestsrc=s=640x360:r=25,noise=alls=8:allf=t",
                    "-f", "lavfi", "-t", "4", "-i", "sine=f=330:r=48000", "-c:v", "libx264", "-preset", "ultrafast",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(folder / "C0001.MP4")], check=True)
    return folder


@pytest.fixture(scope="module")
def phone_project(phone_footage) -> dict:
    made = ingest.new_project("phone shoot", str(phone_footage))
    ingest.ingest(made, core.QuietJob())
    analyze.analyze(made, core.QuietJob(), "off", None)
    return made


def clip_named(project: dict, name: str) -> dict:
    return next(clip for clip in project["clips"] if clip["name"] == name)


def tags_of(path: str) -> str:
    """Everything ffprobe can find in a file, as one lower-case text."""
    return json.dumps(core.probe(path)).lower()


# ---------- reading the phone's files
def test_phone_clip_says_which_phone_and_when(phone_project):
    clip = clip_named(phone_project, "IMG_0001.MOV")
    assert clip["camera"] == "iPhone 15 Pro"
    assert clip["created"].startswith("2026-12-07T10:15:00")  # the phone's own local time, not UTC


def test_hdr_clip_is_read_as_hlg_in_the_wide_gamut(phone_project):
    clip = clip_named(phone_project, "IMG_0001.MOV")
    assert clip["vcodec"] == "hevc" and clip["hdr"] is True
    assert clip["transform"] == "hlg"
    assert color.gamut_for(clip["transform"], clip["primaries"]) == "bt2020"


def test_upright_clip_is_upright(phone_project):
    clip = clip_named(phone_project, "IMG_0001.MOV")
    assert (clip["width"], clip["height"]) == (360, 640)  # stored 640x360 with a rotation flag
    assert clip["portrait"] is True
    proxy = core.media_info(clip["proxy"])
    assert proxy["height"] > proxy["width"] and proxy["rotation"] == 0


def test_wobbling_frame_rate_becomes_a_steady_proxy(phone_project):
    clip = clip_named(phone_project, "IMG_0001.MOV")
    assert clip["variable"] is True and clip["steady"] == "30/1"
    proxy = core.media_info(clip["proxy"])
    assert proxy["variable"] is False and proxy["fps"] == 30.0
    assert abs(frame_count(clip["proxy"]) - 120) <= 1  # 4 s at 30 a second
    camera = clip_named(phone_project, "C0001.MP4")
    assert camera["variable"] is False and camera["steady"] == ""


def test_proxy_holds_one_picture_and_one_sound_track(phone_project):
    clip = clip_named(phone_project, "IMG_0001.MOV")
    assert "data" in [stream["codec_type"] for stream in core.probe(clip["path"])["streams"]]  # really in the test clip
    assert sorted(stream["codec_type"] for stream in core.probe(clip["proxy"])["streams"]) == ["audio", "video"]


def test_apple_log_is_recognised_and_normal_video_is_left_alone(phone_project):
    log = clip_named(phone_project, "IMG_0002.MOV")
    assert log["transform"] == "applelog" and log["vcodec"] == "prores"
    assert color.gamut_for(log["transform"], log["primaries"]) == "bt2020"
    normal = clip_named(phone_project, "IMG_0003.MOV")
    assert normal["transform"] == "rec709" and normal["hdr"] is False and round(normal["fps"]) == 60
    assert clip_named(phone_project, "C0001.MP4")["transform"] == "rec709"


def test_sony_colour_reading_is_unchanged():
    assert ingest.transform_for("s-log2") == "slog2"
    assert ingest.transform_for("rec709-xvycc") == "rec709"
    assert ingest.transform_for("hlg") == "hlg"
    assert ingest.transform_for("", "arib-std-b67", "bt2020") == "hlg"
    # ProRes in BT.2020 from another maker, and Apple ProRes HDR, are not Apple Log
    assert ingest.transform_for("", "", "bt2020", "prores", "") == "rec709"
    assert ingest.transform_for("", "arib-std-b67", "bt2020", "prores", "Apple") == "hlg"


# ---------- where a clip was shot stays in the clip
def test_location_never_leaves_the_phone_clip(phone_project):
    clip = clip_named(phone_project, "IMG_0001.MOV")
    assert "iso6709" in tags_of(clip["path"])  # the test clip really carries a place
    saved = (core.project_dir(phone_project["id"]) / "project.json").read_text(encoding="utf-8")
    assert "1.2345" not in saved and "ISO6709" not in saved
    proxy_tags = tags_of(clip["proxy"])
    assert "1.2345" not in proxy_tags and "iso6709" not in proxy_tags and "iphone" not in proxy_tags


# ---------- colour
def test_apple_log_curve_follows_apples_published_formula():
    def level(signal: float) -> float:  # a signal 0..1 on video levels, as the full-range code the decoder gets
        return (signal * 876.0 + 64.0) / 1023.0

    assert abs(float(color.applelog_to_linear(level(0.4883))) - 0.18) < 0.001  # middle grey sits at 48.8 %
    assert float(color.applelog_to_linear(level(0.1505))) < 0.0005  # black sits at 15 %
    assert abs(float(color.applelog_to_linear(level(1.0))) - 12.0) < 0.05  # the top of the curve is 12x white
    steps = color.applelog_to_linear(np.array([level(s) for s in np.linspace(0.16, 1.0, 50)]))
    assert np.all(np.diff(steps) > 0)  # brighter in, brighter out


def test_apple_log_gets_a_table_like_the_camera_log_curves(home):
    table = color.lut_file("applelog", "bt2020")
    assert table is not None and table.name.startswith("applelog-bt2020") and table.stat().st_size > 100000
    assert color.filters("applelog", "bt2020")
    grey = color.grey_table("applelog")
    assert grey is not None and grey[16] < 8 and 90 < grey[round((0.4883 * 876 + 64) / 1023 * 255)] < 140


def test_every_phone_colour_gives_a_picture(phone_project):
    look = style.get_style("founder-pov")
    for name in ("IMG_0001.MOV", "IMG_0002.MOV", "IMG_0003.MOV"):
        clip = clip_named(phone_project, name)
        graded = style.preview_still(clip["proxy"], 1.0, look, clip["transform"], graded=True, primaries=clip.get("primaries", ""))
        assert graded[:2] == b"\xff\xd8"
        assert Path(clip["thumb"]).stat().st_size > 500


# ---------- a whole video from phone and camera clips together
@pytest.fixture(scope="module")
def phone_planned(phone_project) -> dict:
    look = style.get_style("founder-pov")
    template = planner.get_template("montage")
    params = {"title": "phone day", "target": 4}
    phone_project["style"], phone_project["template"], phone_project["params"] = look["id"], template["id"], params
    phone_project["edl"] = planner.plan(phone_project, look, template, params)
    core.save_project(phone_project)
    return phone_project


@pytest.mark.parametrize("mode,size", [("preview", (540, 960)), ("final", (360, 640))])
def test_mixed_shoot_renders_frame_exact_from_proxies_and_from_the_phone_files(phone_planned, mode, size):
    if mode == "final":  # read the phone's own files, at a small frame so the test stays quick
        phone_planned = json.loads(json.dumps(phone_planned))
        phone_planned["edl"].update(width=size[0], height=size[1])
    edl = phone_planned["edl"]
    used = {beat["clip"] for beat in edl["beats"] if beat.get("clip")}
    names = {clip["name"] for clip in phone_planned["clips"] if clip["id"] in used}
    assert names & {"IMG_0001.MOV", "IMG_0002.MOV", "IMG_0003.MOV"}, names  # phone clips are in the cut
    made = render.render(phone_planned, style.get_style("founder-pov"), core.QuietJob(), mode, "builtin")
    want = sum(render.frames(beat, edl["fps"]) for beat in edl["beats"] if beat.get("enabled", True))
    info = core.media_info(made["path"])
    assert frame_count(made["path"]) == want
    assert (info["width"], info["height"]) == size
    assert abs(info["duration"] - want / edl["fps"]) < 0.1
    written = tags_of(made["path"])
    assert "1.2345" not in written and "iso6709" not in written and "iphone" not in written


# ---------- correcting the colour by hand
def test_colour_can_be_corrected_on_the_footage_page(phone_planned):
    web = server.make_server(0)
    threading.Thread(target=web.serve_forever, daemon=True).start()
    port = web.server_address[1]
    try:
        project_id = phone_planned["id"]
        clip = clip_named(phone_planned, "IMG_0002.MOV")
        reply, payload = ask(port, "POST", f"/api/project/{project_id}/transform", body={"clip": clip["id"], "transform": "rec709"})
        assert reply.status == 200
        seen = next(c for c in json.loads(payload)["clips"] if c["id"] == clip["id"])
        assert seen["transform"] == "rec709" and "path" not in seen
        reply, _ = ask(port, "POST", f"/api/project/{project_id}/transform", body={"clip": clip["id"], "transform": "x; rm"})
        assert reply.status == 400
        reply, _ = ask(port, "POST", f"/api/project/{project_id}/transform", body={"clip": "nope", "transform": "hlg"})
        assert reply.status == 400
        ingest.ingest(core.load_project(project_id), core.QuietJob())  # reading the folder again keeps the correction
        assert clip_named(core.load_project(project_id), "IMG_0002.MOV")["transform"] == "rec709"
    finally:
        web.shutdown()
        web.server_close()


def test_a_clips_still_stays_up_while_its_colour_is_corrected(phone_project, monkeypatch):
    clip = clip_named(phone_project, "IMG_0002.MOV")
    thumb = Path(clip["thumb"])
    assert thumb.exists()
    there_while_drawing = []
    real = core.ffmpeg

    def watched(args, *more, **named):
        there_while_drawing.append(thumb.exists())
        return real(args, *more, **named)

    monkeypatch.setattr(core, "ffmpeg", watched)
    changed = dict(clip, transform="rec709")
    ingest.refresh_thumb(changed)
    assert there_while_drawing == [True]  # the old still was still there while the new one was drawn
    assert thumb.exists() and thumb.stat().st_size > 500
    assert not list(thumb.parent.glob("*.new.*"))
    ingest.refresh_thumb(clip)  # back to the clip's own colour for the tests that follow
