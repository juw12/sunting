"""Styles: presets, the ffmpeg colour chain they turn into, and Style Lab measurements."""

from __future__ import annotations

import copy
import math
import time
from pathlib import Path

import cv2
import numpy as np

from . import color, core

DEFAULT = {
    "id": "",
    "name": "",
    "note": "",
    "pace": {"montage": 0.8, "broll": 1.8, "talk_max": 8.0, "talk_ratio": 0.6, "cutaway_every": 4.5},
    "grade": {
        "exposure": 0.0, "contrast": 1.0, "saturation": 1.0, "warmth": 0.0, "split": 0.0,
        "fade": 0.0, "rolloff": 0.0, "grain": 0.0, "vignette": 0.0, "sharpen": 0.0, "mono": False,
    },
    "frame": {"letterbox": 0},
    "text": {
        "font": "Bahnschrift", "caps": True, "color": "#FFFFFF", "accent": "#F2B34A",
        "captions": True, "caption_words": 4, "title_size": 1.0,
        "title_design": "rise", "caption_design": "pop",
    },
    "audio": {"nat_db": -20, "music_db": -16, "tick": True, "lufs": -14},
}

# How a title comes on: words rise from a mask over a line; dark words on a plate of the accent colour;
# typed letter by letter with a cursor. How a caption reads: the whole phrase pops in; or the word being
# said is shown in the accent colour.
TITLE_DESIGNS = {"rise": "Rise", "block": "Plate", "type": "Typed"}
CAPTION_DESIGNS = {"pop": "Whole phrase", "word": "Word being said"}

PRESETS = [
    {
        "id": "founder-pov",
        "name": "Founder POV",
        "note": "Warm, filmic, a little grain. Fast hook, day-counter card with a tick, then you talking over "
                "cutaways. My reading of the fast founder-diary vlog format; the numbers are a starting point, "
                "tune them here or learn them from a reference video.",
        "pace": {"montage": 0.7, "broll": 1.6, "talk_max": 7.0, "talk_ratio": 0.6, "cutaway_every": 4.0},
        "grade": {"contrast": 1.08, "saturation": 1.08, "warmth": 0.35, "split": 0.3, "fade": 0.035,
                  "rolloff": 0.03, "grain": 0.18, "vignette": 0.3},
        "text": {"font": "Bahnschrift", "caps": True, "accent": "#F2B34A", "title_design": "block", "caption_design": "word"},
        "audio": {"tick": True},
    },
    {
        "id": "clean-daily",
        "name": "Clean daily",
        "note": "Natural colour, no grain, calm pace. Close to what the camera recorded.",
        "pace": {"montage": 1.0, "broll": 2.2, "talk_max": 10.0, "talk_ratio": 0.7, "cutaway_every": 5.0},
        "grade": {"contrast": 1.04, "saturation": 1.05, "sharpen": 0.2},
        "text": {"font": "Segoe UI", "caps": False, "accent": "#FFFFFF"},
        "audio": {"tick": False},
    },
    {
        "id": "night-city",
        "name": "Night city",
        "note": "Cool shadows, hard contrast, cinema bars on wide video. For evening and street footage.",
        "pace": {"montage": 0.6, "broll": 1.4, "talk_max": 6.0, "talk_ratio": 0.45, "cutaway_every": 3.5},
        "grade": {"contrast": 1.16, "saturation": 0.95, "warmth": -0.3, "split": 0.5, "fade": 0.02,
                  "grain": 0.12, "vignette": 0.4},
        "frame": {"letterbox": 2.0},
        "text": {"font": "Bahnschrift", "caps": True, "accent": "#5FE0FF", "title_design": "type"},
    },
    {
        "id": "mono-doc",
        "name": "Mono documentary",
        "note": "Black and white, heavy grain, slow cuts, serif titles.",
        "pace": {"montage": 1.2, "broll": 2.6, "talk_max": 10.0, "talk_ratio": 0.65, "cutaway_every": 5.5},
        "grade": {"contrast": 1.2, "mono": True, "warmth": 0.1, "fade": 0.04, "grain": 0.3, "vignette": 0.35},
        "text": {"font": "Georgia", "caps": False, "accent": "#FFFFFF"},
        "audio": {"tick": False},
    },
]


def merged(partial: dict) -> dict:
    full = copy.deepcopy(DEFAULT)
    for key, value in partial.items():
        if isinstance(value, dict) and isinstance(full.get(key), dict):
            full[key].update(value)
        else:
            full[key] = value
    return full


