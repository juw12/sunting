"""Turn the reviewed edit into a video: graded segments, titles and captions, mixed sound."""

from __future__ import annotations

import hashlib
import json
import math
import time
import wave
from pathlib import Path

import numpy as np

from . import color, core, engines
from .planner import beat_length, changes
from .style import look_filters, transform_filters


def even(value: float) -> int:
    return max(2, int(round(value / 2)) * 2)


def frame_size(edl: dict, mode: str) -> tuple[int, int]:
    width, height = edl["width"], edl["height"]
    if mode == "preview":
        scale = 540 / min(width, height)
        return even(width * scale), even(height * scale)
    return width, height


def geometry(width: int, height: int, fps: int, crop: float) -> str:
    """Fill the frame, cropping the long side. `crop` 0..1 slides the window sideways."""
    return (
        f"scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height}:(iw-{width})*{crop:.3f}:(ih-{height})*0.5,setsar=1,fps={fps}:start_time=0"
    )


def frames(beat: dict, fps: int) -> int:
    """A beat is a whole number of frames, so picture and sound stay the same length when beats are joined."""
    return max(1, int(round(beat_length(beat) * fps)))


def render_segment(project: dict, beat: dict, edl: dict, style: dict, mode: str, target: Path) -> None:
    """One beat as its own small file, already cropped and graded."""
    width, height = frame_size(edl, mode)
    fps = edl["fps"]
    count = frames(beat, fps)
    length = count / fps
    silence = ["-f", "lavfi", "-t", f"{length:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]
    encode = [
        "-c:v", "libx264", "-preset", "veryfast" if mode == "preview" else "medium",
        "-crf", "23" if mode == "preview" else "16", "-pix_fmt", "yuv420p",
        "-map_metadata", "-1", "-map_chapters", "-1",  # a phone clip carries where it was shot; a render must not
        "-frames:v", str(count), "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2", "-t", f"{length:.3f}", str(target),
    ]
    if beat["type"] == "card":
        core.ffmpeg(
            ["-f", "lavfi", "-t", f"{length:.3f}", "-i", f"color=c=black:s={width}x{height}:r={fps}", *silence,
             "-map", "0:v", "-map", "1:a", *encode]
        )
        return
    clips = {clip["id"]: clip for clip in project["clips"]}
    lut = project.get("lut", "")
    source_key = "proxy" if mode == "preview" else "path"

    def picture(clip: dict, crop: float) -> str:
        return ",".join([geometry(width, height, fps, crop), *transform_filters(clip["transform"], lut, clip.get("primaries", ""))])

    clip = clips[beat["clip"]]
    inputs = ["-ss", f"{beat['in']:.3f}", "-t", f"{length:.3f}", "-i", clip[source_key]]
    graph = [f"[0:v]{picture(clip, beat.get('crop', 0.5))}[m0]"]
    last = "m0"
    for number, cut in enumerate(beat.get("cutaways", []), 1):
        other = clips[cut["clip"]]
        span = min(cut["out"] - cut["in"], length)
        # a shot over an end of the take stays on that end however the take is trimmed afterwards
        at = {"start": 0.0, "end": max(0.0, length - span)}.get(cut.get("edge"), cut["at"])
        inputs += ["-ss", f"{cut['in']:.3f}", "-t", f"{span:.3f}", "-i", other[source_key]]
        graph.append(f"[{number}:v]{picture(other, 0.5)},setpts=PTS-STARTPTS+{at:.3f}/TB[c{number}]")
        graph.append(
            # over the end of a take the shot must hold to the last frame: a frame short would flash the speaker before the join
            f"[{last}][c{number}]overlay=eof_action={'repeat' if cut.get('edge') == 'end' else 'pass'}:"
            f"enable='between(t,{at:.3f},{at + span:.3f})'[m{number}]"
        )
        last = f"m{number}"
    graph.append(f"[{last}]{','.join(look_filters(style, width, height))},tpad=stop_mode=clone:stop_duration=1[v]")
    fades = f"afade=t=in:d=0.05,afade=t=out:st={max(0.0, length - 0.06):.3f}:d=0.06"
    shape = "aresample=48000,aformat=sample_fmts=s16:channel_layouts=stereo,apad"
    nat = style["audio"]["nat_db"]
    if clip["has_audio"] and beat["type"] == "talk":
        graph.append(f"[0:a]highpass=f=80,{fades},{shape}[a]")
    elif clip["has_audio"] and nat > -50:
        graph.append(f"[0:a]volume={nat}dB,{fades},{shape}[a]")
    else:
        inputs += silence
        graph.append(f"[{len(beat.get('cutaways', [])) + 1}:a]anull[a]")
    core.ffmpeg([*inputs, "-filter_complex", ";".join(graph), "-map", "[v]", "-map", "[a]", *encode])


def cut_preview(project: dict, beat: dict, edl: dict, style: dict) -> str:
    """One cut as the export will show it (crop, camera transform, look), for the Review Board.

    Made from the proxy, so it takes a second or two. The file is named after everything that
    decides the picture, so the same cut with the same look is made once and a change makes a new one.
    """
    folder = core.project_dir(project["id"]) / "cuts"
    folder.mkdir(exist_ok=True)
    clips = {clip["id"]: clip for clip in project["clips"]}
    used = [beat["clip"], *[cut["clip"] for cut in beat.get("cutaways", [])]]
    recipe = {
        "beat": {key: beat.get(key) for key in ("type", "clip", "in", "out", "crop", "cutaways")},
        "frame": [frame_size(edl, "preview"), edl["fps"]],
        "style": style,
        "lut": project.get("lut", ""),
        "clips": [[clips[name].get("transform"), clips[name].get("primaries", "")] for name in used],
    }
    name = hashlib.sha256(json.dumps(recipe, sort_keys=True, default=str).encode()).hexdigest()[:20] + ".mp4"
    target = folder / name
    if not target.exists():
        kept = sorted(folder.glob("*.mp4"), key=lambda path: path.stat().st_mtime)
        for old in kept[:-40]:  # a board has a few dozen cuts; older previews are made again when asked for
            old.unlink(missing_ok=True)
        stamp = time.time_ns()  # two asks for the same cut at once must not write the same file
        raw, ready = folder / f"{stamp}.part.mov", folder / f"{stamp}.part.mp4"
        try:
            render_segment(project, beat, edl, style, "preview", raw)
            # the segment carries plain PCM sound, which browsers do not play from an MP4
            core.ffmpeg(["-i", str(raw), "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(ready)])
            ready.replace(target)
        finally:
            raw.unlink(missing_ok=True)
            ready.unlink(missing_ok=True)
    return name


def scrub_frames(beat: dict, clip: dict, fps: float) -> tuple[int, int]:
    """First and last clip frame under the Review Board's slider: the cut and one second either side."""
    first = int(math.floor(max(0.0, beat["in"] - 1) * fps + 0.5))
    last = max(first + 1, int(math.floor(min(clip["duration"], beat["out"] + 1) * fps)) - 1)
    return first, last


def scrub_preview(project: dict, beat: dict, edl: dict, style: dict) -> dict:
    """The stretch under a cut's slider with its look and its sound, one frame of the file for each frame of the clip.

    The slider counts the clip's own frames, so this file is made at the clip's frame rate, not the edit's:
    frame k of the file is frame `first + k` of the clip. Cutaways are left out; the slider is about this clip.
    """
    folder = core.project_dir(project["id"]) / "cuts"
    folder.mkdir(exist_ok=True)
    clip = next(item for item in project["clips"] if item["id"] == beat["clip"])
    fps = float(clip.get("fps") or edl["fps"])
    first, last = scrub_frames(beat, clip, fps)
    count = last - first + 1
    width, height = frame_size(edl, "preview")
    lut = project.get("lut", "")
    recipe = {
        "scrub": [beat["clip"], first, last, beat.get("crop", 0.5), fps],
        "frame": [width, height],
        "style": style,
        "lut": lut,
        "clip": [clip.get("transform"), clip.get("primaries", "")],
    }
    name = "s" + hashlib.sha256(json.dumps(recipe, sort_keys=True, default=str).encode()).hexdigest()[:19] + ".mp4"
    target = folder / name
    if not target.exists():
        kept = sorted(folder.glob("*.mp4"), key=lambda path: path.stat().st_mtime)
        for old in kept[:-40]:
            old.unlink(missing_ok=True)
        ready = folder / f"{time.time_ns()}.part.mp4"
        picture = ",".join([
            geometry(width, height, fps, beat.get("crop", 0.5)),
            *transform_filters(clip["transform"], lut, clip.get("primaries", "")),
            *look_filters(style, width, height),
        ])
        # a quarter of a frame early: the wanted frame is the first one kept, whatever the rounding of the time
        seek = max(0.0, (first - 0.25) / fps)
        sound = ["-af", "aresample=48000", "-c:a", "aac", "-b:a", "128k", "-t", f"{count / fps:.4f}"] if clip["has_audio"] else ["-an"]
        try:
            core.ffmpeg([
                "-ss", f"{seek:.4f}", "-i", clip["proxy"], "-vf", picture, "-frames:v", str(count),
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-g", "6", "-pix_fmt", "yuv420p",
                *sound, "-movflags", "+faststart", str(ready),
            ])
            ready.replace(target)
        finally:
            ready.unlink(missing_ok=True)
    return {"file": name, "first": first, "last": last, "fps": fps}


def caption_words(phrase: dict, text: str, dur: float) -> list[list]:
    """When each word of a caption is said, in seconds from the caption's start. The times Whisper heard are
    used while the caption still has the words it heard; a caption reworded on the board is spread by letters."""
    words = text.split()
    starts = [float(value) for value in phrase.get("w") or []]
    if len(starts) != len(words):
        letters = sum(len(word) for word in words) or 1
        starts, run = [], 0
        for word in words:
            starts.append(dur * run / letters)
            run += len(word)
    placed, last = [], 0.0
    for index, (start, word) in enumerate(zip(starts, words)):
        last = 0.0 if index == 0 else max(last, min(start, dur))
        placed.append([round(last, 3), word])
    return placed


def timeline(edl: dict, style: dict) -> dict:
    """Absolute times of every title, caption and tick, from the enabled beats."""
    caps = style["text"]["caps"]
    shown = lambda text: text.upper() if caps else text
    titles, captions, ticks, clock = [], [], [], 0.0
    for beat in edl["beats"]:
        if not beat.get("enabled", True):
            continue
        length = frames(beat, edl["fps"]) / edl["fps"]
        if beat["type"] == "card":
            titles.append({"at": round(clock + 0.12, 3), "dur": round(length - 0.24, 3), "text": shown(beat["text"]),
                           "sub": shown(beat.get("sub", "")), "card": True})
            ticks.append(round(clock + 0.12, 3))
        title = beat.get("title")
        if title and title.get("text"):
            titles.append({"at": round(clock + 0.1, 3), "dur": float(title.get("dur", 2.5)), "text": shown(title["text"]),
                           "sub": shown(title.get("sub", "")), "card": False})
            ticks.append(round(clock + 0.1, 3))
        if beat["type"] == "talk" and style["text"]["captions"]:
            for phrase in beat.get("phrases", []):
                start = max(clock, clock + phrase["s"] - beat["in"])
                end = min(clock + length, clock + phrase["e"] - beat["in"] + 0.08)
                if end - start > 0.12 and phrase["text"]:
                    said = shown(phrase["text"])
                    captions.append({"at": round(start, 3), "dur": round(end - start, 3), "text": said,
                                     "words": caption_words(phrase, said, end - start)})
        clock += length
    titles.sort(key=lambda item: item["at"])
    for item, following in zip(titles, titles[1:] + [None]):
        # a title may run over the next cuts, but never into the next title or card, or past the end
        limit = (following["at"] if following else clock) - item["at"]
        item["dur"] = round(max(0.04, min(item["dur"], limit)), 3)
    return {"titles": titles, "captions": captions, "ticks": ticks if style["audio"]["tick"] else [], "seconds": round(clock, 3)}


def ass_time(seconds: float) -> str:
    centi = int(round(seconds * 100))
    return f"{centi // 360000}:{centi // 6000 % 60:02d}:{centi // 100 % 60:02d}.{centi % 100:02d}"


def ass_color(hex_color: str) -> str:
    value = hex_color.lstrip("#")
    return f"&H00{value[4:6]}{value[2:4]}{value[0:2]}".upper()


def write_ass(path: Path, marks: dict, style: dict, width: int, height: int) -> None:
    """Titles and captions as an ASS subtitle file that ffmpeg burns in (the built-in title engine)."""
    text = style["text"]
    unit = min(width, height)
    title_size = round(unit * 0.13 * text["title_size"])
    caption_size = round(unit * 0.068)
    margin = round(height * (0.2 if height > width else 0.09))
    head = "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, " \
           "Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, " \
           "Alignment, MarginL, MarginR, MarginV, Encoding"
    white, accent = ass_color(text["color"]), ass_color(text["accent"])

    def look(name: str, size: int, color: str, outline: float, align: int) -> str:
        return (f"Style: {name},{text['font']},{size},{color},{color},&H00000000,&H78000000,-1,0,0,0,100,100,"
                f"{1 if name == 'Title' else 0},0,1,{outline:.1f},{outline:.1f},{align},{round(width * 0.07)},"
                f"{round(width * 0.07)},{margin},1")

    lines = [
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {width}", f"PlayResY: {height}",
        "ScaledBorderAndShadow: yes", "WrapStyle: 0", "", "[V4+ Styles]", head,
        look("Caption", caption_size, white, unit * 0.004, 2),
        look("Title", title_size, white, unit * 0.003, 5),
        look("Sub", round(unit * 0.042), accent, unit * 0.002, 5),
        # the plate design: dark or light words on a box of the accent colour (border style 3 is a filled box)
        f"Style: Plate,{text['font']},{title_size},{ass_color(engines.ink(text['accent']))},{white},{accent},{accent},"
        f"-1,0,0,0,100,100,1,0,3,{unit * 0.022:.1f},0,5,{round(width * 0.07)},{round(width * 0.07)},{margin},1",
        "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    clean = lambda value: value.replace("{", "(").replace("}", ")").replace("\n", "\\N")
    middle = round(height * 0.46)
    design = text.get("title_design", "rise")
    tag = lambda colour: "&H" + colour[4:] + "&"  # a colour inside a line is written without the alpha byte
    for item in marks["titles"]:
        start, end = ass_time(item["at"]), ass_time(item["at"] + item["dur"])
        place = f"\\an5\\pos({width // 2},{middle})"
        if design == "block":
            # the plate wipes in from the left: the clip box opens over a quarter of a second
            wipe = f"\\clip(0,0,0,{height})\\t(0,260,\\clip(0,0,{width},{height}))"
            lines.append(f"Dialogue: 1,{start},{end},Plate,,0,0,0,,{{{place}\\fad(0,160){wipe}}}{clean(item['text'])}")
        elif design == "type":
            step = engines.type_step(item["text"])
            typed = "".join(
                clean(letter) if letter.isspace() else
                f"{{\\alpha&HFF&\\t({round(index * step * 1000)},{round(index * step * 1000) + 1},\\alpha&H00&)}}{clean(letter)}"
                for index, letter in enumerate(item["text"])
            )
            lines.append(f"Dialogue: 1,{start},{end},Title,,0,0,0,,{{{place}\\fad(0,160)}}{typed}")
        else:
            lines.append(f"Dialogue: 1,{start},{end},Title,,0,0,0,,{{{place}\\fad(90,160)}}{clean(item['text'])}")
        if item["sub"]:
            lower = middle + round(title_size * (1.0 if design == "block" else 0.78))
            lines.append(f"Dialogue: 1,{start},{end},Sub,,0,0,0,,{{\\an5\\pos({width // 2},{lower})\\fad(200,160)}}{clean(item['sub'])}")
    for item in marks["captions"]:
        words = item.get("words") or []
        if text.get("caption_design") != "word" or len(words) < 2:
            lines.append(f"Dialogue: 0,{ass_time(item['at'])},{ass_time(item['at'] + item['dur'])},Caption,,0,0,0,,{clean(item['text'])}")
            continue
        # one line per word: the same phrase each time, with the word being said in the accent colour
        for index, (begin, _) in enumerate(words):
            until = words[index + 1][0] if index + 1 < len(words) else item["dur"]
            if ass_time(item["at"] + begin) == ass_time(item["at"] + until):
                continue
            said = " ".join(
                f"{{\\c{tag(accent)}}}{clean(word)}{{\\c{tag(white)}}}" if spot == index else clean(word)
                for spot, (_, word) in enumerate(words)
            )
            lines.append(f"Dialogue: 0,{ass_time(item['at'] + begin)},{ass_time(item['at'] + until)},Caption,,0,0,0,,{said}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def write_ticks(path: Path, times: list[float], seconds: float) -> None:
    """The soft tick heard when a title lands, synthesised so no sound file ships with the app."""
    rate = 48000
    track = np.zeros(int(seconds * rate) + rate // 10, dtype=np.float32)
    span = np.arange(int(rate * 0.05)) / rate
    click = 0.32 * np.sin(2 * np.pi * 1700 * span) * np.exp(-span / 0.007)
    for at in times:
        start = int(at * rate)
        track[start : start + len(click)] += click[: len(track) - start]
    samples = (np.clip(track, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(2)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(np.repeat(samples, 2).tobytes())


def render(project: dict, style: dict, job: core.Job, mode: str = "preview", engine: str = "builtin") -> dict:
    """Render the project's current edit. Unchanged beats come from the cache, so a re-render is quick."""
    edl = project["edl"]
    if not edl:
        raise ValueError("plan the edit first")
    live = [beat for beat in edl["beats"] if beat.get("enabled", True)]
    if not live:
        raise ValueError("every beat is switched off")
    folder = core.project_dir(project["id"])
    cache = folder / "cache"
    work = folder / "work"
    out_dir = folder / "renders"
    for path in (cache, work, out_dir):
        path.mkdir(parents=True, exist_ok=True)
    width, height = frame_size(edl, mode)
    clips = {clip["id"]: clip for clip in project["clips"]}

    names = []
    for index, beat in enumerate(live):
        job.update(0.75 * index / len(live), f"cutting beat {index + 1} of {len(live)}")
        core_beat = {k: beat.get(k) for k in ("type", "clip", "in", "out", "dur", "crop", "cutaways")}
        transforms = [clips[c]["transform"] for c in [beat.get("clip")] + [x["clip"] for x in beat.get("cutaways", [])] if c]
        key = core.short_hash(core_beat, style["grade"], style["frame"], style["audio"]["nat_db"], width, height,
                              edl["fps"], mode, transforms, project.get("lut", ""), "exact-frames", f"color{color.VERSION}")
        segment = cache / f"{key}.mkv"
        if not segment.exists():
            partial = cache / f"{key}.part.mkv"
            render_segment(project, beat, edl, style, mode, partial)
            partial.replace(segment)
        names.append(segment)
    (work / "list.txt").write_text(
        "".join(f"file '{name.as_posix()}'\n" for name in names), encoding="utf-8", newline="\n"
    )

    marks = timeline(edl, style)
    total = marks["seconds"]
    fps = edl["fps"]
    joined = ["-f", "concat", "-safe", "0", "-i", "list.txt"]
    version = len(project.get("renders", [])) + 1
    target = out_dir / f"{project['id']}-{mode}-v{version}.mp4"

    # Picture and sound are made in two separate ffmpeg runs and joined after. In one run, the slow
    # loudness filter made ffmpeg drop picture frames at random (seen with ffmpeg 8.0).
    # The picture keeps the timestamps the joined segments arrive with: ffmpeg rebuilds its filters when
    # a segment differs (a black card after a clip), and a frame counter such as setpts=N starts again there.
    overlay = None
    if engine != "builtin":
        job.update(0.76, f"drawing titles with {engine}")
        overlay = engines.overlay_video(engine, marks, style, width, height, fps, work)
    if overlay:
        picture_inputs = [*joined, "-i", str(overlay)]
        picture_graph = f"[1:v]fps={fps}[titles];[0:v][titles]overlay=0:0:format=auto:eof_action=pass[v]"
    else:
        if not core.can_burn_titles():
            raise core.ToolMissing(core.NO_LIBASS)
        write_ass(work / "overlay.ass", marks, style, width, height)
        picture_inputs = joined
        picture_graph = "[0:v]ass=overlay.ass[v]"
    job.update(0.8, "titles and captions")
    # Grain on 4K camera footage can push a final past 70 Mbit/s; cap it so the file is one you can upload.
    ceiling = max(8, round(20 * width * height / (1080 * 1920)))
    core.ffmpeg(
        [*picture_inputs, "-filter_complex", picture_graph, "-map", "[v]", "-an",
         "-c:v", "libx264", "-preset", "veryfast" if mode == "preview" else "medium",
         "-crf", "23" if mode == "preview" else "18", "-maxrate", f"{ceiling}M", "-bufsize", f"{2 * ceiling}M",
         "-pix_fmt", "yuv420p", "-r", str(fps),
         "-t", f"{total:.3f}", "picture.mp4"],
        cwd=work,
    )

    sound_inputs, graph, mix, count = [*joined], [], ["[0:a]"], 1
    music = edl.get("music", {}).get("path", "")
    if music and Path(music).is_file():
        fade_out = max(0.0, total - 1.2)
        sound_inputs += ["-ss", f"{edl['music'].get('offset', 0):.3f}", "-stream_loop", "-1", "-i", music]
        graph.append("[0:a]asplit=2[voice][key]")
        graph.append(f"[{count}:a]volume={style['audio']['music_db']}dB,afade=t=in:d=0.4,afade=t=out:st={fade_out:.2f}:d=1.2,"
                     "aresample=48000,aformat=channel_layouts=stereo[music]")
        graph.append("[music][key]sidechaincompress=threshold=0.02:ratio=6:attack=15:release=350[ducked]")
        mix = ["[voice]", "[ducked]"]
        count += 1
    if marks["ticks"]:
        write_ticks(work / "ticks.wav", marks["ticks"], total)
        sound_inputs += ["-i", "ticks.wav"]
        mix.append(f"[{count}:a]")
    graph.append(f"{''.join(mix)}amix=inputs={len(mix)}:normalize=0:duration=first[mix]")
    graph.append(f"[mix]loudnorm=I={style['audio']['lufs']}:TP=-1.5:LRA=11,aresample=48000[a]")
    job.update(0.92, "mixing the sound")
    core.ffmpeg(
        [*sound_inputs, "-filter_complex", ";".join(graph), "-map", "[a]", "-vn", "-c:a", "aac", "-b:a", "192k",
         "-t", f"{total:.3f}", "sound.m4a"],
        cwd=work,
    )
    job.update(0.97, "writing the file")
    core.ffmpeg(
        ["-i", "picture.mp4", "-i", "sound.m4a", "-map", "0:v", "-map", "1:a", "-c", "copy",
         "-map_metadata", "-1", "-movflags", "+faststart", "-t", f"{total:.3f}", str(target)],
        cwd=work,
    )
    made = core.media_info(target)
    record = {
        "id": f"v{version}", "path": str(target), "mode": mode, "engine": engine if overlay else "builtin",
        "seconds": round(made["duration"], 2), "width": made["width"], "height": made["height"],
        "beats": len(live), "titles": len(marks["titles"]), "captions": len(marks["captions"]),
        "style": style["name"], "at": time.strftime("%Y-%m-%d %H:%M"),
        "size_mb": round(target.stat().st_size / 1e6, 1),
    }
    counted = changes(project.get("first_cut"), edl)
    if counted:  # how far this version is from the planner's first cut
        record["fixes"] = counted["fixes"]
    project.setdefault("renders", []).append(record)
    core.save_project(project)
    return record
