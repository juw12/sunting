"""What Sunting promises, checked on a tiny synthetic shoot. Run: python -m pytest"""

from __future__ import annotations

import http.client
import json
import subprocess
import threading
from pathlib import Path

import pytest

import sunting
from sunting import analyze, core, engines, ingest, planner, render, server, style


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
    with pytest.raises(ValueError):
        style.match(style.get_style("founder-pov"), project["clips"])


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