def styles_dir() -> Path:
    path = core.data_root() / "styles"
    path.mkdir(parents=True, exist_ok=True)
    return path


def all_styles() -> list[dict]:
    found = [dict(merged(p), preset=True) for p in PRESETS]
    for path in sorted(styles_dir().glob("*.json")):
        found.append(dict(merged(core.read_json(path)), preset=False))
    return found


def get_style(style_id: str) -> dict:
    for item in all_styles():
        if item["id"] == style_id:
            return item
    raise KeyError(f"no style {style_id}")


def saved_or_default(style_id: str) -> dict:
    """The style a project was saved with, or the default look when that style has since been deleted."""
    try:
        return get_style(style_id)
    except KeyError:
        return get_style("founder-pov")


def save_style(data: dict) -> dict:
    """Save a user style. A preset id is never overwritten: the copy gets its own id."""
    full = merged(data)
    full.pop("preset", None)
    full.pop("refs", None)
    full["name"] = (full["name"] or "My style").strip()[:40]
    if full["text"].get("title_design") not in TITLE_DESIGNS:
        full["text"]["title_design"] = "rise"
    if full["text"].get("caption_design") not in CAPTION_DESIGNS:
        full["text"]["caption_design"] = "pop"
    wanted = core.slugify(full["id"] or full["name"])
    if wanted in {p["id"] for p in PRESETS}:
        wanted += "-mine"
    full["id"] = wanted
    core.write_json(styles_dir() / f"{wanted}.json", full)
    return dict(full, preset=False)


def delete_style(style_id: str) -> None:
    slug = core.slugify(style_id)
    (styles_dir() / f"{slug}.json").unlink(missing_ok=True)
    for still in reference_stills(slug):
        still.unlink(missing_ok=True)


def reference_stills(style_id: str) -> list[Path]:
    """Small stills kept from the reference a style was learned from (for the side-by-side)."""
    return sorted((styles_dir() / "refs").glob(f"{core.slugify(style_id)}-[0-9].jpg"))


# ------------------------------------------------------------ ffmpeg chains

def filter_path(path: str | Path) -> str:
    """A file path that survives ffmpeg's filter parser on Windows (drive colon)."""
    return "'" + str(path).replace("\\", "/").replace(":", "\\:") + "'"


def transform_filters(transform: str, lut: str = "", primaries: str = "") -> list[str]:
    """Log or HLG clip to a normal picture: the user's own camera LUT if set, else the published formulas."""
    if lut and transform != "rec709":
        return [f"lut3d=file={filter_path(lut)}"]
    return color.filters(transform, primaries)


def look_filters(style: dict, width: int, height: int) -> list[str]:
    """The style's grade as an ffmpeg filter list, applied after the input transform."""
    grade = style["grade"]
    chain = []
    if grade["exposure"]:
        chain.append(f"exposure=exposure={grade['exposure']:.3f}")
    saturation = 0 if grade["mono"] else grade["saturation"]
    chain.append(f"eq=contrast={grade['contrast']:.3f}:saturation={saturation:.3f}")
    warm, split = grade["warmth"], grade["split"]
    if warm or split:
        chain.append(
            "colorbalance="
            f"rs={0.03 * warm - 0.05 * split:.3f}:bs={-0.03 * warm + 0.08 * split:.3f}:"
            f"rm={0.10 * warm:.3f}:bm={-0.10 * warm:.3f}:"
            f"rh={0.06 * warm + 0.06 * split:.3f}:bh={-0.06 * warm - 0.06 * split:.3f}"
        )
    if grade["fade"] or grade["rolloff"]:
        chain.append(f"curves=all='0/{grade['fade']:.3f} 0.5/0.5 1/{1 - grade['rolloff']:.3f}'")
    if grade["sharpen"]:
        chain.append(f"unsharp=5:5:{0.8 * grade['sharpen']:.2f}:5:5:0")
    if grade["vignette"]:
        chain.append(f"vignette=angle={0.2 + 0.45 * grade['vignette']:.3f}")
    if grade["grain"]:
        chain.append(f"noise=alls={round(grade['grain'] * 38)}:allf=t")
    ratio = style["frame"]["letterbox"]
    if ratio and width > height:
        bar = round((height - width / ratio) / 2)
        if bar > 0:
            chain.append(f"drawbox=x=0:y=0:w=iw:h={bar}:color=black:t=fill")
            chain.append(f"drawbox=x=0:y=ih-{bar}:w=iw:h={bar}:color=black:t=fill")
    return chain


