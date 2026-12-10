"""What Sunting promises, checked on a tiny synthetic shoot. Run: python -m pytest"""

from __future__ import annotations

import http.client
import json
import subprocess
import threading
import time
from pathlib import Path

import numpy as np
import pytest

import sunting
from sunting import analyze, color, core, engines, ingest, planner, render, server, style


def frame_count(path: str) -> int:
    out = subprocess.run(
        [core.tool("ffprobe"), "-v", "error", "-count_frames", "-select_streams", "v", "-show_entries",
         "stream=nb_read_frames", "-of", "csv=p=0", path], capture_output=True, text=True, check=True,
    ).stdout
    return int(out.strip())


# ---------- reading the camera's files
def test_sidecar_gives_camera_and_colour(footage):
    found = ingest.read_sidecar(footage / "C0004.MP4")
    assert found["camera"] == "ILCE-6400"
    assert found["gamma"] == "s-log2"
    assert ingest.transform_for(found["gamma"]) == "slog2"
    assert ingest.transform_for("rec709-xvycc") == "rec709"
    assert ingest.transform_for("", "arib-std-b67") == "hlg"


def test_ingest_makes_a_proxy_and_thumbnail_for_every_clip(project):
    assert len(project["clips"]) == 5
    for clip in project["clips"]:
        assert Path(clip["proxy"]).is_file()
        assert abs(clip["duration"] - 4) < 0.3
        assert clip["camera"] == "ILCE-6400"
    thumbs = list((core.project_dir(project["id"]) / "thumbs").glob("*.jpg"))
    assert len(thumbs) == 5
    assert {clip["transform"] for clip in project["clips"]} == {"rec709", "slog2"}


