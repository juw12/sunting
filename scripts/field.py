"""Field checks: run Sunting on footage it was not built from, and say in numbers what happened.

    python scripts/field.py footage <folder> --camera ILCE-6400 --transform slog3 --out field-out
    python scripts/field.py speech <video file or link> --words nasa,science --out field-out
    python scripts/field.py card <talk file or link> <folder of camera clips> --out field-out   (a whole card: two takes, shots, two spoiled shots)
    python scripts/field.py learn <video link>
    python scripts/field.py cuts <video link>
    python scripts/field.py titles --engines builtin,remotion,hyperframes --out field-out   (the two engines need Node)
    python scripts/field.py drive <public Google Drive folder id> <folder> --limit 2   (needs: pip install gdown)

Each command prints PASS / FAIL lines and a RESULT line, and exits 1 when a check failed.
"""

from __future__ import annotations

import argparse
import itertools
import json
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from difflib import SequenceMatcher
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sunting import analyze, core, ingest, planner, render, style  # noqa: E402

AGENT = "sunting-field-check (https://github.com/juw12/sunting)"
notes: list[tuple[str, bool]] = []


def note(name: str, ok: bool, detail="") -> None:
    notes.append((name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name + (f" - {str(detail)[:220]}" if detail != "" else ""), flush=True)


def finish() -> int:
    failed = [name for name, ok in notes if not ok]
    print(f"RESULT {len(notes) - len(failed)}/{len(notes)} passed")
    return 1 if failed else 0


def frame(path: str, at: float, chain: list[str]) -> np.ndarray:
    """One frame as the viewer would see it, 320x180 RGB."""
    done = subprocess.run(
        [core.tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-ss", f"{at:.2f}", "-i", str(path), "-frames:v", "1",
         "-vf", ",".join(chain + ["scale=320:180", "format=rgb24"]), "-f", "rawvideo", "-"],
        capture_output=True, creationflags=core.NO_WINDOW,
    )
    if done.returncode != 0 or len(done.stdout) != 320 * 180 * 3:
        raise RuntimeError(f"no frame from {Path(path).name}: {done.stderr.decode('utf-8', 'replace')[-200:]}")
    return np.frombuffer(done.stdout, np.uint8).reshape(180, 320, 3)


def still(path: str, at: float, target: Path) -> None:
    """A frame saved in its own shape, to look at."""
    core.ffmpeg(["-y", "-ss", f"{at:.2f}", "-i", str(path), "-frames:v", "1", "-vf", "scale=-2:640", "-q:v", "4", str(target)])


def levels(picture: np.ndarray) -> dict:
    rgb = picture.astype(np.float32)
    luma = rgb @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    top, bottom = rgb.max(axis=2), rgb.min(axis=2)
    low, middle, high = np.percentile(luma, [1, 50, 99])
    return {
        "black": round(float(low), 1),
        "middle": round(float(middle), 1),
        "white": round(float(high), 1),
        "spread": round(float(high - low), 1),
        "saturation": round(float(np.mean((top - bottom) / np.maximum(top, 1.0))), 3),
        "clipped": round(float(np.mean(top >= 254)), 4),
        "crushed": round(float(np.mean(top <= 1)), 4),
    }


def edit(folder: Path, name: str, template: str = "day-diary", whisper: str = "base") -> tuple[dict, dict, dict]:
    """The same steps as `python -m sunting edit`, keeping the project to look inside."""
    job = core.QuietJob(echo=False)
    project = ingest.new_project(name, str(folder))
    ingest.ingest(project, job)
    counted = analyze.analyze(project, job, whisper, None)
    look = style.get_style("founder-pov")
    plan = planner.get_template(template)
    project["style"], project["template"], project["params"] = look["id"], plan["id"], {"day": "1"}
    project["edl"] = planner.plan(project, look, plan, project["params"])
    core.save_project(project)
    record = render.render(project, look, job, "preview", "builtin")
    return project, counted, record


# Two looks made with the app's own sliders. Each is put on the camera clips, learned back from that video, and compared.
ROUND_TRIPS = {
    "warm and faded": {"grade": {"exposure": 0.15, "contrast": 1.1, "saturation": 0.85, "warmth": 0.4, "split": 0.4, "fade": 0.05, "rolloff": 0.04}},
    "cool and hard": {"grade": {"exposure": -0.2, "contrast": 1.2, "saturation": 1.15, "warmth": -0.35, "split": 0.1}},
}


def footage(args) -> int:
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    files = sorted(ingest.scan(args.folder), key=lambda p: p.stat().st_size)[: args.limit]
    note("camera clips found", bool(files), f"{len(files)} used from {args.folder}")
    if not files:
        return finish()
    work = Path(tempfile.mkdtemp(prefix="sunting-field-"))
    table = []
    for path in files:
        sidecar = path.with_name(path.stem + "M01.XML")
        shutil.copyfile(path, work / path.name)
        if sidecar.exists():
            shutil.copyfile(sidecar, work / sidecar.name)
        clip = ingest.describe(work / path.name)
        label = f"{clip['name']} {clip['width']}x{clip['height']} {clip['fps']} fps {clip['duration']} s"
        note(f"read: {label}", clip["duration"] > 0)
        note(f"camera is read from the file: {clip['name']}", args.camera.lower() in clip["camera"].lower(), clip["camera"] or "nothing found")
        note(f"picture profile is read from the file: {clip['name']}", clip["transform"] == args.transform,
             f"gamma '{clip['gamma']}', primaries '{clip['primaries']}' -> {clip['transform']}")
        at = clip["duration"] / 2
        before = frame(clip["path"], at, [])
        after = frame(clip["path"], at, style.transform_filters(clip["transform"], primaries=clip["primaries"]))
        was, now = levels(before), levels(after)
        table.append({"clip": clip["name"], "gamma": clip["gamma"], "primaries": clip["primaries"], "as shot": was, "after transform": now})
        print(json.dumps(table[-1]), flush=True)
        if clip["transform"] in ("slog2", "slog3"):
            note(f"log picture gets its contrast back: {clip['name']}", now["spread"] > was["spread"] * 1.15, f"spread {was['spread']} -> {now['spread']}")
            note(f"log picture gets its colour back: {clip['name']}", now["saturation"] > was["saturation"] * 1.1, f"saturation {was['saturation']} -> {now['saturation']}")
        note(f"highlights are not blown by the transform: {clip['name']}", now["clipped"] <= max(0.05, was["clipped"] * 2 + 0.01), f"clipped {was['clipped']} -> {now['clipped']}")
        note(f"shadows are not crushed by the transform: {clip['name']}", now["crushed"] <= max(0.05, was["crushed"] * 2 + 0.01), f"crushed {was['crushed']} -> {now['crushed']}")
        note(f"the picture is neither dark nor washed out: {clip['name']}", 25 <= now["middle"] <= 215, f"middle {was['middle']} -> {now['middle']}")
        pair = np.concatenate([before, after], axis=1)
        cv2.imwrite(str(out / f"{args.transform}-{path.stem}.jpg"), cv2.cvtColor(pair, cv2.COLOR_RGB2BGR))
    project, counted, record = edit(work, f"field {args.transform}", "montage", args.whisper)
    note("the clips are cut into a video", Path(record["path"]).is_file() and record["seconds"] > 1, f"{record['seconds']} s, {record['width']}x{record['height']}, {counted}")
    rendered = frame(record["path"], record["seconds"] / 2, [])
    graded = levels(rendered)
    print(json.dumps({"render": graded}), flush=True)
    note("the finished video is neither dark nor washed out", 25 <= graded["middle"] <= 215 and graded["spread"] > 60, graded)
    still(record["path"], record["seconds"] / 2, out / f"{args.transform}-render.jpg")
    core.write_json(out / f"{args.transform}-levels.json", table)
    # does a known look come back when it is learned from a video of these same clips, then matched on them?
    for name, truth in ROUND_TRIPS.items():
        back = style.round_trip(project["clips"], truth, work)
        print(json.dumps({"round trip": name, **back}), flush=True)
        note(f"a known look ({name}) comes back closer than no look at all", back["tuned"] < back["plain"],
             f"colour difference {back['plain']} with no look, {back['guessed']} learned from the video alone, {back['tuned']} after matching (about 2 is just visible)")
    shutil.rmtree(work, ignore_errors=True)
    return finish()


def fetch(source: str, folder: Path) -> Path:
    if not source.lower().startswith(("http://", "https://")):
        return Path(source)
    target = folder / ("download" + (Path(source.split("?")[0]).suffix or ".webm"))
    request = urllib.request.Request(source, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(request, timeout=120) as reply, open(target, "wb") as handle:
        shutil.copyfileobj(reply, handle)
    return target


def speech(args) -> int:
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="sunting-field-"))
    source = fetch(args.source, work)
    clips = work / "clips"
    clips.mkdir()
    # a camera-like file: H.264 and AAC in MP4, the first part of the recording
    core.ffmpeg(["-y", "-i", str(source), "-t", str(args.seconds), "-vf", "scale=-2:720", "-r", "25", "-c:v", "libx264", "-preset", "veryfast",
                 "-crf", "23", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", str(clips / "C0001.MP4")])
    project, counted, record = edit(clips, "field speech", "talking-point", args.whisper)
    clip = project["clips"][0]
    heard = analyze.load(project, clip["id"])
    said = " ".join(segment["text"] for segment in heard["segments"])
    words = [word for segment in heard["segments"] for word in segment["words"]]
    print("heard:", said[:400], flush=True)
    if heard.get("unsaid"):
        print("left out:", json.dumps([[word["s"], word["e"], word["w"], word.get("p")] for word in heard["unsaid"]]), flush=True)
    note("the recording is seen as someone talking", clip["kind"] == "talk" and heard["transcribed"], f"{counted}, language {heard.get('language')}")
    note("whisper writes down what was said", len(words) >= args.seconds * 0.8, f"{len(words)} words in {args.seconds} s")
    wanted = [word.strip().lower() for word in args.words.split(",") if word.strip()]
    found = [word for word in wanted if word in said.lower()]
    note("the words that are in the recording are in the transcript", len(found) == len(wanted), f"{found} of {wanted}")
    timed = all(0 <= word["s"] <= word["e"] <= clip["duration"] + 0.5 for word in words) and all(a["s"] <= b["s"] + 0.01 for a, b in zip(words, words[1:]))
    note("every word has a time inside the clip, in order", timed)
    talk = [beat for beat in project["edl"]["beats"] if beat["type"] == "talk"]
    note("the edit keeps spoken lines", len(talk) >= 2, f"{len(talk)} talk cuts of {len(project['edl']['beats'])}")
    loose = []
    for index, beat in enumerate(talk):
        earlier = [word for word in words if word["e"] <= beat["in"] + 0.13]
        if not earlier or earlier[-1]["w"][-1:] in ".?!" or beat["in"] - earlier[-1]["e"] > 1.5:
            continue  # starts where a sentence starts
        joined_on = index > 0 and abs(talk[index - 1]["out"] - beat["in"]) < 0.6
        if not joined_on:
            loose.append(beat["reason"][:60])
    note("no cut is the end of a sentence without its beginning", not loose, loose)
    marks = render.timeline(project["edl"], style.get_style("founder-pov"))
    note("captions follow the words", len(marks["captions"]) >= len(talk), f"{len(marks['captions'])} caption lines, first: {marks['captions'][0]['text'] if marks['captions'] else ''}")
    phrases = [phrase for beat in talk for phrase in beat.get("phrases", [])]
    heard_times = [phrase for phrase in phrases if len(phrase.get("w", [])) == len(phrase["text"].split())]
    in_order = all(len(c["words"]) == len(c["text"].split()) and all(a[0] <= b[0] <= c["dur"] for a, b in zip(c["words"], c["words"][1:])) for c in marks["captions"])
    note("every caption knows when each of its words is said", in_order and len(heard_times) >= 0.8 * len(phrases),
         f"{len(heard_times)} of {len(phrases)} phrases use the times Whisper heard; the rest are spread by letters")
    note("the talk is cut into a video", Path(record["path"]).is_file() and record["seconds"] > 3, f"{record['seconds']} s from {clip['duration']} s")
    if marks["captions"]:
        first = marks["captions"][0]
        moment = first["at"] + first["dur"] / 2
        shot = frame(record["path"], moment, [])
        still(record["path"], moment, out / "speech-caption.jpg")
        # the same video again with captions switched off: what differs at that moment is the caption
        bare = json.loads(json.dumps(style.get_style("founder-pov")))
        bare["text"]["captions"] = False
        without = frame(render.render(project, bare, core.QuietJob(), "preview", "builtin")["path"], moment, [])
        changed = np.abs(shot.astype(np.int16) - without.astype(np.int16)).max(axis=2) > 48
        rows = np.flatnonzero(changed.any(axis=1))
        band = f"rows {rows[0]}-{rows[-1]} of 180" if len(rows) else "nothing"
        note("the caption is drawn on the picture", 0.003 < float(changed.mean()) < 0.35, f"{float(changed.mean()):.2%} of the frame is caption, {band}")
    core.write_json(out / "speech.json", {"setting": args.whisper, "heard": said, "words": len(words), "talk_cuts": len(talk), "captions": marks["captions"][:12],
                                         "last_captions": marks["captions"][-4:], "render_seconds": record["seconds"],
                                         "last_words": [[word["s"], word["e"], word["w"], word.get("p")] for word in words[-16:]], "left_out": heard.get("unsaid", []), "cut_off": heard.get("cut_off", [])})
    shutil.rmtree(work, ignore_errors=True)
    return finish()


def plain(word: str) -> str:
    return re.sub(r"[^a-z0-9]", "", word.lower())


def tail(args) -> int:
    """The end of a clip. Whisper can go on writing after the sound stops; nothing may be written down that is not said.

    The same recording is cut at several lengths, each cut stored the way a camera stores sound (AAC) and read back.
    What is said is taken from a longer cut heard with the careful setting: the last words of every short cut have
    to be in it, and no words that are in it may have been left out as made up. The two whole-talk runs of the
    steps before (--heard) are held against the same longer cut: they are other sound files than the cuts here,
    and a made-up ending showed up in one of them and in none of the cuts.
    """
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="sunting-field-"))
    source = fetch(args.source, work)

    def heard(seconds: float, size: str) -> dict:
        wav = work / f"cut-{seconds}.wav"
        if not wav.exists():
            camera = work / f"cut-{seconds}.m4a"
            core.ffmpeg(["-y", "-i", str(source), "-t", str(seconds), "-vn", "-c:a", "aac", "-b:a", "128k", str(camera)])
            core.ffmpeg(["-y", "-i", str(camera), "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(wav)])
        return analyze.transcribe(str(wav), size) or {"segments": [], "unsaid": []}

    def spoken(result: dict) -> list[dict]:
        return [word for segment in result["segments"] for word in segment["words"]]

    lengths = [float(part) for part in args.lengths.split(",")]
    longer = max(lengths) + 25
    reference = [word for word in spoken(heard(longer, "small")) if plain(word["w"])]
    truth = [plain(word["w"]) for word in reference]
    note("the longer cut is heard", len(truth) > 40, f"{len(truth)} words in {longer:g} s with the careful setting")
    record, left_out, wrongly, stopped, made_up, early = [], 0, [], 0, 0, []
    for size in args.whisper.split(","):
        for seconds in lengths:
            result = heard(seconds, size)
            words = spoken(result)
            said = [plain(word["w"]) for word in words]
            keep = [index for index, word in enumerate(said) if word]
            said = [said[index] for index in keep]
            blocks = SequenceMatcher(None, said, truth, autojunk=False).get_matching_blocks()
            last = max((block.a + block.size for block in blocks if block.size >= 2), default=0)
            extra = [words[index] for index in keep[last:]]
            detail = "; ".join(f"{word['w']} {word['s']}-{word['e']} p{word.get('p')}" for word in extra)
            print("tail:", size, f"{seconds:g}", json.dumps([[word["s"], word["e"], word["w"], word.get("p")] for word in words[-8:]]), flush=True)
            unsaid = result.get("unsaid", [])
            if unsaid:
                left_out += len(unsaid)
                print("left out:", size, f"{seconds:g}", json.dumps([[word["s"], word["e"], word["w"], word.get("p")] for word in unsaid]), flush=True)
                gone = [plain(word["w"]) for word in unsaid if plain(word["w"])]
                if any(truth[at : at + len(gone)] == gone for at in range(len(truth) - len(gone) + 1)):
                    wrongly.append(f"{size} at {seconds:g} s: {' '.join(word['w'] for word in unsaid)}")
            ending = result.get("cut_off", [])
            if ending:
                stopped += len(ending)
                print("cut off:", size, f"{seconds:g}", json.dumps([[word["s"], word["e"], word["w"], word.get("p")] for word in ending]), flush=True)
                for word in ending:
                    # the same word at the same place in the longer cut: it is said. Leaving it out is right only
                    # when the cut stops on it (it ends in the last 0.35 s of the cut, or after it).
                    same = [other for other in reference if plain(other["w"]) == plain(word["w"])
                            and other["s"] < word["e"] + 0.2 and other["e"] > word["s"] - 0.2]
                    if not same:
                        made_up += 1
                    elif all(other["e"] <= seconds - 0.35 for other in same):
                        early.append(f"{size} at {seconds:g} s: {word['w']} {word['s']}-{word['e']}")
            # one word may be cut in half by the end of the clip and misheard
            note(f"{size}, cut at {seconds:g} s: the last words are words that are said", len(extra) <= 1,
                 f"{len(words)} words, {len(extra)} at the end not in the longer cut" + (f": {detail}" if extra else ""))
            record.append({"setting": size, "seconds": seconds, "words": len(words), "not_said": [word["w"] for word in extra],
                           "left_out": [[word["s"], word["e"], word["w"], word.get("p")] for word in unsaid],
                           "cut_off": [[word["s"], word["e"], word["w"], word.get("p")] for word in ending]})
    cuts = len(record)
    for path in [part.strip() for part in (args.heard or "").split(",") if part.strip()]:
        whole = json.loads(Path(path).read_text(encoding="utf-8")) if Path(path).is_file() else None
        if whole is None:
            note(f"the whole talk ends on words that are said ({path})", False, "no result from the step before")
            continue
        rows = [row for row in whole.get("last_words", []) if plain(row[2])]
        blocks = SequenceMatcher(None, [plain(row[2]) for row in rows], truth, autojunk=False).get_matching_blocks()
        last = max((block.a + block.size for block in blocks if block.size >= 2), default=0)
        extra = rows[last:]
        gone = whole.get("left_out", []) + whole.get("cut_off", [])
        note(f"the whole talk ends on words that are said ({whole.get('setting', 'base')})", len(extra) <= 1,
             f"{whole.get('words')} words, {len(extra)} at the end not in the longer cut"
             + (": " + "; ".join(f"{row[2]} {row[0]}-{row[1]} p{row[3]}" for row in extra) if extra else "")
             + (f"; left out: {' '.join(word['w'] for word in gone)}" if gone else ""))
        record.append({"setting": whole.get("setting", "base"), "seconds": "whole talk", "words": whole.get("words"),
                       "not_said": [row[2] for row in extra],
                       "left_out": [[word["s"], word["e"], word["w"], word.get("p")] for word in whole.get("left_out", [])],
                       "cut_off": [[word["s"], word["e"], word["w"], word.get("p")] for word in whole.get("cut_off", [])]})
    note("no words that are said were left out as made up", not wrongly, wrongly or f"{left_out} words left out in {cuts} cuts")
    note("a last word left out as cut off is a guess or a word the cut stops on", not early,
         early or f"{stopped} words left out at the end of {cuts} cuts: {made_up} are not said there in the longer cut, "
                  f"{stopped - made_up} are words the cut stops on")
    core.write_json(out / "tail.json", record)
    shutil.rmtree(work, ignore_errors=True)
    return finish()


def sound(path, at: float, seconds: float, rate: int = 8000) -> np.ndarray:
    """A stretch of a file's sound as numbers (one channel)."""
    done = subprocess.run(
        [core.tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-ss", f"{max(at, 0.0):.3f}", "-t", f"{seconds:.3f}", "-i", str(path),
         "-vn", "-ac", "1", "-ar", str(rate), "-f", "s16le", "-"],
        capture_output=True, creationflags=core.NO_WINDOW,
    )
    return np.frombuffer(done.stdout, np.int16).astype(np.float32)


def heard_at(video, moment: float, clip, said: float, reach: float = 0.3, span: float = 0.8, rate: int = 8000):
    """Where in the clip the sound of the finished video at `moment` comes from, as seconds away from `said`, and how alike the two are (1 = the same)."""
    piece = sound(video, moment, span, rate)
    around = sound(clip, said - reach, span + 2 * reach, rate)
    if len(piece) < rate * span * 0.8 or len(around) <= len(piece):
        return None
    piece = piece - piece.mean()
    best = (0, -1.0)
    for shift in range(0, len(around) - len(piece) + 1, 8):
        other = around[shift:shift + len(piece)]
        other = other - other.mean()
        size = float(np.linalg.norm(piece) * np.linalg.norm(other))
        alike = float(piece @ other) / size if size else 0.0
        if alike > best[1]:
            best = (shift, alike)
    return round(best[0] / rate - min(reach, said), 3), round(best[1], 2)


def card(args) -> int:
    """A whole card: a talk, its second half said again in a second clip, camera files as shots, and two shots spoiled on purpose."""
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="sunting-field-"))
    source = fetch(args.source, work)
    shots = sorted(ingest.scan(args.folder), key=lambda p: p.stat().st_size)[: args.limit]
    note("camera clips found", len(shots) >= 2, f"{len(shots)} used from {args.folder}")
    if len(shots) < 2:
        return finish()
    encode = ["-vf", "scale=-2:720", "-r", "25", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k"]
    job = core.QuietJob(echo=False)

    # listen once, to find where sentences start and end: the clips are cut there, as a person stops and starts the camera
    first = work / "first"
    first.mkdir()
    core.ffmpeg(["-y", "-i", str(source), "-t", str(args.seconds + 8), *encode, str(first / "C0001.MP4")])
    listen = ingest.new_project("field card listen", str(first))
    ingest.ingest(listen, job)
    analyze.analyze(listen, job, args.whisper, None)
    words = [word for segment in analyze.load(listen, listen["clips"][0]["id"])["segments"] for word in segment["words"]]
    joins = [(a, b) for a, b in zip(words, words[1:]) if a["w"][-1:] in ".?!"]
    ends = [(a, b) for a, b in joins if args.seconds - 8 <= a["e"] <= args.seconds + 6]
    note("the talk has a sentence end to stop the camera at", bool(ends), f"{len(words)} words, {len(joins)} sentence ends")
    if not ends:
        return finish()
    last, following = min(ends, key=lambda pair: abs(pair[0]["e"] - args.seconds))
    stop = round(min(last["e"] + 0.5, (last["e"] + following["s"]) / 2 if following["s"] - last["e"] < 1.0 else last["e"] + 0.5), 2)
    middles = [(a, b) for a, b in joins if 0.3 * stop <= b["s"] <= 0.7 * stop]
    note("the talk has a sentence start to take again from", bool(middles))
    if not middles:
        return finish()
    before, again = min(middles, key=lambda pair: abs(pair[1]["s"] - stop / 2))
    start = round(max((before["e"] + again["s"]) / 2, again["s"] - 0.3), 2)
    repeated = planner.joined([word for word in words if start <= word["s"] and word["e"] <= stop])
    print(json.dumps({"first take": [0, stop], "second take": [start, stop], "said twice": repeated}), flush=True)

    clips = work / "card"
    clips.mkdir()
    core.ffmpeg(["-y", "-i", str(source), "-t", str(stop), *encode, str(clips / "C9101.MP4")])
    core.ffmpeg(["-y", "-i", str(source), "-ss", str(start), "-t", str(round(stop - start, 2)), *encode, str(clips / "C9102.MP4")])
    for path in shots:
        shutil.copyfile(path, clips / path.name)
        sidecar = path.with_name(path.stem + "M01.XML")
        if sidecar.exists():
            shutil.copyfile(sidecar, clips / sidecar.name)
    # two shots spoiled on purpose (this check's doing, not the camera's): one out of focus, one far too dark
    spoiled = {"C9001.MP4": ("out of focus", shots[0], "scale=1920:-2,gblur=sigma=12"), "C9002.MP4": ("far too dark", shots[1], "scale=1920:-2,eq=brightness=-0.45")}
    for name, (_, path, chain) in spoiled.items():
        core.ffmpeg(["-y", "-i", str(path), "-t", "6", "-vf", chain, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", str(clips / name)])
        sidecar = path.with_name(path.stem + "M01.XML")
        if sidecar.exists():
            shutil.copyfile(sidecar, clips / (Path(name).stem + "M01.XML"))

    project, counted, record = edit(clips, "field card", "day-diary", args.whisper)
    look = style.get_style("founder-pov")
    by_id = {clip["id"]: clip for clip in project["clips"]}
    name_of = lambda clip_id: by_id[clip_id]["name"]
    table = {clip["name"]: {"kind": clip["kind"], "score": clip.get("score"), "seconds": clip["duration"]} for clip in project["clips"]}
    print(json.dumps({"clips": table}), flush=True)
    talks = ("C9101.MP4", "C9102.MP4")  # named to sort after the camera files, as later clips on the card
    note("the two takes are seen as talk and every other clip as a shot",
         all(table[name]["kind"] == "talk" for name in talks) and all(row["kind"] == "broll" for name, row in table.items() if name not in talks), counted)
    good = [table[path.name]["score"] for path in shots]
    for name, (what, _, _) in spoiled.items():
        note(f"the shot that is {what} gets a lower picture score than every camera clip", table[name]["score"] < min(good), f"{table[name]['score']} against {good}")

    beats = [beat for beat in project["edl"]["beats"] if beat.get("enabled", True)]
    for beat in beats:
        where = f"{name_of(beat['clip'])} {beat['in']}-{beat['out']}" if beat["type"] != "card" else beat["text"]
        print(f"  {beat['id']:>4} {beat['role']:<6} {beat['type']:<5} {where}  | {beat.get('reason', '')[:90]}", flush=True)
    used = [(name_of(beat["clip"]), beat["in"], beat["out"]) for beat in beats if beat["type"] == "broll"]
    used += [(name_of(cut["clip"]), cut["in"], cut["out"]) for beat in beats for cut in beat.get("cutaways", [])]
    offered = {name_of(spare["clip"]) for beat in beats for spare in beat.get("alts", [])}
    for name, (what, _, _) in spoiled.items():
        note(f"the shot that is {what} is left out of the edit", name not in {row[0] for row in used}, sorted({row[0] for row in used}))
        note(f"the shot that is {what} is not offered as a swap either", name not in offered, sorted(offered))
    twice = [(a, b) for index, a in enumerate(used) for b in used[index + 1:] if a[0] == b[0] and a[1] < b[2] - 0.01 and b[1] < a[2] - 0.01]
    note("no moment of a shot is used twice", not twice, twice[:3])
    pieces = [f"{a['id']} and {b['id']} ({name_of(a['clip'])})" for a, b in zip(beats, beats[1:])
              if a["type"] == b["type"] == "broll" and a["clip"] == b["clip"]]
    note("no two cuts in a row are pieces of the same shot", not pieces, pieces)

    roles = [beat["role"] for beat in beats]
    opening = roles[: roles.index("card")] if "card" in roles else []
    note("the edit opens on three shots", opening == ["hook"] * 3 and all(beat["type"] == "broll" for beat in beats[:3]), roles[:5])
    day = next((beat for beat in beats if beat["type"] == "card"), None)
    note("then comes the DAY card", day is not None and day["text"] == "DAY 1" and roles.index("card") == len(opening), day and [day["text"], day.get("sub")])
    body = beats[roles.index("card") + 1:-1] if "card" in roles else []
    talk = [beat for beat in body if beat["type"] == "talk"]
    between = [beat for beat in body if beat["type"] == "broll"]
    over = [cut for beat in talk for cut in beat.get("cutaways", [])]
    note("then the talk, with shots between the lines or over them", len(talk) >= 2 and len(between) + len(over) >= 1 and len(talk) + len(between) == len(body),
         f"{len(talk)} talk cuts, {len(between)} shots between, {len(over)} shots over the talk")
    parted = [f"{a['id']} and {b['id']}" for a, b in zip(talk, talk[1:])
              if a["clip"] == b["clip"] and b["in"] - a["out"] <= planner.THOUGHT_PAUSE and beats.index(b) != beats.index(a) + 1]
    runs = [len(list(group)) for is_shot, group in itertools.groupby(body, key=lambda beat: beat["type"] == "broll") if is_shot]
    seen = {beat["clip"] for beat in beats if beat["role"] in ("hook", "outro") and beat["type"] == "broll"}
    padding, came_back = [], 0
    for beat in body:
        if beat["type"] != "broll":
            came_back = 0
            continue
        if beat["clip"] in seen:
            came_back += 1
            if came_back > planner.BACK:
                padding.append(beat["id"])
        seen.add(beat["clip"])
    note("no shot stands between a sentence and the one that follows straight on, and a shot seen before comes back once between two thoughts at most",
         not parted and not padding,
         f"parted: {parted or 'none'}; shots that only fill time: {padding or 'none'}; runs of shots between the thoughts: {runs}")
    # a shot over a join is one shot in two halves: the end of one take, then straight on over the start of the next
    edge = lambda beat, side: [cut for cut in beat.get("cutaways", []) if cut.get("edge") == side]
    halves = [(a, b, end) for a, b in zip(beats, beats[1:]) for end in edge(a, "end")]
    torn = [a["id"] for a, b, end in halves
            if not any(start["clip"] == end["clip"] and abs(start["in"] - end["out"]) < 0.011 for start in edge(b, "start"))]
    alone = [b["id"] for a, b in zip(beats, beats[1:]) if edge(b, "start") and not edge(a, "end")]
    faces = [a["id"] for a, b, end in halves for take in (a, b)
             if take["out"] - take["in"] - sum(cut["out"] - cut["in"] for cut in take.get("cutaways", [])) < planner.FACE - 0.011]
    note("a shot over the join of two takes runs on across it, and both takes still show the speaker",
         not torn and not alone and not faces,
         f"{len(halves)} joins covered; torn: {torn or 'none'}; half without the other: {alone or 'none'}; speaker hidden: {faces or 'none'}")
    note("it closes on one shot", roles[-1] == "outro" and beats[-1]["type"] == "broll", roles[-3:])
    note("every cut says why it is there", all(beat.get("reason") for beat in beats), [beat["id"] for beat in beats if not beat.get("reason")])
    order = [(name_of(beat["clip"]), beat["in"]) for beat in talk]
    note("the talk stays in the order it was said", order == sorted(order), order)

    # the second take: the lines said again come from the second clip only
    takes = planner.Picker(project).takes(look)
    stale = [take for take in takes if name_of(take["clip"]) == talks[0] and take["in"] >= start - 0.2]
    fresh = [take for take in takes if name_of(take["clip"]) == talks[1]]
    print(json.dumps({"lines kept": [[name_of(take["clip"]), take["in"], take["out"], take["text"][:60]] for take in takes]}), flush=True)
    note("the second take has lines to use", len(fresh) >= 1, f"{len(fresh)} lines")
    note("the lines said again are taken from the second take only", not stale, [f"{take['in']}-{take['out']} {take['text'][:50]}" for take in stale])
    texts = [analyze.normal(" ".join(phrase["text"] for phrase in beat.get("phrases", []))) for beat in talk]
    echo = [(a[:40], b[:40]) for index, a in enumerate(texts) for b in texts[index + 1:] if len(a) > 8 and SequenceMatcher(None, a, b).ratio() > 0.8]
    note("no line is said twice in the video", not echo, echo[:2])

    # the finished video: as long as planned to the frame, sound as long as picture, captions on the words
    fps = project["edl"]["fps"]
    planned = sum(render.frames(beat, fps) for beat in beats)
    streams = core.probe(record["path"])["streams"]
    picture = next(stream for stream in streams if stream["codec_type"] == "video")
    audio = next((stream for stream in streams if stream["codec_type"] == "audio"), {})
    counted_frames = int(picture.get("nb_frames") or 0)
    note("the video has the planned number of frames", counted_frames == planned, f"{counted_frames} in the file, {planned} planned at {fps} fps")
    sound_length = float(audio.get("duration") or 0)
    note("sound and picture have the same length", abs(sound_length - planned / fps) <= 0.05, f"sound {sound_length:.3f} s, picture {planned / fps:.3f} s")
    target = project["edl"]["target"]
    note("the video is about as long as the template asks", 0.4 * target <= record["seconds"] <= target + 2, f"{record['seconds']} s for a target of {target} s")
    marks = render.timeline(project["edl"], look)
    note("captions are made for the talk", len(marks["captions"]) >= len(talk), f"{len(marks['captions'])} caption lines over {len(talk)} talk cuts")
    clock, sync = 0.0, []
    for beat in beats:
        length = render.frames(beat, fps) / fps
        if beat["type"] == "talk":
            inside = [caption for caption in marks["captions"] if clock - 0.001 <= caption["at"] < clock + length]
            for caption in inside[:1] + inside[-1:] if len(inside) > 1 else inside:
                said = beat["in"] + caption["at"] - clock  # the moment of the clip this caption comes up on
                span = round(min(0.8, clock + length - caption["at"] - 0.04), 2)  # listen only as far as this cut goes
                if span < 0.3:
                    continue
                found = heard_at(record["path"], caption["at"], by_id[beat["clip"]]["path"], said, span=span)
                sync.append({"cut": beat["id"], "caption": caption["text"][:30], "at": caption["at"], "clip_time": round(said, 3), "off": found and found[0], "alike": found and found[1]})
        clock += length
    print(json.dumps({"sync": sync}), flush=True)
    measured = [row for row in sync if row["off"] is not None]
    worst = max((abs(row["off"]) for row in measured), default=9.0)
    note("under each caption the video plays the sound of its own words (measured on the finished video)",
         len(measured) >= 2 and worst <= 0.08 and min(row["alike"] for row in measured) >= 0.5,
         f"{len(measured)} captions measured, furthest off {worst} s, least alike {min((row['alike'] for row in measured), default=0)}")

    # one frame from the middle of every cut, side by side, to look at
    tiles, clock = [], 0.0
    for beat in beats:
        length = render.frames(beat, fps) / fps
        shot_file = out / f"card-{beat['id']}.jpg"
        still(record["path"], clock + length / 2, shot_file)
        tile = cv2.imread(str(shot_file))
        shot_file.unlink(missing_ok=True)
        if tile is not None:
            tile = cv2.resize(tile, (round(tile.shape[1] * 320 / tile.shape[0]), 320))
            cv2.putText(tile, f"{beat['id']} {beat['role']}", (6, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 4)
            cv2.putText(tile, f"{beat['id']} {beat['role']}", (6, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)
            tiles.append(tile)
        # a shot over the end of this take is on the screen at the join: one more still, from the middle of that half
        for cut in edge(beat, "end"):
            half = cut["out"] - cut["in"]
            join_file = out / f"card-{beat['id']}-join.jpg"
            still(record["path"], max(clock, clock + length - half / 2), join_file)
            tile = cv2.imread(str(join_file))
            join_file.unlink(missing_ok=True)
            if tile is not None:
                tile = cv2.resize(tile, (round(tile.shape[1] * 320 / tile.shape[0]), 320))
                cv2.putText(tile, f"over the end of {beat['id']}", (6, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 4)
                cv2.putText(tile, f"over the end of {beat['id']}", (6, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)
                tiles.append(tile)
        clock += length
    if tiles:
        wide = max(tile.shape[1] for tile in tiles)
        tiles = [cv2.copyMakeBorder(tile, 0, 0, 0, wide - tile.shape[1], cv2.BORDER_CONSTANT) for tile in tiles]
        per = 8
        blank = np.zeros_like(tiles[0])
        rows = [np.concatenate((tiles[index:index + per] + [blank] * per)[:per], axis=1) for index in range(0, len(tiles), per)]
        cv2.imwrite(str(out / "card-sheet.jpg"), np.concatenate(rows, axis=0))
    core.write_json(out / "card.json", {
        "clips": table, "first_take": [0, stop], "second_take": [start, stop], "said_twice": repeated,
        "beats": [{"id": beat["id"], "role": beat["role"], "type": beat["type"], "clip": name_of(beat["clip"]) if beat["type"] != "card" else "",
                   "in": beat.get("in"), "out": beat.get("out"), "reason": beat.get("reason", ""),
                   "over": [{"clip": name_of(cut["clip"]), "in": cut["in"], "out": cut["out"], "edge": cut.get("edge", "")}
                            for cut in beat.get("cutaways", [])]} for beat in beats],
        "lines_kept": [[name_of(take["clip"]), take["in"], take["out"], take["text"]] for take in takes],
        "frames": [counted_frames, planned], "seconds": record["seconds"], "sync": sync,
    })
    shutil.rmtree(work, ignore_errors=True)
    return finish()


def scene_changes(video: str) -> int:
    """ffmpeg's own scene detector, as a second opinion on how many cuts a video has."""
    done = subprocess.run([core.tool("ffmpeg"), "-hide_banner", "-i", video, "-an", "-vf", "select='gt(scene,0.3)',metadata=print:file=-", "-f", "null", "-"],
                          capture_output=True, creationflags=core.NO_WINDOW)
    return done.stdout.decode("utf-8", "replace").count("pts_time")


def cuts(args) -> int:
    """Download a video and count its cuts two ways: Sunting's measure and ffmpeg's scene detector."""
    import yt_dlp

    work = Path(tempfile.mkdtemp(prefix="sunting-field-"))
    options = {"format": "bv*[height<=480][ext=mp4]/bv*[height<=480]/b[height<=480]/b", "outtmpl": str(work / "video.%(ext)s"), "noplaylist": True, "quiet": True, "no_warnings": True}
    with yt_dlp.YoutubeDL(options) as loader:
        video = loader.prepare_filename(loader.extract_info(args.link, download=True))
    measured = style.measure(video)
    second = scene_changes(video)
    print(json.dumps({"sunting": measured["cuts"], "ffmpeg": second, "seconds": measured["seconds"], "shot_median": measured["shot_median"]}), flush=True)
    close = second > 0 and 0.6 <= measured["cuts"] / second <= 1.67
    note("the cut count agrees with ffmpeg's scene detector", close, f"Sunting {measured['cuts']}, ffmpeg {second}, over {measured['seconds']} s")
    shutil.rmtree(work, ignore_errors=True)
    return finish()


def learn(args) -> int:
    before = {path.name for path in (core.data_root() / "refs").glob("*")} if (core.data_root() / "refs").exists() else set()
    try:
        saved = style.learn(args.link, "Field reference", core.QuietJob(echo=True))
    except Exception as error:  # the honest answer when the site refuses the download
        note("the reference is downloaded and measured", False, error)
        return finish()
    learned = saved.get("learned") or saved.get("measured") or {}
    print(json.dumps({key: saved.get(key) for key in ("id", "name", "note", "source", "grade", "pace")}, default=str)[:900], flush=True)
    note("the reference is downloaded and measured", bool(saved.get("id")), learned or saved.get("note"))
    note("the learned style is saved", any(item["id"] == saved["id"] for item in style.all_styles()))
    note("three small frames of the reference are kept", len(style.reference_stills(saved["id"])) == 3)
    after = {path.name for path in (core.data_root() / "refs").glob("*")}
    note("the downloaded video is deleted after measuring", after == before, sorted(after - before))
    return finish()


def drive(args) -> int:
    """A few camera files out of a public Google Drive folder, without downloading the whole folder."""
    import gdown

    target = Path(args.folder)
    target.mkdir(parents=True, exist_ok=True)
    listed = gdown.download_folder(id=args.id, skip_download=True, quiet=True) or []
    names = {Path(item.path).name: item for item in listed}
    print(f"{len(listed)} files listed: {sorted(names)[:12]}", flush=True)
    videos = sorted(name for name in names if Path(name).suffix.lower() in ingest.VIDEO_EXT)[: args.limit]
    for name in videos:
        for wanted in (name, Path(name).stem + "M01.XML"):
            if wanted in names:
                gdown.download(id=names[wanted].id, output=str(target / wanted), quiet=True)
    got = [f"{path.name} {path.stat().st_size // 1_000_000} MB" for path in sorted(target.iterdir())]
    note("camera files downloaded", any(path.suffix.lower() in ingest.VIDEO_EXT and path.stat().st_size > 1_000_000 for path in target.iterdir()), got)
    return finish()


def titles(args) -> int:
    """The three title designs and the two caption designs, drawn by each title engine on the same marks.

    One short video per engine and design: a day card (its number rolls), the same words as a plain title
    (no roll), then a caption with a time for every word. Measured on the frames, and laid out as a sheet to look at.
    """
    from sunting import engines

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="sunting-titles-"))
    width, height, fps, seconds = 540, 960, 25, 5.0
    said = [[0.0, "THIS"], [0.3, "IS"], [0.55, "DAY"], [0.9, "TWELVE"]]
    marks = {
        "titles": [{"at": 0.2, "dur": 1.5, "text": "DAY 12", "sub": "9 DEC", "card": True},
                   {"at": 2.0, "dur": 1.5, "text": "DAY 12", "sub": "9 DEC", "card": False}],
        "captions": [{"at": 3.6, "dur": 1.2, "text": "THIS IS DAY TWELVE", "words": said}],
        "ticks": [], "seconds": seconds,
    }
    wanted = [name for name in args.engines.split(",") if name]
    for name in wanted:
        if name != "builtin" and not engines.ready(name):
            engines.install(name)
    state = {row["id"]: row for row in engines.status()}
    note("the title engines asked for are ready", all(state[name]["ready"] for name in wanted), {name: state[name]["note"] or "ready" for name in wanted})
    core.ffmpeg(["-y", "-f", "lavfi", "-i", f"color=c=0x30363d:s={width}x{height}:r={fps}:d={seconds}", "-c:v", "libx264", "-crf", "12",
                 "-pix_fmt", "yuv420p", str(work / "plain.mp4")])

    def frames_of(path: Path) -> list[np.ndarray]:
        reader, found = cv2.VideoCapture(str(path)), []
        while True:
            ok, picture = reader.read()
            if not ok:
                break
            found.append(picture)
        reader.release()
        return found

    accent_of = lambda look: np.array([int(look["text"]["accent"][spot:spot + 2], 16) for spot in (5, 3, 1)], np.int16)  # BGR
    band = slice(round(height * 0.30), round(height * 0.62))   # where a title is drawn
    lower = slice(round(height * 0.66), round(height * 0.90))  # where a caption is drawn
    rows, settled, moving = {}, {}, {}
    for name in wanted:
        for design in style.TITLE_DESIGNS:
            look = json.loads(json.dumps(style.get_style("founder-pov")))
            look["text"].update(title_design=design, caption_design="pop" if design == "rise" else "word")
            target, key = work / f"titles-{name}-{design}.mp4", f"{name} / {design}"
            try:
                if name == "builtin":
                    render.write_ass(work / "overlay.ass", marks, look, width, height)
                    inputs, graph = ["-i", "plain.mp4"], "[0:v]ass=overlay.ass[v]"
                else:
                    layer = engines.overlay_video(name, marks, look, width, height, fps, work)
                    inputs, graph = ["-i", "plain.mp4", "-i", str(layer)], f"[1:v]fps={fps}[titles];[0:v][titles]overlay=0:0:format=auto:eof_action=pass[v]"
                core.ffmpeg(["-y", *inputs, "-filter_complex", graph, "-map", "[v]", "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p",
                             "-r", str(fps), "-t", f"{seconds:.3f}", target.name], cwd=work)
                pictures = frames_of(target)
            except Exception as error:  # an engine that cannot draw is a failed check, and the others still run
                note(f"{key}: drawn", False, str(error)[-200:])
                continue
            note(f"{key}: every frame is there", len(pictures) == round(seconds * fps), f"{len(pictures)} frames")
            if len(pictures) < round(seconds * fps):
                continue
            at = lambda moment: pictures[round(moment * fps)].astype(np.int16)
            ground = at(1.85)  # between the two titles nothing is drawn
            lit = lambda picture, part: float((np.abs(picture[part] - ground[part]).max(axis=2) > 40).mean())
            accent = accent_of(look)
            tinted = lambda picture, part: np.abs(picture[part] - accent).max(axis=2) < 56
            card, plain = marks["titles"]
            rest = lit(at(card["at"] + 1.1), band)
            row = {"title share of the band": round(rest, 4)}
            note(f"{key}: the title is on the picture", rest > 0.01, f"{rest:.1%} of the title band")
            plate = float(tinted(at(card["at"] + 1.1), band).mean())
            row["accent share of the band"] = round(plate, 4)
            if design == "block":
                note(f"{key}: the words sit on a plate of the accent colour", plate > 0.06, f"{plate:.1%} of the title band is the accent colour")
            else:
                note(f"{key}: no plate in this design", plate < 0.05, f"{plate:.1%} of the title band is the accent colour")
            if design == "type":
                early = lit(at(card["at"] + 0.06), band)
                row["share two letters in"] = round(early, 4)
                note(f"{key}: the title is typed, letters first few then all", 0 < early < 0.7 * rest, f"{early:.2%} after two letters, {rest:.2%} written")
            else:
                # the card and the plain title are the same words drawn the same way; only the card's number rolls
                before = float((np.abs(at(card["at"] + 0.4)[band] - at(plain["at"] + 0.4)[band]).max(axis=2) > 40).mean())
                after = float((np.abs(at(card["at"] + 1.1)[band] - at(plain["at"] + 1.1)[band]).max(axis=2) > 40).mean())
                row["roll difference before / after"] = [round(before, 4), round(after, 4)]
                if name == "builtin":
                    note(f"{key}: no rolling number in the built-in engine, as the app says", before < 0.002 and after < 0.002, f"{before:.2%} then {after:.2%}")
                else:
                    note(f"{key}: the day number rolls up from the one before", before > 0.003 and after < before / 3,
                         f"{before:.2%} of the band differs from the plain title before the roll, {after:.2%} after it")
            caption = marks["captions"][0]
            first, last = tinted(at(caption["at"] + 0.15), lower), tinted(at(caption["at"] + 1.05), lower)
            shown = lit(at(caption["at"] + 0.6), lower)
            if look["text"]["caption_design"] == "word":
                moved = float(np.nonzero(last)[1].mean() - np.nonzero(first)[1].mean()) if first.any() and last.any() else 0.0
                row["accent word moved px"] = round(moved, 1)
                note(f"{key}: the word being said is in the accent colour and moves along the caption", moved > width * 0.15,
                     f"the accent colour moved {moved:.0f} px to the right between the first and the last word")
            else:
                share = float(first.mean() + last.mean())
                row["caption share"] = round(shown, 4)
                note(f"{key}: the caption is one colour when the whole phrase is shown", shown > 0.01 and share < 0.002, f"{shown:.1%} caption, {share:.2%} accent")
            rows[key] = row
            cell = lambda moments: np.vstack([pictures[round(moments[0] * fps)][band], pictures[round(moments[1] * fps)][lower]])
            settled[key] = cell((card["at"] + 1.1, caption["at"] + 0.4))
            moving[key] = cell((card["at"] + 0.3, caption["at"] + 1.05))
    for label, cells in (("titles-sheet.png", settled), ("titles-moving.png", moving)):
        grid = [[cells.get(f"{name} / {design}") for design in style.TITLE_DESIGNS] for name in wanted]
        blank = np.zeros_like(next(iter(cells.values()))) if cells else None
        if blank is not None:
            named = []
            for name, line in zip(wanted, grid):
                named.append([])
                for design, cell in zip(style.TITLE_DESIGNS, line):
                    cell = (cell if cell is not None else blank).copy()
                    cv2.putText(cell, f"{engines.INFO[name]['name']} / {style.TITLE_DESIGNS[design]}", (16, 34), cv2.FONT_HERSHEY_SIMPLEX, 0.62,
                                (170, 170, 170), 1, cv2.LINE_AA)
                    named[-1].append(cell)
            cv2.imwrite(str(out / label), np.vstack([np.hstack(line) for line in named]))
    core.write_json(out / "titles.json", {"engines": wanted, "designs": list(style.TITLE_DESIGNS), "numbers": rows})
    shutil.rmtree(work, ignore_errors=True)
    return finish()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    one = sub.add_parser("footage")
    one.add_argument("folder")
    one.add_argument("--camera", default="ILCE-6400")
    one.add_argument("--transform", default="slog3")
    one.add_argument("--limit", type=int, default=3)
    one.add_argument("--whisper", default="off")
    one.add_argument("--out", default="field-out")
    two = sub.add_parser("speech")
    two.add_argument("source")
    two.add_argument("--words", default="")
    two.add_argument("--seconds", type=int, default=60)
    two.add_argument("--whisper", default="base")
    two.add_argument("--out", default="field-out")
    three = sub.add_parser("learn")
    three.add_argument("link")
    five = sub.add_parser("cuts")
    five.add_argument("link")
    four = sub.add_parser("drive")
    four.add_argument("id")
    four.add_argument("folder")
    four.add_argument("--limit", type=int, default=2)
    six = sub.add_parser("titles")
    six.add_argument("--engines", default="builtin,remotion,hyperframes")
    six.add_argument("--out", default="field-out")
    eight = sub.add_parser("card")
    eight.add_argument("source")
    eight.add_argument("folder")
    eight.add_argument("--seconds", type=int, default=28)
    eight.add_argument("--limit", type=int, default=3)
    eight.add_argument("--whisper", default="base")
    eight.add_argument("--out", default="field-out")
    seven = sub.add_parser("tail")
    seven.add_argument("source")
    seven.add_argument("--lengths", default="52,54,56,58,59.4,59.6,59.8,60,60.2,60.4,62,64")
    seven.add_argument("--whisper", default="base,small")
    seven.add_argument("--heard", default="", help="speech.json files of whole-talk runs to hold against the longer cut")
    seven.add_argument("--out", default="field-out")
    args = parser.parse_args()
    return {"footage": footage, "speech": speech, "learn": learn, "drive": drive, "cuts": cuts, "titles": titles, "tail": tail, "card": card}[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