def preview_still(source: str, at: float, style: dict, transform: str = "rec709", graded: bool = True,
                  primaries: str = "") -> bytes:
    """One frame through the real grade chain, so the Style Lab shows what the render will look like."""
    import subprocess

    chain = ["scale=-2:360"]
    if graded:
        chain += transform_filters(transform, primaries=primaries) + look_filters(style, 640, 360)
    proc = subprocess.run(
        [core.tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-ss", f"{at:.2f}", "-i", source,
         "-frames:v", "1", "-vf", ",".join(chain), "-f", "image2pipe", "-c:v", "mjpeg", "-q:v", "4", "-"],
        capture_output=True,
        creationflags=core.NO_WINDOW,
    )
    if proc.returncode != 0 or not proc.stdout:
        raise RuntimeError("could not grade a preview frame")
    return proc.stdout


# ---------------------------------------------------------------- Style Lab

# How far apart two looks may be on each number before they count as fully different.
MATCH_SPAN = {"contrast": 0.25, "saturation": 0.2, "warmth": 0.25, "black": 0.08, "white": 0.1, "mid": 0.2, "split": 0.15, "corners": 0.3,
              "colour": 0.08}


def picture_numbers(small: np.ndarray) -> dict:
    """The colour numbers of one small BGR frame, and how much of its height is black bars."""
    hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
    rgb = small[:, :, ::-1].astype(np.float32) / 255
    gray = rgb @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    height = small.shape[0]
    dark = gray.mean(axis=1) < 0.03
    top = int(np.argmax(~dark)) if (~dark).any() else 0
    bottom = int(np.argmax(~dark[::-1])) if (~dark).any() else 0
    bars = (top + bottom) / height
    if top + bottom >= height * 8 // 9:  # nearly all black: measure the whole frame
        top = bottom = 0
    picture = gray[top : height - bottom]
    levels = np.percentile(picture, [1, 5, 33, 50, 67, 95, 99])
    lit = hsv[:, :, 2] > 30
    red_over_blue = (rgb[:, :, 0] - rgb[:, :, 2])[top : height - bottom]
    bright, dim = picture >= levels[4], picture <= levels[2]
    tall, wide = picture.shape
    edge_y, edge_x = max(1, tall // 5), max(1, wide // 5)
    corners = np.concatenate([picture[:edge_y, :edge_x].ravel(), picture[:edge_y, -edge_x:].ravel(),
                              picture[-edge_y:, :edge_x].ravel(), picture[-edge_y:, -edge_x:].ravel()])
    centre = picture[tall * 3 // 10 : tall * 7 // 10, wide * 3 // 10 : wide * 7 // 10]
    # How far the colours stand apart once the tint is taken away. A tint (warmth, warm highlights over cool
    # shadows) moves every pixel of one brightness the same way, so pixels are sorted into sixteen steps of
    # brightness and each step's own average colour is removed; what is left is what the saturation slider scales.
    lab = cv2.cvtColor(np.ascontiguousarray(rgb[top : height - bottom, :, ::-1]), cv2.COLOR_BGR2Lab).reshape(-1, 3)
    step = np.clip((lab[:, 0] * 0.16).astype(np.int32), 0, 15)
    counts = np.maximum(np.bincount(step, minlength=16), 1)
    left = np.stack([lab[:, channel] - (np.bincount(step, weights=lab[:, channel], minlength=16) / counts)[step] for channel in (1, 2)], axis=1)
    apart = float(np.sqrt((left ** 2).sum(axis=1).mean()) / 100)
    return {
        "black": float(levels[0]),
        "white": float(levels[6]),
        "contrast": float(levels[5] - levels[1]),
        "mid": float(levels[3]),
        "saturation": float(hsv[:, :, 1][lit].mean() / 255) if lit.any() else 0.0,
        "warmth": float((rgb[:, :, 0].mean() - rgb[:, :, 2].mean()) / (gray.mean() + 0.05)),
        # warm highlights over cool shadows: how much redder than blue the bright third is, against the dark third
        "split": float(red_over_blue[bright].mean() - red_over_blue[dim].mean()) if bright.any() and dim.any() else 0.0,
        # a vignette: how bright the corners are against the middle (what is in the shot moves this too)
        "corners": float((corners.mean() + 0.02) / (centre.mean() + 0.02)),
        "colour": apart,
        "bars": bars,
    }


def measure(video: str, limit: float = 600.0, job: core.Job | None = None) -> dict:
    """Cut rhythm and colour of a finished video: the facts a style is suggested from."""
    capture = cv2.VideoCapture(video)
    fps = capture.get(cv2.CAP_PROP_FPS) or 25.0
    total = capture.get(cv2.CAP_PROP_FRAME_COUNT) / fps if fps else 0
    hop = max(1, round(fps / 8))
    cuts, last_cut, previous, index, changing = [], 0.0, None, 0, False
    colour, grain, bars = [], [], []
    while True:
        if not capture.grab():
            break
        now = index / fps
        if now > limit:
            break
        if index % hop == 0:
            ok, frame = capture.retrieve()
            if not ok:
                break
            small = cv2.resize(frame, (160, 90))
            hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
            hist = cv2.calcHist([hsv], [0, 1, 2], None, [8, 4, 8], [0, 180, 0, 256, 0, 256])
            cv2.normalize(hist, hist)
            if previous is not None:
                was_changing = changing
                changing = cv2.compareHist(previous, hist, cv2.HISTCMP_CORREL) < 0.55
                # a run of changing frames is one transition (a dissolve, a whip pan), not a cut on every frame
                if changing and not was_changing and now - last_cut >= 0.25:
                    cuts.append(round(now, 2))
                    last_cut = now
            previous = hist
            if index % (hop * 8) == 0:
                numbers = picture_numbers(cv2.resize(frame, (160, 90), interpolation=cv2.INTER_AREA))  # averaged: the reference's grain is not colour
                bars.append(numbers.pop("bars"))
                colour.append(numbers)
                full = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).astype(np.float32)
                grain.append(float(np.median(np.abs(full - cv2.GaussianBlur(full, (0, 0), 1.5)))) / 255)
                if job and total:
                    job.update(0.3 + 0.65 * min(1.0, now / min(total, limit)), f"measuring {now:.0f}s")
        index += 1
    capture.release()
    seconds = index / fps
    edges = [0.0] + cuts + [seconds]
    shots = np.diff(edges) if len(edges) > 2 else np.array([seconds])
    mean = {key: float(np.mean([row[key] for row in colour])) if colour else 0.0 for key in MATCH_SPAN}
    bar = float(np.median(bars)) if bars else 0.0
    width = capture.get(cv2.CAP_PROP_FRAME_WIDTH) or 16
    height = capture.get(cv2.CAP_PROP_FRAME_HEIGHT) or 9
    return {
        "seconds": round(seconds, 1),
        "cuts": len(cuts),
        "cuts_per_min": round(len(cuts) / max(seconds, 1) * 60, 1),
        "shot_median": round(float(np.median(shots)), 2),
        "shot_fast": round(float(np.percentile(shots, 25)), 2),
        "shot_slow": round(float(np.percentile(shots, 75)), 2),
        **{key: round(mean[key], 3) for key in MATCH_SPAN},
        "grain": round(float(np.mean(grain)) if grain else 0.0, 4),
        "picture_ratio": round(float(width / (height * max(0.2, 1 - bar))), 2),
        "frame_ratio": round(float(width / height), 2),
    }


# What ungraded Rec.709 camera footage typically measures; a reference is compared to this.
NEUTRAL = {"saturation": 0.3, "contrast": 0.62, "warmth": 0.06, "grain": 0.004}


def suggest(measured: dict, name: str, base: dict | None = None) -> dict:
    """Turn measurements into style settings. Pace is direct; colour is an estimate against NEUTRAL."""
    def clamp(value, low, high):
        return round(float(max(low, min(high, value))), 3)

    made = merged(base or {})
    made["id"] = ""
    made["name"] = name
    made["pace"].update(
        montage=clamp(measured["shot_fast"], 0.4, 2.5),
        broll=clamp(measured["shot_median"], 0.6, 6.0),
        talk_max=clamp(measured["shot_slow"] * 1.5, 4.0, 14.0),
    )
    made["grade"].update(
        saturation=clamp(measured["saturation"] / NEUTRAL["saturation"], 0.5, 1.6),
        contrast=clamp(1 + (measured["contrast"] - NEUTRAL["contrast"]) * 0.8, 0.85, 1.35),
        warmth=clamp((measured["warmth"] - NEUTRAL["warmth"]) / 0.3, -1.0, 1.0),
        fade=clamp(measured["black"], 0.0, 0.12),
        rolloff=clamp(1 - measured["white"], 0.0, 0.1),
        grain=clamp((measured["grain"] - NEUTRAL["grain"]) / 0.02, 0.0, 0.6),
        mono=measured["saturation"] < 0.04,
    )
    wide = measured["frame_ratio"] > 1.2 and measured["picture_ratio"] > measured["frame_ratio"] + 0.15
    made["frame"]["letterbox"] = round(measured["picture_ratio"], 2) if wide else 0
    made["measured"] = measured
    return made


def learn(source: str, name: str, job: core.Job) -> dict:
    """Measure a reference (a link for yt-dlp, or a local file) and save the suggested style."""
    title = name
    downloaded = source.lower().startswith(("http://", "https://"))
    if downloaded:
        import yt_dlp

        folder = core.data_root() / "refs"
        folder.mkdir(parents=True, exist_ok=True)
        job.update(0.05, "downloading the reference (small copy, for measuring only)")
        options = {
            "format": "bv*[height<=480][ext=mp4]/bv*[height<=480]/b[height<=480]/b",
            "outtmpl": str(folder / "%(id)s.%(ext)s"),
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
            "socket_timeout": 30,
            "retries": 2,
            "max_filesize": 400 * 1024 * 1024,
        }
        # YouTube sometimes asks a plain request to sign in; its TV and Safari players are asked next
        other_players = {"extractor_args": {"youtube": {"player_client": ["tv", "web_safari", "android_vr"]}}}
        for attempt in ({}, other_players):
            try:
                with yt_dlp.YoutubeDL({**options, **attempt}) as loader:
                    info = loader.extract_info(source, download=True)
                    video = loader.prepare_filename(info)
                    title = name or info.get("title", "Reference")[:40]
                break
            except yt_dlp.utils.DownloadError as error:
                refused = "sign in" in str(error).lower() or "not a bot" in str(error).lower()
                if refused and not attempt:
                    continue
                if refused:
                    reason = "the site asked for a sign-in, which it does to some networks"
                elif "proxy" in str(error).lower() or "timed out" in str(error).lower():
                    reason = "this network blocks the site"
                else:
                    reason = str(error)[-160:]
                raise RuntimeError(f"Could not download the reference ({reason}). Download it another way and give the file path instead.") from error
    else:
        video = source.strip().strip('"')
        if not Path(video).is_file():
            raise FileNotFoundError(f"file not found: {video}")
        title = name or Path(video).stem[:40]
    job.update(0.3, "measuring cuts and colour")
    try:
        measured = measure(video, job=job)
        stills = grab_reference_stills(video, measured["seconds"])
    finally:
        if downloaded:
            Path(video).unlink(missing_ok=True)  # numbers and three small stills are kept, never the video
    made = suggest(measured, title, get_style("founder-pov"))
    made["note"] = f"Learned from a reference on {time.strftime('%d %b %Y')}: pace is measured, colour is estimated."
    made["source"] = source if source.lower().startswith("http") else Path(video).name
    saved = save_style(made)
    folder = styles_dir() / "refs"
    folder.mkdir(parents=True, exist_ok=True)
    for old in reference_stills(saved["id"]):
        old.unlink(missing_ok=True)
    for index, image in enumerate(stills):
        (folder / f"{saved['id']}-{index}.jpg").write_bytes(image)
    return saved


def grab_reference_stills(video: str, seconds: float) -> list[bytes]:
    """Three small frames of the reference, at 25, 50 and 75 percent."""
    stills = []
    for share in (0.25, 0.5, 0.75):
        try:
            stills.append(preview_still(video, max(0.0, seconds * share), DEFAULT, graded=False))
        except RuntimeError:
            continue
    return stills


def still_numbers(image: bytes) -> dict:
    """The colour numbers of one frame, measured the same way as measure() does on a video."""
    frame = cv2.imdecode(np.frombuffer(image, np.uint8), cv2.IMREAD_COLOR)
    if frame is None:
        raise RuntimeError("could not read a frame")
    numbers = picture_numbers(cv2.resize(frame, (160, 90), interpolation=cv2.INTER_AREA))  # averaged, so noise is not read as colour
    numbers.pop("bars")
    return numbers


def own_numbers(look: dict, clips: list[dict]) -> dict:
    """Average colour numbers of the user's own clips with this look on (one mid frame per clip)."""
    # Grain is left off for the measurement. It is a texture, not a colour, but its coloured specks read as
    # saturation that no slider could take away, and the matching then drained the real colour (seen on S-Log3
    # clips: the saturation slider went to 0.08 for a true 0.85).
    look = {**look, "grade": {**look["grade"], "grain": 0}}
    rows = []
    for clip in clips:
        try:
            rows.append(still_numbers(preview_still(clip["proxy"], clip["duration"] / 2, look, clip.get("transform", "rec709"),
                                              primaries=clip.get("primaries", ""))))
        except RuntimeError:
            continue
    if not rows:
        raise RuntimeError("no frame of your footage could be graded")
    return {key: round(float(np.mean([row[key] for row in rows])), 3) for key in MATCH_SPAN}


def match_score(reference: dict, yours: dict) -> int:
    """0 to 100: how close the colour numbers are. It compares numbers, not how the pictures feel."""
    gaps = [min(1.0, abs(reference[key] - yours[key]) / span) for key, span in MATCH_SPAN.items() if key in reference]
    return round(100 * (1 - float(np.mean(gaps))))


def judge_clips(clips: list[dict], limit: int = 4) -> list[dict]:
    """The clips a match is judged on: the best-scored ones, a few is enough."""
    usable = [clip for clip in clips if clip.get("proxy")]
    usable.sort(key=lambda clip: -float(clip.get("score", 0) or 0))
    return usable[:limit]


def match(look: dict, clips: list[dict]) -> dict:
    """Compare a learned look, on the user's own footage, with the numbers of its reference."""
    reference = look.get("measured")
    if not reference:
        raise ValueError("this style was not learned from a reference")
    yours = own_numbers(look, judge_clips(clips))
    return {
        "reference": {key: reference[key] for key in MATCH_SPAN if key in reference},  # a style learned before 0.4.0 has five of the nine
        "yours": yours,
        "score": match_score(reference, yours),
        "frames": len(judge_clips(clips)),
        "clips": [clip["id"] for clip in judge_clips(clips)],
    }


def tune_to_reference(look: dict, clips: list[dict], job: core.Job | None = None, rounds: int = 8, trail: list | None = None) -> dict:
    """Move the colour sliders until the user's own graded frames measure like the reference.

    learn() can only guess the grade from the reference alone. This closes the loop: grade the
    user's frames, measure them, correct, repeat, and keep the closest round.
    """
    reference = look.get("measured")
    if not reference:
        raise ValueError("this style was not learned from a reference")
    chosen = judge_clips(clips)

    def clamp(value, low, high):
        return round(float(max(low, min(high, value))), 3)

    trial = merged(look)
    trial["grade"]["mono"] = reference["saturation"] < 0.04
    best, best_score, first_score = None, -1, None
    for index in range(rounds):
        if job:
            job.update(index / rounds, f"matching the reference, round {index + 1} of {rounds}")
        yours = own_numbers(trial, chosen)
        score = match_score(reference, yours)
        if first_score is None:
            first_score = score
        if score > best_score:
            best, best_score = merged(trial), score
        grade = trial["grade"]
        if trail is not None:  # each round's sliders and what they measured, for a check that wants to see the path
            trail.append({"score": score, "yours": yours, "grade": {key: grade[key] for key in ("exposure", "contrast", "saturation", "warmth", "split", "fade", "rolloff", "vignette")}})
        if not grade["mono"]:
            # The plain saturation number rises with any tint, so on quiet footage a warm look drove this slider
            # down while warmth climbed (seen on S-Log3 clips: saturation 0.28 for a true 0.85). Colour apart
            # from the tint does not, so it is used when the reference has it.
            key = "colour" if "colour" in reference else "saturation"
            floor = 0.005 if key == "colour" else 0.02
            grade["saturation"] = clamp(grade["saturation"] * ((reference[key] + floor) / (yours[key] + floor)) ** 0.8, 0.0, 1.6)
        grade["contrast"] = clamp(grade["contrast"] + (reference["contrast"] - yours["contrast"]) * 0.7, 0.7, 1.4)
        grade["warmth"] = clamp(grade["warmth"] + (reference["warmth"] - yours["warmth"]) * 2.5, -1.0, 1.0)
        grade["fade"] = clamp(grade["fade"] + (reference["black"] - yours["black"]) * 0.8, 0.0, 0.15)
        grade["rolloff"] = clamp(grade["rolloff"] + (yours["white"] - reference["white"]) * 0.8, 0.0, 0.15)
        if "mid" in reference:  # exposure is in stops: twice as bright in the middle is one stop up
            grade["exposure"] = clamp(grade["exposure"] + math.log2((reference["mid"] + 0.02) / (yours["mid"] + 0.02)) * 0.8, -1.0, 1.0)
        if "split" in reference and not grade["mono"]:
            grade["split"] = clamp(grade["split"] + (reference["split"] - yours["split"]) * 3.0, 0.0, 1.0)
        if "corners" in reference:  # darker corners than the reference: less vignette
            grade["vignette"] = clamp(grade["vignette"] + (yours["corners"] - reference["corners"]) * 1.2, 0.0, 0.8)
    best["match"] = {"score": best_score, "before": first_score, "frames": len(chosen)}
    best["id"], best["name"] = look["id"], look["name"]
    return best


def picture_distance(first: dict, second: dict, clips: list[dict]) -> float:
    """How different two looks are on the same frames: the mean colour difference (CIE76 Delta E; about 2 is just visible).

    Frames are shrunk first, so grain, which is random, does not count as a difference.
    """
    def lab(look: dict, clip: dict) -> np.ndarray:
        image = preview_still(clip["proxy"], clip["duration"] / 2, look, clip.get("transform", "rec709"), primaries=clip.get("primaries", ""))
        frame = cv2.imdecode(np.frombuffer(image, np.uint8), cv2.IMREAD_COLOR)
        small = cv2.resize(frame, (96, 54), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
        return cv2.cvtColor(small, cv2.COLOR_BGR2Lab)

    gaps = [float(np.linalg.norm(lab(first, clip) - lab(second, clip), axis=2).mean()) for clip in clips]
    return round(float(np.mean(gaps)), 2)


def round_trip(clips: list[dict], truth: dict, folder: Path) -> dict:
    """Does a look come back? Grade the clips with a known look, learn from that video alone, match, then compare pictures.

    This is the one case where the right answer is known: the same footage, and a look made with these same sliders.
    A real reference has other footage and a grade from another tool, so it will come back less well than this.
    """
    chosen = judge_clips(clips)
    truth = merged(truth)
    reference = Path(folder) / "round-trip.mp4"
    inputs, parts = [], []
    for index, clip in enumerate(chosen):
        inputs += ["-ss", f"{max(0.0, clip['duration'] / 2 - 1.5):.2f}", "-t", "3", "-i", clip["proxy"]]
        chain = ["scale=640:360", "setsar=1", "fps=25", *transform_filters(clip.get("transform", "rec709"), primaries=clip.get("primaries", "")),
                 *look_filters(truth, 640, 360)]
        parts.append(f"[{index}:v]{','.join(chain)}[v{index}]")
    joined = "".join(f"[v{index}]" for index in range(len(chosen))) + f"concat=n={len(chosen)}:v=1:a=0[out]"
    try:
        core.ffmpeg([*inputs, "-filter_complex", ";".join(parts + [joined]), "-map", "[out]", "-c:v", "libx264", "-preset", "veryfast",
                     "-crf", "14", "-pix_fmt", "yuv420p", str(reference)])
        measured = measure(str(reference))
    finally:
        reference.unlink(missing_ok=True)
    guessed = suggest(measured, "round trip", get_style("founder-pov"))  # what learn() does with a reference
    guessed["id"] = "round-trip"
    trail: list = []
    tuned = tune_to_reference(guessed, clips, trail=trail)
    return {
        "frames": len(chosen),
        "plain": picture_distance(merged({}), truth, chosen),      # no look at all, against the known look
        "guessed": picture_distance(guessed, truth, chosen),       # learned from the video alone
        "tuned": picture_distance(tuned, truth, chosen),           # after "Match my footage"
        "score": tuned["match"],
        "grade": {key: tuned["grade"][key] for key in ("exposure", "contrast", "saturation", "warmth", "split", "fade", "rolloff")},
        "reference": {key: measured[key] for key in MATCH_SPAN},  # the known look as measured from its video
        "truth": own_numbers(truth, chosen),                      # and as measured on the frames the matching sees
        "rounds": trail,
    }