# ---------- judging the footage
def test_blurred_dark_clip_scores_lowest(project):
    scores = {clip["name"]: clip["score"] for clip in project["clips"]}
    assert min(scores, key=scores.get) == "C0003.MP4"
    assert scores["C0003.MP4"] < 0.6 * sorted(scores.values())[len(scores) // 2]


def test_spoken_lines_split_on_full_stops_and_pauses():
    words = [
        {"s": 0.0, "e": 0.3, "w": "Day"}, {"s": 0.3, "e": 0.6, "w": "twelve."},
        {"s": 0.7, "e": 1.0, "w": "We"}, {"s": 1.0, "e": 1.3, "w": "ship"},
        {"s": 2.4, "e": 2.7, "w": "today"},
    ]
    lines = analyze.sentences(words)
    assert [line["text"] for line in lines] == ["Day twelve.", "We ship", "today"]


def test_repeated_line_keeps_the_last_take():
    takes = [
        {"s": 0, "e": 2, "text": "The hardest part was not the code"},
        {"s": 3, "e": 5, "text": "The hardest part was not the code."},
        {"s": 6, "e": 8, "text": "It was deciding what to leave out."},
    ]
    kept = analyze.drop_retakes(takes)
    assert [take["s"] for take in kept] == [3, 6]
    assert takes[0]["retake"] is True


# ---------- planning the edit
def test_plan_leaves_out_the_weak_clip_and_follows_the_template(planned):
    edl = planned["edl"]
    beats = edl["beats"]
    names = {clip["id"]: clip["name"] for clip in planned["clips"]}
    used = {names[beat["clip"]] for beat in beats if beat.get("clip")}
    assert "C0003.MP4" not in used
    assert any(beat["type"] == "card" and "7" in beat["text"] for beat in beats)
    assert beats[0].get("role") == "hook" and beats[0]["title"]["text"] == "test hook"
    assert (edl["width"], edl["height"]) == (1080, 1920)


def test_every_cut_stays_inside_its_clip_and_the_video_is_not_too_long(planned):
    lengths = {clip["id"]: clip["duration"] for clip in planned["clips"]}
    for beat in planned["edl"]["beats"]:
        assert beat["reason"]
        if beat.get("clip"):
            assert 0 <= beat["in"] < beat["out"] <= lengths[beat["clip"]] + 0.05
    summary = planner.summary(planned["edl"])
    assert 0 < summary["seconds"] <= 12 * 1.15


def test_templates_and_styles_are_all_usable():
    assert {t["id"] for t in planner.TEMPLATES} == {"day-diary", "week-recap", "montage", "talking-point"}
    for look in style.all_styles():
        merged = style.merged(look)
        assert merged["grade"] and merged["text"]["font"]
        assert all(isinstance(part, str) for part in style.look_filters(merged, 540, 960))


# ---------- rendering
def test_render_has_every_frame_sound_and_the_right_size(planned):
    look = style.get_style("founder-pov")
    made = render.render(planned, look, core.QuietJob(), "preview", "builtin")
    edl = planned["edl"]
    want = sum(render.frames(beat, edl["fps"]) for beat in edl["beats"] if beat.get("enabled", True))
    info = core.media_info(made["path"])
    assert frame_count(made["path"]) == want  # no dropped frames: picture and sound stay in step
    assert (info["width"], info["height"]) == (540, 960)
    assert info["has_audio"]
    assert abs(info["duration"] - want / edl["fps"]) < 0.1
    assert made["titles"] >= 2


def test_a_dropped_beat_shortens_the_render(planned):
    look = style.get_style("founder-pov")
    edl = planned["edl"]
    last = [beat for beat in edl["beats"] if beat.get("enabled", True)][-1]
    last["enabled"] = False
    try:
        made = render.render(planned, look, core.QuietJob(), "preview", "builtin")
        want = sum(render.frames(beat, edl["fps"]) for beat in edl["beats"] if beat.get("enabled", True))
        assert frame_count(made["path"]) == want
    finally:
        last["enabled"] = True


def test_timeline_marks_use_whole_frames():
    edl = {"fps": 25, "beats": [
        {"type": "card", "dur": 1.513, "text": "Day 1", "sub": ""},
        {"type": "broll", "clip": "a", "in": 0.0, "out": 0.71, "title": {"text": "hello", "dur": 2.5}},
    ]}
    marks = render.timeline(edl, style.get_style("founder-pov"))
    assert marks["seconds"] == pytest.approx((38 + 18) / 25)
    assert marks["titles"][1]["at"] == pytest.approx(38 / 25 + 0.1)


def test_a_long_title_stops_before_the_next_card():
    edl = {"fps": 25, "beats": [
        {"type": "broll", "clip": "a", "in": 0.0, "out": 0.8, "title": {"text": "hook", "dur": 2.5}},
        {"type": "broll", "clip": "a", "in": 1.0, "out": 1.8},
        {"type": "card", "dur": 1.5, "text": "Day 1", "sub": ""},
        {"type": "broll", "clip": "a", "in": 2.0, "out": 3.0, "title": {"text": "end", "dur": 9}},
    ]}
    marks = render.timeline(edl, style.get_style("founder-pov"))
    first, card, last = marks["titles"]
    assert first["at"] + first["dur"] <= card["at"] + 1e-6  # 2.5 s asked, but the card starts at 1.72 s
    assert first["dur"] > 1.5  # it still runs across the second cut
    assert card["at"] + card["dur"] <= last["at"] + 1e-6
    assert last["at"] + last["dur"] <= marks["seconds"] + 1e-6


# ---------- style lab
def test_style_lab_still_is_a_jpeg_and_the_grade_changes_it(project):
    clip = project["clips"][0]
    look = style.get_style("founder-pov")
    plain = style.preview_still(clip["proxy"], 1.0, look, clip["transform"], graded=False)
    graded = style.preview_still(clip["proxy"], 1.0, look, clip["transform"], graded=True)
    assert plain[:2] == graded[:2] == b"\xff\xd8"
    assert plain != graded


def test_learning_a_style_from_a_video_gives_numbers_in_range(planned):
    renders = planned.get("renders") or []
    if not renders:
        pytest.skip("needs the render test to run first")
    measured = style.measure(renders[-1]["path"])
    learned = style.suggest(measured, "Learned")
    assert learned["name"] == "Learned"
    assert 0.3 <= learned["pace"]["montage"] <= learned["pace"]["broll"] <= 8
    assert 0.5 <= learned["grade"]["contrast"] <= 1.6


def test_saved_style_round_trip():
    look = style.get_style("founder-pov")
    look["name"] = "Round trip"
    look["grade"]["warmth"] = -0.4
    saved = style.save_style(look)
    assert saved["id"] != "founder-pov"  # a built-in look is never overwritten
    assert style.get_style(saved["id"])["grade"]["warmth"] == -0.4
    style.delete_style(saved["id"])
    assert saved["id"] not in {item["id"] for item in style.all_styles()}
    # a project that still names the deleted style falls back to the default look instead of failing
    assert style.saved_or_default(saved["id"])["id"] == "founder-pov"


# ---------- the local web app
@pytest.fixture(scope="module")
def site(planned):
    web = server.make_server(0)
    thread = threading.Thread(target=web.serve_forever, daemon=True)
    thread.start()
    yield web.server_address[1]
    web.shutdown()
    web.server_close()


def ask(port, method, path, token=True, host=None, body=None, headers=None):
    link = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    send = dict(headers or {})
    send["Host"] = host or f"127.0.0.1:{port}"
    if token:
        send["X-Sunting-Token"] = server.TOKEN
    data = json.dumps(body).encode() if body is not None else None
    if data:
        send["Content-Type"] = "application/json"
    link.request(method, path, body=data, headers=send)
    reply = link.getresponse()
    payload = reply.read()
    link.close()
    return reply, payload


def test_page_loads_with_a_strict_content_policy(site):
    reply, page = ask(site, "GET", "/", token=False)
    assert reply.status == 200
    policy = reply.getheader("Content-Security-Policy")
    assert "script-src 'self'" in policy and "unsafe-eval" not in policy
    assert server.TOKEN.encode() in page


def test_api_needs_the_token(site):
    assert ask(site, "GET", "/api/state", token=False)[0].status == 403
    reply, payload = ask(site, "GET", "/api/state")
    assert reply.status == 200
    assert json.loads(payload)["version"] == sunting.__version__


def test_other_websites_cannot_call_the_app(site):
    assert ask(site, "GET", "/api/state", host="evil.example")[0].status == 403
    assert ask(site, "GET", "/", token=False, host="evil.example:80")[0].status == 403


def test_media_cannot_escape_the_project_folder(site, planned):
    project_id = planned["id"]
    for path in (f"/media/{project_id}/proxies/..%2F..%2Fproject.json", f"/media/{project_id}/cache/x.mkv",
                 f"/media/..%2F..%2Fbin/proxies/ffmpeg.exe", f"/media/{project_id}/proxies/%2E%2E%5Cproject.json"):
        assert ask(site, "GET", path)[0].status in (400, 404), path


def test_video_seeking_gets_partial_content(site, planned):
    clip = planned["clips"][0]
    reply, payload = ask(site, "GET", f"/media/{planned['id']}/proxies/{clip['id']}.mp4", headers={"Range": "bytes=100-299"})
    assert reply.status == 206
    assert len(payload) == 200
    assert reply.getheader("Content-Range").startswith("bytes 100-299/")


def test_board_edits_are_checked_before_they_are_saved(site, planned):
    project_id = planned["id"]
    edl = json.loads(json.dumps(planned["edl"]))
    edl["beats"][0]["status"] = "ok"
    reply, _ = ask(site, "PUT", f"/api/project/{project_id}/edl", body={"edl": edl})
    assert reply.status == 200
    assert core.load_project(project_id)["edl"]["beats"][0]["status"] == "ok"
    bad = json.loads(json.dumps(edl))
    bad["beats"][0]["clip"] = "not-a-clip"
    assert ask(site, "PUT", f"/api/project/{project_id}/edl", body={"edl": bad})[0].status == 400
    late = json.loads(json.dumps(edl))
    first_clip = next(beat for beat in late["beats"] if beat.get("clip"))
    first_clip["out"] = 9999
    reply, _ = ask(site, "PUT", f"/api/project/{project_id}/edl", body={"edl": late})
    saved = core.load_project(project_id)["edl"]["beats"]
    kept = next(beat for beat in saved if beat.get("clip"))
    assert reply.status == 400 or kept["out"] <= 4.3  # refused, or clamped to the clip's length


def test_the_server_starts_without_asking_for_this_computers_name(monkeypatch):
    # Python's own server looks 127.0.0.1 up by number on every start; on GitHub's macOS 15 machines that took 35 s.
    import socket

    def asked(*_):
        raise AssertionError("the server asked the system for a name")

    monkeypatch.setattr(socket, "getfqdn", asked)
    monkeypatch.setattr(socket, "gethostbyaddr", asked)
    web = server.make_server(0)
    try:
        assert web.server_address[0] == "127.0.0.1" and web.server_name == "127.0.0.1"
        assert web.server_port == web.server_address[1] > 0
    finally:
        web.server_close()


# ---------- version history and engines
def test_changelog_matches_the_version():
    entries = core.read_json(Path(sunting.__file__).parent / "changelog.json")
    assert entries[0]["version"] == sunting.__version__
    assert entries[0]["items"] and entries[0]["date"]


def test_title_page_escapes_text_and_times_every_title():
    data = {
        "width": 540, "height": 960, "fps": 25, "seconds": 5.0, "font": "Bahnschrift", "color": "#FFFFFF",
        "accent": "#F2B34A", "titleSize": 1.0,
        "titles": [{"at": 0.1, "dur": 2.0, "text": "<script>alert(1)</script> HI", "sub": "A&B", "card": False}],
        "captions": [{"at": 2.5, "dur": 1.0, "text": "CAPTION \"ONE\""}],
    }
    page = engines.hyperframes_page(data)
    assert "<script>alert(1)" not in page and "&lt;script&gt;" in page
    assert 'data-start="0.100"' in page and 'data-start="2.500"' in page
    assert "A&amp;B" in page


def test_engine_list_always_has_the_built_in_one():
    rows = {row["id"]: row for row in engines.status()}
    assert rows["builtin"]["ready"] is True
    assert set(rows) == {"builtin", "remotion", "hyperframes"}


# ---------- 0.2.0: camera metadata inside the MP4, thin footage, style match, phone review

def test_metadata_inside_the_mp4_is_read_when_the_sidecar_is_missing(tmp_path):
    from conftest import SIDECAR

    clip = tmp_path / "C0042.MP4"
    clip.write_bytes(b"\x00" * 4096 + SIDECAR.format(gamma="rec709-xvycc").encode() + b"\x00" * 64)
    found = ingest.read_sidecar(clip)
    assert found["camera"] == "ILCE-6400"
    assert found["gamma"] == "rec709-xvycc"
    assert found["created"].startswith("2026-12-07")
    plain = tmp_path / "C0043.MP4"
    plain.write_bytes(b"\x00" * 4096)
    assert ingest.read_sidecar(plain) == {}


def test_thin_footage_gets_longer_shots_instead_of_slices(project):
    look = style.get_style("founder-pov")
    edl = planner.plan(project, look, planner.get_template("montage"), {"target": 30})
    body = [beat for beat in edl["beats"] if beat["type"] == "broll" and beat["role"] == "broll"]
    assert body, "the montage has a body"
    shortest = min(beat["out"] - beat["in"] for beat in body)
    assert shortest > look["pace"]["montage"] + 0.2  # five short clips: stretched, not cut into 0.7 s slices
    assert len(body) <= 3 * len(project["clips"])


def test_style_match_scores_numbers_and_tuning_never_makes_it_worse(project):
    target = style.get_style("founder-pov")
    target["grade"].update(contrast=1.3, saturation=0.55, warmth=-0.5)
    clips = style.judge_clips(project["clips"])
    reference = style.own_numbers(target, clips)
    assert style.match_score(reference, reference) == 100
    learned = style.get_style("founder-pov")
    learned.update(name="Match test", measured=dict(reference, cut=1.0))
    before = style.match(learned, project["clips"])
    assert 0 <= before["score"] < 100 and before["frames"] == len(clips)
    tuned = style.tune_to_reference(learned, project["clips"])
    assert tuned["match"]["before"] == before["score"]
    assert tuned["match"]["score"] >= before["score"] + 5  # the loop moved the sliders towards the reference
    assert before["clips"] == [clip["id"] for clip in clips]  # the frames shown under the reference are these clips
    with pytest.raises(ValueError):
        style.match(style.get_style("founder-pov"), project["clips"])
    # grain is a texture, not a colour: it is left off while colour is measured, or its specks read as saturation
    grainy, quiet = style.get_style("founder-pov"), style.get_style("founder-pov")
    grainy["grade"]["grain"], quiet["grade"]["grain"] = 0.6, 0
    assert style.own_numbers(grainy, clips[:1]) == style.own_numbers(quiet, clips[:1]) and grainy["grade"]["grain"] == 0.6
    # a style learned before 0.4.0 has five numbers, not nine; it is still scored and matched
    older = dict(learned, measured={key: reference[key] for key in ("contrast", "saturation", "warmth", "black", "white")})
    assert set(style.match(older, project["clips"])["reference"]) == set(older["measured"])
    assert style.tune_to_reference(older, project["clips"], rounds=2)["match"]["score"] >= 0


def test_colour_apart_from_the_tint_follows_saturation_and_not_a_tint():
    import cv2

    rng = np.random.default_rng(7)
    patches = rng.uniform(0.15, 0.85, size=(9, 16, 3)).astype(np.float32)
    plain = cv2.resize(patches, (160, 90), interpolation=cv2.INTER_NEAREST)  # BGR, 0 to 1
    grey = plain @ np.array([0.0722, 0.7152, 0.2126], dtype=np.float32)

    def numbers(picture):
        return style.picture_numbers(np.clip(picture * 255, 0, 255).astype(np.uint8))

    half = grey[:, :, None] + (plain - grey[:, :, None]) * 0.5                    # the saturation slider at one half
    warm = half + np.array([-0.06, 0.0, 0.06], dtype=np.float32)                   # then a warm tint over everything
    split = half + (grey[:, :, None] - 0.5) * np.array([-0.2, 0.0, 0.2], dtype=np.float32)  # warm highlights, cool shadows
    base, halved, tinted, toned = numbers(plain), numbers(half), numbers(warm), numbers(split)
    assert 0.4 < halved["colour"] / base["colour"] < 0.6          # half the saturation: about half the number
    assert abs(tinted["colour"] / halved["colour"] - 1) < 0.1     # a tint does not move it
    assert abs(toned["colour"] / halved["colour"] - 1) < 0.15     # nor does a tint that follows brightness
    assert tinted["saturation"] > halved["saturation"] * 1.1      # the plain saturation number is fooled by the tint
    assert tinted["warmth"] > halved["warmth"] + 0.1 and toned["split"] > halved["split"] + 0.05


def test_a_known_look_comes_back_closer_than_no_look_at_all(project, tmp_path):
    clips = style.judge_clips(project["clips"])
    truth = {"grade": {"exposure": 0.15, "contrast": 1.1, "saturation": 0.85, "warmth": 0.4, "split": 0.4, "fade": 0.05, "rolloff": 0.04}}
    assert style.picture_distance(style.merged(truth), style.merged(truth), clips[:1]) < 0.5  # the same look twice: no difference
    assert style.picture_distance(style.merged({}), style.merged(truth), clips[:1]) > 2  # a look is a difference you can see
    back = style.round_trip(project["clips"], truth, tmp_path)
    assert back["frames"] == len(clips) and not list(tmp_path.iterdir())  # the video it learned from is not kept
    assert back["tuned"] < back["plain"], back  # learned from the video alone, then matched: closer than doing nothing


def test_phone_review_file_and_notes_round_trip(planned):
    import copy

    from sunting import phone

    kept = copy.deepcopy(planned["edl"])
    try:
        pack = phone.pack(planned)
        assert pack["kind"] == "review" and pack["project"] == planned["id"]
        assert len(pack["beats"]) == len(planned["edl"]["beats"])
        shots = [row for row in pack["beats"] if row["type"] != "card"]
        assert all(row["thumb"].startswith("data:image/jpeg;base64,") for row in shots)
        assert "path" not in json.dumps(pack) and str(Path(planned["footage"])) not in json.dumps(pack)
        ids = [row["id"] for row in pack["beats"]]
        rows = [{"id": row["id"], "enabled": row["enabled"], "status": row["status"], "note": row["note"]} for row in pack["beats"]]
        rows[0].update(status="ok")
        rows[1].update(enabled=False, note="too shaky")
        rows.append({"id": "b999", "enabled": True, "status": "", "note": ""})
        order = ids[:-2] + [ids[-1], ids[-2]]
        notes = {"sunting": 1, "kind": "notes", "project": planned["id"], "beats": rows, "order": order}
        changed = phone.apply_notes(planned, phone.read_notes(json.dumps(notes)))
        beats = planned["edl"]["beats"]
        assert changed["good"] == 1 and changed["dropped"] == 1 and changed["notes"] == 1 and changed["unknown"] == 1
        assert changed["moved"] == 2 and [beat["id"] for beat in beats] == order
        by_id = {beat["id"]: beat for beat in beats}
        assert by_id[ids[0]]["status"] == "ok" and by_id[ids[1]]["enabled"] is False and by_id[ids[1]]["note"] == "too shaky"
        with pytest.raises(ValueError):
            phone.apply_notes(planned, dict(notes, project="someone-else"))
        with pytest.raises(ValueError):
            phone.read_notes("not json at all")
    finally:
        planned["edl"] = kept
        core.save_project(planned)


def wait_for(site, job):
    import time

    for _ in range(120):
        state = json.loads(ask(site, "GET", f"/api/job/{job['id']}")[1])
        if state["status"] not in ("queued", "running"):
            return state
        time.sleep(0.25)
    raise AssertionError("the job did not finish")


def test_phone_file_and_notes_over_the_api(site, planned):
    project_id = planned["id"]
    reply, payload = ask(site, "POST", f"/api/project/{project_id}/phone", body={})
    assert reply.status == 200
    done = wait_for(site, json.loads(payload))
    assert done["status"] == "done" and done["result"]["cuts"] == len(planned["edl"]["beats"])
    reply, payload = ask(site, "GET", f"/media/{project_id}/phone/{done['result']['file']}")
    assert reply.status == 200 and json.loads(payload)["kind"] == "review"
    assert ask(site, "POST", f"/api/project/{project_id}/notes", body={"text": "{\"kind\": \"review\"}"})[0].status == 400
    notes = {"sunting": 1, "kind": "notes", "project": project_id, "beats": [], "order": []}
    reply, payload = ask(site, "POST", f"/api/project/{project_id}/notes", body={"notes": notes})
    assert reply.status == 200 and json.loads(payload)["applied"]["good"] == 0


def test_a_cut_plays_on_the_board_with_its_look(site, planned):
    project_id = planned["id"]
    beat = next(item for item in planned["edl"]["beats"] if item["type"] != "card")
    reply, payload = ask(site, "POST", f"/api/project/{project_id}/cut", body={"beat": beat["id"]})
    assert reply.status == 200, payload
    name = json.loads(payload)["file"]
    made = core.project_dir(project_id) / "cuts" / name
    streams = {stream["codec_type"]: stream for stream in core.probe(made)["streams"]}
    width, height = render.frame_size(planned["edl"], "preview")
    assert (streams["video"]["width"], streams["video"]["height"]) == (width, height)  # the export's shape, not the clip's
    assert streams["audio"]["codec_name"] == "aac"  # a browser can play it
    assert abs(float(streams["video"]["duration"]) - (beat["out"] - beat["in"])) < 0.2
    assert ask(site, "GET", f"/media/{project_id}/cuts/{name}")[0].status == 200
    # the same cut with the same look is made once
    stamp = made.stat().st_mtime_ns
    assert json.loads(ask(site, "POST", f"/api/project/{project_id}/cut", body={"beat": beat["id"]})[1])["file"] == name
    assert made.stat().st_mtime_ns == stamp
    assert not list(made.parent.glob("*.part.*"))
    card = next((item for item in planned["edl"]["beats"] if item["type"] == "card"), None)
    for wrong in ([card["id"]] if card else []) + ["nope"]:
        assert ask(site, "POST", f"/api/project/{project_id}/cut", body={"beat": wrong})[0].status == 404


def grey_frame(path, number: int, chain: str, width: int, height: int) -> np.ndarray:
    """Frame `number` of a file after a filter chain, as grey levels."""
    picked = (chain + "," if chain else "") + f"select=eq(n\\,{number})"
    raw = subprocess.run(
        [core.tool("ffmpeg"), "-v", "error", "-i", str(path), "-vf", picked, "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
        capture_output=True, check=True,
    ).stdout
    return np.frombuffer(raw, np.uint8).reshape(height, width).astype(np.float32)


def test_scrubbing_with_the_look_shows_the_same_frame_the_slider_names(site, planned):
    project_id = planned["id"]
    beat = next(item for item in planned["edl"]["beats"] if item["type"] != "card")
    reply, payload = ask(site, "POST", f"/api/project/{project_id}/cut", body={"beat": beat["id"], "scrub": True})
    assert reply.status == 200, payload
    made = json.loads(payload)
    clip = next(item for item in planned["clips"] if item["id"] == beat["clip"])
    assert (made["first"], made["last"]) == render.scrub_frames(beat, clip, made["fps"]) and made["fps"] == clip["fps"]
    path = core.project_dir(project_id) / "cuts" / made["file"]
    assert frame_count(str(path)) == made["last"] - made["first"] + 1  # one frame of the file for each step of the slider
    streams = {stream["codec_type"]: stream for stream in core.probe(path)["streams"]}
    width, height = render.frame_size(planned["edl"], "preview")
    assert (streams["video"]["width"], streams["video"]["height"]) == (width, height)
    assert streams["audio"]["codec_name"] == "aac"  # the sound under the slider
    shown = json.loads(ask(site, "GET", f"/api/project/{project_id}")[1])["clips"]
    # the page is told which clips have sound; without this it never played any
    assert [row["has_audio"] for row in shown] == [item["has_audio"] for item in planned["clips"]] and any(row["has_audio"] for row in shown)
    assert not any("path" in row for row in shown)
    assert ask(site, "GET", f"/media/{project_id}/cuts/{made['file']}")[0].status == 200
    stamp = path.stat().st_mtime_ns
    assert json.loads(ask(site, "POST", f"/api/project/{project_id}/cut", body={"beat": beat["id"], "scrub": True})[1]) == made
    assert path.stat().st_mtime_ns == stamp and not list(path.parent.glob("*.part.*"))
    assert ask(site, "POST", f"/api/project/{project_id}/cut", body={"beat": "nope", "scrub": True})[0].status == 404

    # frame k of the file is frame first + k of the clip: checked on the clip whose picture moves every frame
    look = style.saved_or_default(planned["style"])
    moving = next(item for item in planned["clips"] if Path(item["path"]).name == "C0001.MP4")
    stretch = {"id": "probe", "type": "clip", "clip": moving["id"], "in": 1.48, "out": 2.2, "crop": 0.5}
    probe = render.scrub_preview(planned, stretch, planned["edl"], look)
    assert probe["first"] == 12  # (1.48 - 1) s at 25 frames a second
    file = core.project_dir(project_id) / "cuts" / probe["file"]
    chain = ",".join([render.geometry(width, height, probe["fps"], 0.5), *render.transform_filters(moving["transform"], "", moving.get("primaries", "")),
                      *render.look_filters(look, width, height)])
    for step in (0, 1, 17, probe["last"] - probe["first"]):
        shown = grey_frame(file, step, "", width, height)
        apart = {offset: float(np.abs(shown - grey_frame(moving["proxy"], probe["first"] + step + offset, chain, width, height)).mean())
                 for offset in (-1, 0, 1) if 0 <= probe["first"] + step + offset < int(moving["duration"] * probe["fps"])}
        assert min(apart, key=apart.get) == 0, (step, apart)


def test_the_listening_choice_is_checked_and_remembered(site, planned, monkeypatch):
    project_id = planned["id"]
    assert server.listen_choice({}) == "base"
    assert server.listen_choice({}, {"whisper": "small"}) == "small"
    assert server.listen_choice({"whisper": "off"}, {"whisper": "small"}) == "off"
    assert ask(site, "POST", f"/api/project/{project_id}/rescan", body={"whisper": "enormous"})[0].status == 400
    heard = []

    def listen(project, job, whisper, language):
        heard.append(whisper)
        core.save_project(project)
        return {}

    monkeypatch.setattr(server.ingest, "ingest", lambda project, job: None)
    monkeypatch.setattr(server.analyze, "analyze", listen)

    def rescan(body):
        reply, payload = ask(site, "POST", f"/api/project/{project_id}/rescan", body=body)
        assert reply.status == 200, payload
        job = core.JOBS[json.loads(payload)["id"]]
        for _ in range(200):
            if job.status != "running":
                break
            time.sleep(0.05)
        assert job.status == "done", job.error

    rescan({"whisper": "small"})
    assert json.loads(ask(site, "GET", f"/api/project/{project_id}")[1])["whisper"] == "small"
    rescan({})  # reading the folder again keeps the choice
    rescan({"whisper": "base"})
    assert heard == ["small", "small", "base"]
    assert core.load_project(project_id)["whisper"] == "base"


def test_picture_profile_is_read_from_the_timed_data_when_the_xml_leaves_it_out(project):
    # the start of the first timed-data packet of a real ILCE-7SM2 S-Log2 clip, up to and past tag 0x3210
    packet = bytes.fromhex("001c010000cf0315f001001000000923000400180000000000000000") + bytes(100) \
        + bytes.fromhex("32100010" "060e2b34040101060e06040101010508") + bytes(40)
    assert ingest.gamma_from_packet(packet) == "s-log2"
    assert ingest.transform_for(ingest.gamma_from_packet(packet)) == "slog2"
    # a label that was never seen on a real file is not guessed at
    assert ingest.gamma_from_packet(bytes.fromhex("32100010" "060e2b340401010d0401010101080000")) == ""
    assert ingest.gamma_from_packet(b"") == ""
    # a clip with no timed data track: nothing found, no error
    assert ingest.realtime_gamma(Path(project["clips"][0]["path"])) == ""


def test_phone_page_is_a_complete_installable_web_app():
    folder = Path(__file__).resolve().parent.parent / "phone"
    page = (folder / "index.html").read_text(encoding="utf-8")
    assert 'rel="apple-touch-icon"' in page and 'rel="manifest"' in page and "script-src 'self'" in page
    manifest = json.loads((folder / "manifest.webmanifest").read_text(encoding="utf-8"))
    assert manifest["display"] == "standalone"
    for icon in manifest["icons"]:
        assert (folder / icon["src"]).stat().st_size > 500
    worker = (folder / "sw.js").read_text(encoding="utf-8")
    assert f"sunting-phone-{sunting.__version__}" in worker  # a new version replaces the old offline copy
    shell = json.loads(worker.split("const SHELL = ", 1)[1].split(";", 1)[0])
    for name in shell:
        assert (folder / (name if name != "./" else "index.html")).exists(), name
    sample = json.loads((folder / "sample.json").read_text(encoding="utf-8"))
    assert sample["kind"] == "review" and sample["sunting"] == 1 and len(sample["beats"]) >= 5


# ---------- an ffmpeg without libass (Homebrew's plain build) is named, not hit at render time
def test_doctor_says_when_ffmpeg_cannot_draw_titles(monkeypatch, capsys):
    from sunting import doctor

    assert doctor.check()["titles"] is True
    monkeypatch.setattr(core, "can_burn_titles", lambda: False)
    status = doctor.check()
    assert status["titles"] is False and status["ready"] is False
    assert doctor.report() == 1
    assert "ffmpeg-full" in capsys.readouterr().out


# ---------- log and HLG footage
def test_log_curves_match_the_published_grey_and_white_levels():
    """Sony and the ITU publish where black, 18 % grey and 90 % white sit. The decoders must agree."""
    assert color.slog3_to_linear(np.array([95, 420, 598]) / 1023) == pytest.approx([0.0, 0.18, 0.90], abs=0.002)
    assert color.slog2_to_linear(np.array([90, 347, 582]) / 1023) == pytest.approx([0.0, 0.18, 0.90], abs=0.002)
    hlg = color.hlg_to_linear((64 + np.array([0.0, 0.38, 0.75]) * 876) / 1023)
    assert hlg == pytest.approx([0.0, 0.18, 1.0], abs=0.003)


def test_colour_matrices_come_from_the_primaries():
    wide = color.to_rec709("bt2020")  # ITU-R BT.2087 prints this one, so it checks the derivation
    assert wide[0] == pytest.approx([1.6605, -0.5876, -0.0728], abs=0.0005)
    assert wide[1] == pytest.approx([-0.1246, 1.1329, -0.0083], abs=0.0005)
    for gamut in color.PRIMARIES:
        assert color.to_rec709(gamut).sum(axis=1) == pytest.approx([1, 1, 1], abs=1e-9)  # grey stays grey
    assert color.gamut_for("slog3") == "s-gamut3.cine" and color.gamut_for("slog3", "s-gamut3") == "s-gamut"
    assert color.gamut_for("hlg", "rec2020") == "bt2020" and color.gamut_for("slog2") == "s-gamut"


@pytest.mark.parametrize("transform,gamut,matrix,kr,kb", [
    ("slog3", "s-gamut3.cine", "bt709", 0.2126, 0.0722),
    ("slog2", "s-gamut", "bt709", 0.2126, 0.0722),
    ("hlg", "bt2020", "bt2020nc", 0.2627, 0.0593),
])
def test_ffmpeg_gives_the_colours_the_formulas_give(tmp_path, transform, gamut, matrix, kr, kb):
    """Grey, black, white, above-white and three colours as camera codes through the real filter chain."""
    codes = [(105, 128, 128), (24, 128, 128), (150, 128, 128), (235, 128, 128), (250, 128, 128),
             (110, 110, 150), (90, 150, 115), (140, 118, 132)]
    width = 16 * len(codes)
    planes = [np.repeat(np.array([c[i] for c in codes], dtype=np.uint8), 16)[None, :].repeat(16, axis=0) for i in range(3)]
    (tmp_path / "in.yuv").write_bytes(b"".join(plane.tobytes() for plane in planes))
    chain = ",".join(color.filters(transform) + ["format=yuv444p"])
    subprocess.run([core.tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "yuv444p",
                    "-s", f"{width}x16", "-color_range", "tv", "-colorspace", matrix, "-i", str(tmp_path / "in.yuv"),
                    "-vf", chain, "-frames:v", "1", "-f", "rawvideo", str(tmp_path / "out.yuv")], check=True)
    got = np.frombuffer((tmp_path / "out.yuv").read_bytes(), dtype=np.uint8).reshape(3, 16, width)[:, 8, 8::16].T
    for code, seen in zip(codes, got):
        luma, blue, red = (code[0] - 16) / 219, (code[1] - 128) / 224, (code[2] - 128) / 224
        r, b = luma + 2 * (1 - kr) * red, luma + 2 * (1 - kb) * blue
        g = (luma - kr * r - kb * b) / (1 - kr - kb)
        light = color.DECODE[transform]((np.array([r, g, b]) * 876 + 64) / 1023) @ color.to_rec709(gamut).T
        video = color.rec709_encode(color.shoulder(light))
        y = video @ np.array([0.2126, 0.7152, 0.0722])
        want = [16 + 219 * y, 128 + 224 * (video[2] - y) / 1.8556, 128 + 224 * (video[0] - y) / 1.5748]
        assert seen == pytest.approx(want, abs=2.5), (transform, code)
    assert abs(int(got[0][1]) - 128) <= 1 and abs(int(got[0][2]) - 128) <= 1  # grey has no colour cast


def test_log_clips_are_scored_and_shown_as_they_will_look(project):
    table = color.grey_table("slog3")
    assert color.grey_table("rec709") is None
    assert (np.diff(table.astype(int)) >= 0).all()
    assert abs(int(table[104]) - 104) <= 3  # S-Log3 grey card (code 420) reads as normal 18 % grey
    assert int(table[30]) < 20  # the lifted S-Log3 blacks go back down
    log_clip = next(clip for clip in project["clips"] if clip["transform"] == "slog2")
    assert log_clip["primaries"] == "rec709"
    assert Path(color.lut_file("slog2", log_clip["primaries"])).is_file()


# ---------- 0.3.0: found on real speech - a long sentence is split at a comma, and its end never goes in alone


def spoken(text: str, start: float = 0.0, each: float = 0.4) -> list[dict]:
    words = [{"s": round(start + i * each, 2), "e": round(start + i * each + each - 0.05, 2), "w": w, "p": 0.9} for i, w in enumerate(text.split())]
    return [{"s": words[0]["s"], "e": words[-1]["e"], "text": text, "words": words}]


def test_a_long_sentence_is_split_at_a_comma_and_the_parts_stay_numbered():
    text = "You can work on projects about asteroids, eclipses, looking for life, the mysteries of dark energy, climate change, ice in Alaska, all sorts of topics. Thank you for asking."
    lines = planner.spoken_lines(spoken(text), longest=5.0)
    said = [planner.joined(line["words"]) for line in lines]
    assert " ".join(said) == text  # nothing lost, nothing said twice
    sentence = [line for line in lines if line["line"] == 0]
    assert [line["part"] for line in sentence] == list(range(len(sentence))) and len(sentence) >= 3
    assert all(planner.joined(line["words"]).endswith(",") for line in sentence[:-1])  # every split is at a comma
    assert all(line["words"][-1]["e"] - line["words"][0]["s"] <= 5.0 for line in lines)
    assert lines[-1]["part"] == 0 and planner.joined(lines[-1]["words"]) == "Thank you for asking."


def test_a_breath_inside_a_sentence_does_not_start_a_new_one():
    first, second = spoken("It is asking for your help answering,"), spoken("collecting real data.", start=3.7)
    lines = planner.spoken_lines(first + second, longest=8.0)
    assert [(line["line"], line["part"]) for line in lines] == [(0, 0), (0, 1)]
    apart = planner.spoken_lines(first + spoken("New thought here.", start=6.0), longest=8.0)
    assert [(line["line"], line["part"]) for line in apart] == [(0, 0), (1, 0)]  # a long silence is a new start


def test_web_addresses_are_not_spaced_out_in_captions():
    assert planner.joined([{"w": "science"}, {"w": ".nasa"}, {"w": ".gov"}, {"w": "today"}]) == "science.nasa.gov today"


def test_the_end_of_a_sentence_is_never_used_without_its_beginning(project, monkeypatch):
    shoot = json.loads(json.dumps(project))
    talker = shoot["clips"][0]
    talker.update(kind="talk", duration=12.0)
    text = "This is the long opening part of the sentence that I am saying, and this is the part that follows it right after."
    steady = [{"t": i * 0.25, "sharp": 80.0, "bright": 0.45, "clipped": 0.0, "motion": 0.01, "shift": 0.0} for i in range(48)]
    real = analyze.load
    monkeypatch.setattr(analyze, "load", lambda _project, clip_id: {"samples": steady, "speech": [[0.5, 9.5]], "segments": spoken(text, 0.5, 0.38)}
                        if clip_id == talker["id"] else real(project, clip_id))
    look = style.get_style("founder-pov")
    look["pace"]["talk_max"] = 6.0
    seen = 0
    for template in planner.TEMPLATES:
        edl = planner.plan(shoot, look, template, {})
        for index, beat in enumerate(edl["beats"]):
            if beat["type"] == "talk" and beat["reason"].startswith("goes on"):
                before = edl["beats"][index - 1]
                assert before["type"] == "talk" and before["clip"] == beat["clip"] and abs(before["out"] - beat["in"]) < 0.6, template["id"]
                seen += 1
    assert seen, "no template used the second half, so nothing was checked"


# ---------- 0.10.0: shots go between thoughts, not between a question and its answer
def test_a_question_and_its_answer_are_not_parted_by_shots(project, monkeypatch):
    shoot = json.loads(json.dumps(project))
    talker = shoot["clips"][0]
    talker.update(kind="talk", duration=20.0)
    said = spoken("How can you get involved with all of this? I am so glad that you asked me that today.", 0.5, 0.3) \
        + spoken("Later we all went outside to look at the bridge.", 12.0, 0.3)  # 5.6 s of nothing before it: a new thought
    steady = [{"t": i * 0.25, "sharp": 80.0, "bright": 0.45, "clipped": 0.0, "motion": 0.01, "shift": 0.0} for i in range(80)]
    real = analyze.load
    monkeypatch.setattr(analyze, "load", lambda _project, clip_id: {"samples": steady, "speech": [[0.5, 6.0], [12.0, 15.0]], "segments": said}
                        if clip_id == talker["id"] else real(project, clip_id))
    edl = planner.plan(shoot, style.get_style("founder-pov"), planner.get_template("day-diary"), {})
    beats = edl["beats"]
    talk = [index for index, beat in enumerate(beats) if beat["type"] == "talk"]
    assert len(talk) == 3, [beat["reason"] for beat in beats]
    question, answer, later = talk
    assert answer == question + 1, "a shot stands between the question and its answer"
    between = beats[answer + 1:later]
    # since 0.11.0 a shot the opening showed lies over that join; one the video has not shown yet would stand between
    over = [cut for cut in beats[answer]["cutaways"] if cut.get("edge") == "end"]
    assert (between and all(beat["type"] == "broll" for beat in between)) or (later == answer + 1 and over)
    assert beats[later + 1]["role"] == "outro", "the closing shot comes straight after the last line"
    # a shot the opening or the close already showed comes back once between two thoughts, not three times
    seen = [beat["clip"] for beat in beats if beat["role"] in ("hook", "outro")]
    back = [beat["id"] for place, beat in enumerate(between) if beat["clip"] in seen + [b["clip"] for b in between[:place]]]
    assert len(back) <= planner.BACK, f"shots came back only to fill time: {back}"
    assert planner.new_thought({"clip": "A", "line": 0, "part": 0, "in": 0, "out": 2}, {"clip": "B", "line": 0, "part": 0, "in": 0, "out": 2})
    assert not planner.new_thought({"clip": "A", "line": 0, "part": 0, "in": 0, "out": 2}, {"clip": "A", "line": 0, "part": 1, "in": 5, "out": 7})


# ---------- 0.5.0: title designs and captions that follow the voice
DAY_MARKS = {
    "titles": [{"at": 0.2, "dur": 1.5, "text": "DAY 12", "sub": "9 DEC", "card": True},
               {"at": 2.0, "dur": 1.5, "text": "DAY 12", "sub": "", "card": False}],
    "captions": [{"at": 3.6, "dur": 1.2, "text": "THIS IS DAY TWELVE",
                  "words": [[0.0, "THIS"], [0.3, "IS"], [0.55, "DAY"], [0.9, "TWELVE"]]}],
    "ticks": [], "seconds": 5.0,
}


def designed(title_design: str, caption_design: str) -> dict:
    look = json.loads(json.dumps(style.get_style("founder-pov")))
    look["text"].update(title_design=title_design, caption_design=caption_design)
    return look


def test_every_title_design_is_drawn_by_the_built_in_engine(tmp_path):
    drawn = {}
    for design in style.TITLE_DESIGNS:
        render.write_ass(tmp_path / f"{design}.ass", DAY_MARKS, designed(design, "pop"), 540, 960)
        drawn[design] = [line for line in (tmp_path / f"{design}.ass").read_text(encoding="utf-8").splitlines() if line.startswith("Dialogue: 1")]
    plates = [line for line in drawn["block"] if ",Plate," in line]
    assert len(plates) == 2 and all("\\clip(" in line for line in plates)  # both titles on a plate that wipes in
    typed = [line for line in drawn["type"] if ",Title," in line]
    assert [line.count("\\alpha&HFF&") for line in typed] == [5, 5]  # D, A, Y, 1, 2: every letter waits its turn
    assert not any(",Plate," in line or "\\alpha&HFF&" in line for line in drawn["rise"])
    # the three designs are three different drawings of the same marks
    assert len({tuple(lines) for lines in drawn.values()}) == 3


def test_a_word_caption_is_one_line_per_word_with_only_that_word_in_the_accent(tmp_path):
    look = designed("rise", "word")
    render.write_ass(tmp_path / "word.ass", DAY_MARKS, look, 540, 960)
    lines = [line for line in (tmp_path / "word.ass").read_text(encoding="utf-8").splitlines() if line.startswith("Dialogue: 0")]
    accent = "\\c&H" + render.ass_color(look["text"]["accent"])[4:] + "&"
    assert len(lines) == 4 and all(line.count(accent) == 1 for line in lines)
    said = [line.split(accent + "}")[1].split("{")[0] for line in lines]
    assert said == ["THIS", "IS", "DAY", "TWELVE"]
    starts = [line.split(",")[1] for line in lines]
    assert starts == sorted(starts) and len(set(starts)) == 4
    # the whole phrase at once is one line with no accent in it
    render.write_ass(tmp_path / "pop.ass", DAY_MARKS, designed("rise", "pop"), 540, 960)
    whole = [line for line in (tmp_path / "pop.ass").read_text(encoding="utf-8").splitlines() if line.startswith("Dialogue: 0")]
    assert len(whole) == 1 and accent not in whole[0]


def test_every_title_design_is_drawn_by_the_page_engine():
    pages = {}
    for design in style.TITLE_DESIGNS:
        data = engines.spec(DAY_MARKS, designed(design, "word"), 540, 960, 25)
        assert data["titleDesign"] == design and data["captionDesign"] == "word"
        pages[design] = engines.hyperframes_page(data)
    assert pages["block"].count('class="plate"') == 2 and 'class="plate"' not in pages["rise"]
    assert pages["type"].count('class="ch"') == 12 and pages["type"].count('class="cursor"') == 2
    for design in ("rise", "block"):
        # only the card's number rolls, up from the day before
        assert pages[design].count('class="roll"') == 1
        assert 'class="new">12<' in pages[design] and 'class="old">11<' in pages[design]
    assert 'class="roll"' not in pages["type"]
    for page in pages.values():
        assert page.count('class="cw"') == 4  # one span for every word of the caption
    plain = engines.hyperframes_page(engines.spec(DAY_MARKS, designed("rise", "pop"), 540, 960, 25))
    assert 'class="cw"' not in plain


def test_a_day_card_rolls_only_when_it_ends_in_a_number():
    assert engines.counted({"text": "DAY 12", "card": True}) == ("DAY", 12)
    assert engines.counted({"text": "DAY 12", "card": False}) is None  # a title over footage does not roll
    assert engines.counted({"text": "THE END", "card": True}) is None
    assert engines.counted({"text": "DAY 0", "card": True}) is None  # nothing comes before zero
    assert engines.ink("#F2B34A") != engines.ink("#102030")  # dark words on a light plate, light on a dark one


def test_caption_words_follow_the_voice_and_survive_a_reworded_caption():
    heard = render.caption_words({"w": [0.0, 0.31, 0.58, 0.92]}, "THIS IS DAY TWELVE", 1.2)
    assert heard == [[0.0, "THIS"], [0.31, "IS"], [0.58, "DAY"], [0.92, "TWELVE"]]
    # reworded on the board: the heard times no longer fit, so the words are spread by their letters
    spread = render.caption_words({"w": [0.0, 0.31, 0.58, 0.92]}, "THIS IS DAY NUMBER TWELVE", 1.2)
    times = [at for at, _ in spread]
    assert len(spread) == 5 and times[0] == 0.0 and times == sorted(times) and times[-1] < 1.2
    # a time past the end of the caption, or out of order, never runs backwards or past the end
    odd = [at for at, _ in render.caption_words({"w": [0.2, 0.1, 9.0]}, "A B C", 1.0)]
    assert odd[0] == 0.0 and odd == sorted(odd) and odd[-1] <= 1.0
    edl = {"fps": 25, "beats": [{"type": "talk", "clip": "a", "in": 1.0, "out": 3.0,
                                 "phrases": [{"s": 1.2, "e": 2.4, "text": "this is day twelve", "w": [0.0, 0.31, 0.58, 0.92]}]}]}
    caption = render.timeline(edl, style.get_style("founder-pov"))["captions"][0]
    assert [word for _, word in caption["words"]] == caption["text"].split()


def test_word_times_are_kept_when_the_board_saves_and_a_style_keeps_only_known_designs(planned):
    project = core.load_project(planned["id"])
    clip = project["clips"][0]
    talk = {"id": "t1", "type": "talk", "clip": clip["id"], "in": 0.0, "out": 1.5,
            "phrases": [{"s": 0.1, "e": 1.2, "text": "hello there", "w": [0.0, 0.42]},
                        {"s": 1.2, "e": 1.4, "text": "odd", "w": ["x"]}]}
    saved = server.clean_edl(project, {"beats": [talk]})["beats"][0]["phrases"]
    assert saved[0]["w"] == [0.0, 0.42] and saved[1]["w"] == []
    look = designed("spin", "karaoke")
    look["name"] = "Design check"
    kept = style.save_style(look)
    assert (kept["text"]["title_design"], kept["text"]["caption_design"]) == ("rise", "pop")
    look["text"].update(title_design="type", caption_design="word")
    kept = style.save_style(look)
    assert (style.get_style(kept["id"])["text"]["title_design"], style.get_style(kept["id"])["text"]["caption_design"]) == ("type", "word")
    style.delete_style(kept["id"])


# ---------- 0.5.1: words Whisper makes up when the sound stops in the middle of a word

# The end of a real talk as the field run heard it, and the ten words one run wrote after it that nobody said.
REAL_END = [(57.55, 57.87, "data"), (57.87, 58.11, "that's"), (58.11, 58.25, "going"), (58.25, 58.39, "to"),
            (58.39, 58.47, "be"), (58.47, 58.71, "used"), (58.71, 58.83, "in"), (58.83, 59.23, "research.")]
MADE_UP = "and it's going to be a big part of it.".split()


def timed(rows):
    return [{"s": s, "e": e, "w": w, "p": 0.9} for s, e, w in rows]


def squeezed(texts, start, seconds):
    step = seconds / len(texts)
    return timed([(round(start + i * step, 2), round(start + (i + 1) * step, 2), text) for i, text in enumerate(texts)])


def test_words_written_faster_than_anyone_talks_are_left_out():
    words = timed(REAL_END) + squeezed(MADE_UP, 59.23, 0.77)
    marked = analyze.unsayable(words, "en")
    assert [word["w"] for word, bad in zip(words, marked) if bad] == MADE_UP
    # the fast real words just before them are kept, and so is all of it when there is time to say it
    assert not any(marked[: len(REAL_END)])
    assert not any(analyze.unsayable(timed(REAL_END) + squeezed(MADE_UP, 59.23, 2.0), "en"))


def test_fast_talk_and_short_endings_are_kept():
    burning = timed([(52.09, 52.33, "Every"), (52.33, 52.57, "one"), (52.57, 52.65, "of"), (52.65, 52.81, "these"),
                     (52.81, 52.99, "is"), (52.99, 53.13, "a"), (53.13, 53.41, "burning"), (53.41, 53.67, "science.")])
    assert not any(analyze.unsayable(burning, "en"))
    # fewer than seven squeezed words are not caught: three or four short words can really be said that fast
    assert not any(analyze.unsayable(timed(REAL_END) + squeezed(MADE_UP[:6], 59.23, 0.5), "en"))
    # a language written without spaces comes back a character at a time, ten a second is ordinary talk
    characters = squeezed(list("我们今天去公园看花吧"), 1.0, 1.0)
    assert not any(analyze.unsayable(characters, "zh"))
    assert all(analyze.unsayable(characters, "en"))


def test_a_made_up_ending_does_not_reach_the_transcript(tmp_path, monkeypatch):
    import wave
    from types import SimpleNamespace

    heard = timed(REAL_END) + squeezed(MADE_UP, 59.23, 0.77)

    class Model:
        def transcribe(self, audio, **options):
            words = [SimpleNamespace(start=w["s"], end=w["e"], word=" " + w["w"], probability=w["p"]) for w in heard]
            return [SimpleNamespace(words=words)], SimpleNamespace(language="en")

    monkeypatch.setattr(analyze, "whisper_model", lambda size: Model())
    wav = tmp_path / "talk.wav"
    with wave.open(str(wav), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(16000)
        handle.writeframes(b"\x00\x00" * 16000)
    result = analyze.transcribe(str(wav), "base")
    said = " ".join(segment["text"] for segment in result["segments"])
    assert said.endswith("used in research.") and "big part" not in said
    assert [word["w"] for word in result["unsaid"]] == MADE_UP


# What the field run on GitHub heard when the same talk was cut in the middle of the word "understanding"
# (run 48301729856): start, end, word, Whisper's own probability. The talk goes on "research, or understanding data".
CUT_AT_60_2 = [(58.49, 58.73, "used", 1.0), (58.73, 58.83, "in", 1.0), (58.83, 59.31, "research", 0.77),
               (59.31, 59.93, "for", 0.3), (59.93, 60.15, "scientists.", 0.0)]
CUT_AT_60_2_CAREFUL = [(58.73, 58.83, "in", 0.99), (58.83, 59.19, "research", 0.93), (59.19, 59.93, "or", 0.76),
                       (59.93, 60.19, "unders...", 0.27)]
CUT_AT_60 = [(58.73, 58.83, "in", 0.99), (58.83, 59.19, "research", 0.93), (59.19, 59.99, "or", 0.6)]
CUT_AT_62 = [(59.31, 59.91, "or", 0.06), (59.91, 60.39, "understanding", 0.88), (60.39, 60.71, "data", 0.86),
             (60.71, 60.97, "from", 0.99), (60.97, 61.11, "our", 0.86), (61.11, 61.57, "spacecraft.", 0.92)]


def sure(rows):
    return [{"s": s, "e": e, "w": w, "p": p} for s, e, w, p in rows]


def test_an_unsure_word_cut_by_the_end_of_the_recording_is_left_out():
    assert analyze.cut_off(sure(CUT_AT_60_2), 60.2) == 2  # "for scientists."
    assert analyze.cut_off(sure(CUT_AT_60_2_CAREFUL), 60.2) == 1  # "unders..."
    # a sure word is kept even when the recording stops right on it
    assert analyze.cut_off(sure(CUT_AT_60), 60.0) == 0
    # an unsure word in the middle is kept, and so is an unsure last word followed by silence
    assert analyze.cut_off(sure(CUT_AT_62), 62.0) == 0
    assert analyze.cut_off(sure(CUT_AT_60_2), 61.0) == 0
    assert analyze.cut_off([], 5.0) == 0


def test_a_guessed_last_word_does_not_reach_the_transcript(tmp_path, monkeypatch):
    import wave
    from types import SimpleNamespace

    heard = sure([(0.2, 0.5, "used", 1.0), (0.5, 0.7, "in", 1.0), (0.7, 1.2, "research", 0.77),
                  (1.2, 1.75, "for", 0.3), (1.75, 1.97, "scientists.", 0.0)])

    class Model:
        def transcribe(self, audio, **options):
            words = [SimpleNamespace(start=w["s"], end=w["e"], word=" " + w["w"], probability=w["p"]) for w in heard]
            return [SimpleNamespace(words=words)], SimpleNamespace(language="en")

    monkeypatch.setattr(analyze, "whisper_model", lambda size: Model())
    wav = tmp_path / "talk.wav"
    with wave.open(str(wav), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(16000)
        handle.writeframes(b"\x00\x00" * 32000)  # two seconds: the recording stops 0.03 s after the last word
    result = analyze.transcribe(str(wav), "base")
    said = " ".join(segment["text"] for segment in result["segments"])
    assert said.endswith("used in research") and "scientists" not in said
    assert [word["w"] for word in result["cut_off"]] == ["for", "scientists."]
    assert result["unsaid"] == []


# What the field run on the released 0.5.2 heard at the end of the 60 s talk with the quick setting (run 48327754701):
# start, end, word, Whisper's own probability. The talk goes on "research, or understanding data", so the last
# six words are made up. 0.5.2 left out "do." only.
ENDS_MADE_UP = [(58.49, 58.73, "used", 1.0), (58.73, 58.81, "in", 0.99), (58.81, 59.31, "research,", 1.0),
                (59.31, 59.31, "and", 0.0), (59.31, 59.31, "that's", 0.27), (59.31, 59.35, "what", 0.07),
                (59.35, 59.35, "you", 0.14), (59.35, 59.51, "can", 0.04), (59.51, 59.75, "do.", 0.44)]


def test_a_short_made_up_ending_is_left_out():
    words = sure(ENDS_MADE_UP)
    assert analyze.made_up_ending(words, 60.007, "en") == 6
    # the two older checks did not see it: fewer than seven fast words, and only the last one is in the last 0.35 s
    assert not any(analyze.unsayable(words, "en")) and analyze.cut_off(words, 60.007) == 1
    # sure words are kept however fast they are written
    assert analyze.made_up_ending([dict(word, p=0.9) for word in words], 60.007, "en") == 0
    # unsure words that there is time to say are kept
    slow = sure([(58.81, 59.31, "research,", 1.0), (59.31, 59.5, "or", 0.3), (59.5, 59.8, "under", 0.2), (59.8, 60.0, "stand", 0.4)])
    assert analyze.made_up_ending(slow, 60.007, "en") == 0
    # two unsure fast words are kept: "you know" is said that fast
    pair = sure([(58.81, 59.31, "research,", 1.0), (59.5, 59.6, "you", 0.3), (59.6, 59.72, "know", 0.2)])
    assert analyze.made_up_ending(pair, 60.007, "en") == 0
    # the same words followed by two seconds of silence are not the end of the recording
    assert analyze.made_up_ending(words, 62.0, "en") == 0
    # a slow unsure word before the fast ones stays
    before = sure([(57.0, 57.6, "maybe", 0.3), (57.6, 58.4, "later", 0.4)]) + words[3:]
    assert analyze.made_up_ending(before, 60.007, "en") == 6
    assert analyze.made_up_ending([], 5.0) == 0


# The words of a later field run, as Whisper wrote them: the same talk ended on "research, and you're going to have
# to do that." Two of the eight made-up words are sure ("to" 0.82, "to" 0.54), and six have no length at all.
ENDS_MADE_UP_SURE = [(58.2, 58.81, "in", 0.99), (58.81, 59.31, "research,", 1.0), (59.31, 59.31, "and", 0.0), (59.31, 59.69, "you're", 0.09),
                     (59.69, 59.69, "going", 0.07), (59.69, 59.69, "to", 0.82), (59.69, 59.77, "have", 0.11), (59.77, 59.79, "to", 0.54),
                     (59.79, 59.79, "do", 0.05), (59.79, 59.79, "that.", 0.15)]


def test_a_made_up_ending_with_sure_words_inside_is_left_out():
    words = sure(ENDS_MADE_UP_SURE)
    # the rule for unsure words stops at the sure "to" and the last-moment rule takes "do that.": six words stayed
    assert analyze.cut_off(words, 60.007) == 2 and not any(analyze.unsayable(words, "en"))
    assert analyze.made_up_ending(words, 60.007, "en") == 8, "the eight made-up words go, and the sure word before them stays"
    # the same words with time to say them are talk, whatever Whisper thinks of them
    paced = sure([(50.0 + 0.3 * index, 50.25 + 0.3 * index, word, p) for index, (_s, _e, word, p) in enumerate(ENDS_MADE_UP_SURE)])
    assert analyze.made_up_ending(paced, 53.2, "en") == 0
    # written with no length but all of them sure: kept. Whisper's clock alone does not take words out.
    assert analyze.made_up_ending([dict(word, p=0.9) for word in words], 60.007, "en") == 0
    # one unsure word among fast sure ones at the end is not an ending made up
    mostly = sure([(58.81, 59.31, "research,", 1.0), (59.31, 59.31, "so", 0.2), (59.31, 59.5, "that", 0.9), (59.5, 59.5, "is", 0.8), (59.5, 59.8, "it.", 0.9)])
    assert analyze.made_up_ending(mostly, 60.007, "en") == 0
    # followed by two seconds of silence it is not the end of the recording
    assert analyze.made_up_ending(words, 62.0, "en") == 0
    # the shorter ending of the earlier run is found as before
    assert analyze.made_up_ending(sure(ENDS_MADE_UP), 60.007, "en") == 6


def test_a_short_made_up_ending_does_not_reach_the_transcript(tmp_path, monkeypatch):
    import wave
    from types import SimpleNamespace

    heard = sure([(s - 58.0, e - 58.0, w, p) for s, e, w, p in ENDS_MADE_UP])

    class Model:
        def transcribe(self, audio, **options):
            words = [SimpleNamespace(start=w["s"], end=w["e"], word=" " + w["w"], probability=w["p"]) for w in heard]
            return [SimpleNamespace(words=words)], SimpleNamespace(language="en")

    monkeypatch.setattr(analyze, "whisper_model", lambda size: Model())
    wav = tmp_path / "talk.wav"
    with wave.open(str(wav), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(16000)
        handle.writeframes(b"\x00\x00" * 32112)  # 2.007 s: the recording stops a quarter of a second after "do."
    result = analyze.transcribe(str(wav), "base")
    said = " ".join(segment["text"] for segment in result["segments"])
    assert said.endswith("used in research,") and "what you can" not in said
    assert [word["w"] for word in result["unsaid"]] == ["and", "that's", "what", "you", "can", "do."]
    assert result["cut_off"] == []


# ---------- pieces of one clip are not put back to back
def shot_beat(clip: str, role: str = "broll", **more) -> dict:
    return {"type": "broll", "clip": clip, "role": role, **more}


def test_pieces_of_one_clip_get_another_shot_between_them():
    # the order a field run gave on real camera files: three pieces of one clip in a row, then two more
    line = [shot_beat(clip) for clip in "AAA"] + [{"type": "talk", "clip": "T", "role": "talk"}] + [shot_beat(clip) for clip in "AAB"] \
        + [{"type": "talk", "clip": "T", "role": "talk"}] + [shot_beat(clip) for clip in "BCC"]
    before = sorted(beat["clip"] for beat in line)
    assert planner.same_shot_joins(line) == 4
    planner.untangle(line)
    assert sorted(beat["clip"] for beat in line) == before  # the same shots, none lost, none twice
    assert [beat["type"] for beat in line] == ["broll"] * 3 + ["talk"] + ["broll"] * 3 + ["talk"] + ["broll"] * 3  # the talk stays where it was
    assert planner.same_shot_joins(line) == 0
    spread = [shot_beat(clip) for clip in "AABBCC"]
    planner.untangle(spread)
    assert planner.same_shot_joins(spread) == 0


def test_only_plain_shots_of_the_same_day_change_places():
    fine = [shot_beat("A"), {"type": "talk", "clip": "T", "role": "talk"}, shot_beat("A"), shot_beat("B")]
    kept = [dict(beat) for beat in fine]
    assert planner.untangle(fine) == kept  # nothing to do: left exactly as it was
    fixed = [shot_beat("A", "hook"), shot_beat("A", "hook"), shot_beat("B", "outro")]
    assert [beat["clip"] for beat in planner.untangle(fixed)] == ["A", "A", "B"]  # hooks and closing shots are never moved
    titled = [shot_beat("A", title={"text": "hello"}), shot_beat("A"), shot_beat("B")]
    planner.untangle(titled)
    assert titled[0].get("title") and [beat["clip"] for beat in titled] == ["A", "B", "A"]  # the shot with the title stays first
    days = {"A": "2026-12-01", "B": "2026-12-02"}
    week = [shot_beat("A"), shot_beat("A"), shot_beat("B"), shot_beat("B")]
    planner.untangle(week, lambda beat: days[beat["clip"]])
    assert [beat["clip"] for beat in week] == ["A", "A", "B", "B"]  # a shot is not moved into another day


def test_what_was_changed_after_the_first_cut_is_counted():
    def shot(name, clip, start=0.0, end=2.0, **more):
        return dict({"id": name, "type": "broll", "clip": clip, "in": start, "out": end, "enabled": True}, **more)

    edl = {"beats": [shot("b1", "A", title={"text": "hello", "sub": ""}), {"id": "b2", "type": "card", "dur": 1.5, "text": "DAY 7", "sub": "", "enabled": True},
                     {"id": "b3", "type": "talk", "clip": "T", "in": 1.0, "out": 4.0, "enabled": True, "phrases": [{"s": 0, "e": 1, "text": "so today"}]},
                     shot("b4", "B"), shot("b5", "C"), shot("b6", "D")]}
    first = planner.first_cut(edl)
    assert len(first) == 6 and planner.changes(None, edl) is None  # an edit made before 0.10.0 has no first cut to compare with
    same = planner.changes(first, edl)
    assert same["fixes"] == 0 and same["first"] == 6 and same["line"].startswith("Nothing changed")
    beats = edl["beats"]
    beats[1]["status"], beats[1]["note"] = "ok", "fine"  # a mark and a note are not changes
    assert planner.changes(first, edl)["fixes"] == 0
    beats[0]["out"] = 2.04  # one frame at 25 a second
    beats[0]["title"]["text"] = "hello there"  # the same cut again: still one change
    beats[2]["phrases"][0]["text"] = "so, today"
    beats[3]["enabled"] = False
    beats[4]["clip"], beats[4]["in"], beats[4]["out"] = "E", 3.0, 5.0  # another shot is a swap, not a trim as well
    counted = planner.changes(first, edl)
    assert (counted["trimmed"], counted["reworded"], counted["dropped"], counted["swapped"], counted["moved"], counted["added"]) == (1, 2, 1, 1, 0, 0)
    assert counted["fixes"] == 4 and counted["line"].startswith("4 changes to the first cut of 6 cuts (")
    beats.append(shot("b9", "F"))
    beats.insert(0, beats.pop(5))  # the last of the first cut is now the opening shot: one cut moved, the others did not
    counted = planner.changes(first, edl)
    assert counted["moved"] == 1 and counted["added"] == 1 and counted["fixes"] == 6
    next(beat for beat in beats if beat["id"] == "b2")["dur"] = 2.5  # a card held longer is a trim too
    assert planner.changes(first, edl)["trimmed"] == 2


def test_the_board_and_a_render_say_how_far_they_are_from_the_first_cut(site, planned):
    project_id = planned["id"]
    kept, kept_first, kept_renders = json.loads(json.dumps(planned["edl"])), planned.get("first_cut"), list(planned.get("renders", []))
    try:
        body = {"style": planned["style"], "template": planned["template"], "params": {"day": "7", "title": "test hook", "target": "12"}}
        reply, payload = ask(site, "POST", f"/api/project/{project_id}/plan", body=body)
        view = json.loads(payload)
        assert reply.status == 200 and view["changes"]["fixes"] == 0 and view["changes"]["first"] == len(view["edl"]["beats"])
        edl = view["edl"]
        shots = [beat for beat in edl["beats"] if beat["type"] != "card"]
        shots[0]["out"] = round(shots[0]["out"] - 0.2, 2)
        shots[-1]["enabled"] = False
        edl["beats"][1]["status"] = "ok"
        reply, payload = ask(site, "PUT", f"/api/project/{project_id}/edl", body={"edl": edl})
        counted = json.loads(payload)["changes"]
        assert reply.status == 200 and (counted["trimmed"], counted["dropped"], counted["fixes"]) == (1, 1, 2)
        record = render.render(core.load_project(project_id), style.get_style(planned["style"]), core.QuietJob(), "preview", "builtin")
        assert record["fixes"] == 2
        assert core.load_project(project_id)["renders"][-1]["fixes"] == 2
    finally:
        fresh = core.load_project(project_id)
        fresh["edl"], fresh["renders"] = kept, kept_renders
        fresh.pop("first_cut", None)
        if kept_first:
            fresh["first_cut"] = kept_first
        core.save_project(fresh)
        planned["edl"] = kept


# ---------- 0.11.0: a shot the viewer has seen lies over the join between two takes
def two_thoughts(project, monkeypatch):
    shoot = json.loads(json.dumps(project))
    talker = shoot["clips"][0]
    talker.update(kind="talk", duration=16.0)  # talks for more than 0.4 of the clip: its silent part is no shot
    said = spoken("I am so glad that you asked me that today.", 0.5, 0.3) \
        + spoken("Later we all went outside to look at the bridge.", 12.0, 0.3)  # 8 s of nothing before it: a new thought
    steady = [{"t": i * 0.25, "sharp": 80.0, "bright": 0.45, "clipped": 0.0, "motion": 0.01, "shift": 0.0} for i in range(80)]
    # The other clips are made the same on every computer: 20 steady seconds each, nobody talking. (Read from the test
    # files, their scores differ a little from one ffmpeg to the next, and with them which piece is left for a join.)
    for clip in shoot["clips"][1:]:
        clip.update(duration=20.0, score=60)
    monkeypatch.setattr(analyze, "load", lambda _project, clip_id: {"samples": steady, "speech": [[0.5, 4.2], [12.0, 15.4]], "segments": said}
                        if clip_id == talker["id"] else {"samples": steady, "speech": [], "segments": []})
    return shoot


def test_a_shot_seen_before_lies_over_the_join_between_two_takes(project, monkeypatch):
    shoot = two_thoughts(project, monkeypatch)
    look, template = style.get_style("founder-pov"), planner.get_template("day-diary")
    # a card with no more shots than the opening shows: nothing new is left for the gap between the two thoughts
    opening = {beat["clip"] for beat in planner.plan(shoot, look, template, {})["beats"] if beat["role"] == "hook"}
    shoot["clips"] = [clip for clip in shoot["clips"] if clip["kind"] == "talk" or clip["id"] in opening]
    edl = planner.plan(shoot, look, template, {})
    beats = edl["beats"]
    talk = [index for index, beat in enumerate(beats) if beat["type"] == "talk"]
    assert len(talk) == 2, [beat["reason"] for beat in beats]
    first, second = beats[talk[0]], beats[talk[1]]
    assert talk[1] == talk[0] + 1, "a shot the opening already showed stops the talk"
    end = [cut for cut in first["cutaways"] if cut.get("edge") == "end"]
    start = [cut for cut in second["cutaways"] if cut.get("edge") == "start"]
    assert len(end) == len(start) == 1 and end[0]["clip"] == start[0]["clip"]
    assert start[0]["in"] == end[0]["out"], "the two halves are one shot, cut at the join"
    half = end[0]["out"] - end[0]["in"]
    assert 0.5 <= half <= planner.COVER and abs(start[0]["out"] - start[0]["in"] - half) < 0.011
    assert round(half * edl["fps"], 3) == round(half * edl["fps"]), "each half is a whole number of frames"
    assert all(beat["out"] - beat["in"] - half >= planner.FACE for beat in (first, second)), "the speaker stays in view in both takes"
    assert start[0]["clip"] in {beat["clip"] for beat in beats if beat["role"] == "hook"}
    # the picture changes before the join and after it, not at it
    live = [first, second]
    assert planner.picture_changes(live) == 2
    assert planner.picture_changes([dict(first, cutaways=[]), dict(second, cutaways=[])]) == 1
    middle = {"clip": "X", "in": 0.0, "out": 1.0, "at": 2.0}
    assert planner.picture_changes([dict(first, cutaways=[middle])]) == 2
    # taking the shot off one take is a change to the first cut; a first cut kept before 0.11.0 has nothing to compare
    kept = planner.first_cut(edl)
    assert planner.changes(kept, edl)["fixes"] == 0
    first["cutaways"] = []
    counted = planner.changes(kept, edl)
    assert counted["uncovered"] == 1 and counted["fixes"] == 1 and "1 uncovered" in counted["line"]
    old = [{key: value for key, value in row.items() if key != "over"} for row in kept]
    assert planner.changes(old, edl)["fixes"] == 0
    # a take too short to lose an end keeps its ends: nothing lies over it
    monkeypatch.setattr(planner, "FACE", 10.0)
    beats = planner.plan(shoot, look, template, {})["beats"]
    assert sum(beat["type"] == "talk" for beat in beats) == 2
    assert not any(cut.get("edge") for beat in beats for cut in beat.get("cutaways", []))


def test_a_shot_over_the_end_of_a_take_holds_to_the_frame_of_the_join(planned, tmp_path):
    look = style.get_style("founder-pov")
    edl = planned["edl"]
    width, height = render.frame_size(edl, "preview")
    talker, other = planned["clips"][0], planned["clips"][4]
    beat = {"type": "talk", "clip": talker["id"], "in": 0.5, "out": 3.0, "crop": 0.5, "phrases": [], "cutaways": []}
    plain, covered, trimmed = tmp_path / "plain.mkv", tmp_path / "covered.mkv", tmp_path / "trimmed.mkv"
    render.render_segment(planned, beat, edl, look, "preview", plain)
    ends = [{"clip": other["id"], "in": 1.8, "out": 2.6, "at": 0.0, "edge": "start"},
            {"clip": other["id"], "in": 1.0, "out": 1.8, "at": 1.7, "edge": "end"}]
    render.render_segment(planned, dict(beat, cutaways=ends), edl, look, "preview", covered)
    count = frame_count(str(covered))
    assert count == frame_count(str(plain)) == render.frames(beat, edl["fps"])
    apart = lambda a, b, number: float(np.abs(grey_frame(a, number, "", width, height) - grey_frame(b, number, "", width, height)).mean())
    hold = int(0.8 * edl["fps"])
    for number in (0, hold - 1, count - hold, count - 1):
        assert apart(plain, covered, number) > 8, f"frame {number} of {count} shows the speaker, not the shot"
    for number in (hold + 1, count // 2, count - hold - 2):
        assert apart(plain, covered, number) < 2, f"frame {number} of {count} does not show the speaker"
    # trimmed by a second afterwards: the shot is still on the last frame, although `at` was written for the longer take
    short = dict(beat, out=2.0, cutaways=ends[1:])
    render.render_segment(planned, short, edl, look, "preview", trimmed)
    last = frame_count(str(trimmed)) - 1
    plain_short = tmp_path / "plain-short.mkv"
    render.render_segment(planned, dict(short, cutaways=[]), edl, look, "preview", plain_short)
    assert apart(plain_short, trimmed, last) > 8 and apart(plain_short, trimmed, last - hold + 1) > 8
    assert apart(plain_short, trimmed, last - hold - 1) < 2


def test_the_board_keeps_which_end_a_shot_lies_over(site, planned):
    project_id = planned["id"]
    edl = json.loads(ask(site, "GET", f"/api/project/{project_id}")[1])["edl"]
    clips = planned["clips"]
    extra = {"id": "b99", "type": "talk", "clip": clips[0]["id"], "in": 0.5, "out": 3.0, "enabled": True, "role": "talk", "reason": "test",
             "phrases": [], "cutaways": [{"clip": clips[4]["id"], "in": 1.0, "out": 1.8, "at": 1.7, "edge": "end"},
                                         {"clip": clips[4]["id"], "in": 0.2, "out": 0.9, "at": 0.4, "edge": "sideways"}]}
    reply, payload = ask(site, "PUT", f"/api/project/{project_id}/edl", body={"edl": dict(edl, beats=edl["beats"] + [extra])})
    assert reply.status == 200, payload
    saved = json.loads(ask(site, "GET", f"/api/project/{project_id}")[1])["edl"]["beats"][-1]
    assert [cut.get("edge") for cut in saved["cutaways"]] == ["end", None]  # an end it does not know is a shot over the middle
    reply, payload = ask(site, "PUT", f"/api/project/{project_id}/edl", body={"edl": edl})
    assert reply.status == 200, payload
