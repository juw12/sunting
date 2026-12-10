"""Look at every clip: picture quality over time, where someone speaks, and what is said."""

from __future__ import annotations

import importlib.util
import os
import re
import wave
from difflib import SequenceMatcher
from pathlib import Path

import cv2
import numpy as np

from . import color, core

SAMPLE_STEP = 0.25  # seconds between analysed frames
ANALYSIS_REV = 2  # raise when the analysis changes, so cached results are rebuilt
_MODELS: dict = {}


def visual(proxy: str, transform: str = "rec709") -> list[dict]:
    """Sharpness, brightness, motion and camera shake, sampled four times a second."""
    levels = color.grey_table(transform)  # log and HLG clips are scored as they will look, not as recorded
    capture = cv2.VideoCapture(proxy)
    fps = capture.get(cv2.CAP_PROP_FPS) or 25.0
    hop = max(1, round(fps * SAMPLE_STEP))
    samples, previous, index = [], None, 0
    while True:
        if not capture.grab():
            break
        if index % hop == 0:
            ok, frame = capture.retrieve()
            if not ok:
                break
            height = max(2, round(frame.shape[0] * 320 / frame.shape[1]))
            gray = cv2.cvtColor(cv2.resize(frame, (320, height)), cv2.COLOR_BGR2GRAY)
            if levels is not None:
                gray = cv2.LUT(gray, levels)
            current = gray.astype(np.float32)
            motion, shift = 0.0, 0.0
            if previous is not None:
                motion = float(np.abs(current - previous).mean() / 255)
                (dx, dy), _ = cv2.phaseCorrelate(previous, current)
                shift = float(np.hypot(dx, dy) / 320)
            samples.append(
                {
                    "t": round(index / fps, 3),
                    "sharp": float(cv2.Laplacian(gray, cv2.CV_64F).var()),
                    "bright": float(gray.mean() / 255),
                    "clipped": float(((gray > 250) | (gray < 5)).mean()),
                    "motion": motion,
                    "shift": shift,
                }
            )
            previous = current
        index += 1
    capture.release()
    return samples


def speech_regions(wav: str) -> tuple[list[list[float]], float]:
    """Loud-enough stretches of the audio track and how speech-like the loudness pattern is."""
    with wave.open(wav, "rb") as handle:
        rate = handle.getframerate()
        data = np.frombuffer(handle.readframes(handle.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    frame = int(rate * 0.03)
    count = len(data) // frame
    if count < 4:
        return [], 0.0
    rms = np.sqrt((data[: count * frame].reshape(count, frame) ** 2).mean(axis=1) + 1e-10)
    level = 20 * np.log10(rms)
    floor = float(np.percentile(level, 10))
    active = level > max(floor + 12, -45)
    regions, start = [], None
    for i, on in enumerate(active):
        if on and start is None:
            start = i
        elif not on and start is not None:
            regions.append([start * 0.03, i * 0.03])
            start = None
    if start is not None:
        regions.append([start * 0.03, count * 0.03])
    merged: list[list[float]] = []
    for begin, end in regions:
        if merged and begin - merged[-1][1] < 0.35:
            merged[-1][1] = end
        else:
            merged.append([begin, end])
    kept = [[round(max(0, b - 0.08), 2), round(e + 0.08, 2)] for b, e in merged if e - b >= 0.25]
    modulation = float(level.std())
    return kept, modulation


MODEL_MIRROR = "https://www.modelscope.cn/models/Systran/faster-whisper-{size}/resolve/master/{name}"
MODEL_FILES = ("config.json", "tokenizer.json", "vocabulary.txt", "model.bin")


def fetch_model(size: str):
    """The model folder, downloaded from the ModelScope copy of Systran/faster-whisper-<size> when missing.

    Returns None when that mirror cannot be reached, so the caller can try Hugging Face instead.
    """
    folder = core.data_root() / "models" / f"faster-whisper-{size}"
    try:
        for name in MODEL_FILES:
            if not (folder / name).exists():
                print(f"whisper: downloading {name} for the '{size}' model", flush=True)
                core.download(MODEL_MIRROR.format(size=size, name=name), folder / name)
        return folder
    except OSError as error:
        print(f"whisper: mirror download failed ({error})", flush=True)
        return None


def whisper_model(size: str):
    """Load faster-whisper once. Returns None when the package or the model is unavailable."""
    if size in _MODELS:
        return _MODELS[size]
    model = None
    try:
        from faster_whisper import WhisperModel

        folder = core.data_root() / "models"
        folder.mkdir(parents=True, exist_ok=True)
        local = fetch_model(size)
        if local:
            model = WhisperModel(str(local), device="cpu", compute_type="int8")
        else:
            model = WhisperModel(size, device="cpu", compute_type="int8", download_root=str(folder))
    except Exception as error:  # no package, no network for the model, or a broken download
        print(f"whisper unavailable ({type(error).__name__}: {error}); captions are off", flush=True)
    _MODELS[size] = model
    return model


def transcribe(wav: str, size: str, language: str | None = None) -> dict | None:
    model = whisper_model(size)
    if model is None:
        return None
    # Hand over samples, not a path: the wav is already 16 kHz mono, and this skips PyAV's decoder.
    with wave.open(wav, "rb") as handle:
        raw = handle.readframes(handle.getnframes())
        length = handle.getnframes() / float(handle.getframerate() or 16000)
    audio = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    # The voice filter needs onnxruntime, which has no build for every computer (an Intel Mac on a new Python
    # has none). Without it the whole clip is transcribed instead of only the parts with a voice.
    voice_filter = importlib.util.find_spec("onnxruntime") is not None
    segments, info = model.transcribe(audio, word_timestamps=True, vad_filter=voice_filter, language=language or None)
    words = [
        {"s": round(w.start, 2), "e": round(w.end, 2), "w": w.word.strip(), "p": round(w.probability, 2)}
        for segment in segments
        for w in (segment.words or [])
        if w.word.strip()
    ]
    squeezed = unsayable(words, info.language)
    said = [word for word, bad in zip(words, squeezed) if not bad]
    unsaid = [word for word, bad in zip(words, squeezed) if bad]
    ending = made_up_ending(said, length, info.language)
    if ending:
        said, unsaid = said[:-ending], unsaid + said[-ending:]
    if unsaid:
        print(f"whisper: left out {len(unsaid)} words written faster than anyone can say them: "
              + " ".join(word["w"] for word in unsaid)[:160], flush=True)
    stopped = cut_off(said, length)
    if stopped:
        said, guessed = said[:-stopped], said[-stopped:]
        print(f"whisper: left out {stopped} unsure word(s) that the end of the recording cuts: "
              + " ".join(word["w"] for word in guessed)[:160], flush=True)
    else:
        guessed = []
    return {"language": info.language, "segments": sentences(said), "unsaid": unsaid, "cut_off": guessed}


# Whisper can go on writing when the sound stops in the middle of a word. The words it makes up have to
# share the little sound that is left, so they come out faster than anyone talks. Seven words in a row
# are checked, not fewer: three or four short words can be said very fast. So a made-up ending of fewer
# than seven words is not caught. Languages written without spaces come back a character at a time and
# get a higher limit.
SAYABLE_RUN = 7
SAYABLE_RATE = 7.5
SAYABLE_RATE_UNSPACED = 14.0
UNSPACED = {"zh", "ja", "ko", "th", "yue", "lo", "km", "my"}


def unsayable(words: list[dict], language: str | None = None) -> list[bool]:
    """For every word: is it in a run of seven with more words than there is time to say them?"""
    rate = SAYABLE_RATE_UNSPACED if (language or "") in UNSPACED else SAYABLE_RATE
    marked = [False] * len(words)
    for first in range(len(words) - SAYABLE_RUN + 1):
        last = first + SAYABLE_RUN - 1
        run = words[first : last + 1]
        # every word in the run is short: a run that holds one word of normal length is talk, however fast the rest
        if run[-1]["e"] - run[0]["s"] < SAYABLE_RUN / rate and all(word["e"] - word["s"] < 2 / rate for word in run):
            marked[first : last + 1] = [True] * SAYABLE_RUN
    return marked


# A made-up ending can be shorter than seven words. A field run heard "used in research, and that's what
# you can do." where the talk goes on "research, or understanding data": six words in 0.44 s, and Whisper
# gave them 0.00 to 0.44. At the very end of a recording both signs are asked for together, so three words
# are enough: the last words, every one of them under 0.5, ending within a second of the end of the
# recording and written faster than anyone talks. Sure words are kept however fast, and so are unsure
# words there is time to say.
#
# A later field run heard the whole talk end on "research, and you're going to have to do that.": eight
# made-up words in 0.48 s, and two of them ("to" 0.82, "to" 0.54) Whisper was sure of, so the rule above
# stopped at the first and left only "do that." out. What gave the ending away was the clock: six of the
# eight words were given no time at all. So an ending with sure words inside goes too when it starts on
# an unsure word, is written faster than anyone talks, at least two thirds of it is unsure and at least
# half of its words have no length. Tested on the words of that one run; a wrong ending Whisper is sure
# of, with times that could be said, still gets through.
ENDING_RUN = 3
ENDING_GAP = 1.0
ENDING_UNSURE = 2 / 3
ENDING_TIMELESS = 0.5
NO_TIME = 0.05


def made_up_ending(words: list[dict], length: float, language: str | None = None) -> int:
    """How many words at the end are unsure and written faster than anyone can say them."""
    rate = SAYABLE_RATE_UNSPACED if (language or "") in UNSPACED else SAYABLE_RATE
    if len(words) < ENDING_RUN or length - words[-1]["e"] >= ENDING_GAP:
        return 0
    doubt = lambda word: word.get("p", 1.0) < CUT_OFF_SURE
    unsure = 0
    for word in reversed(words):
        if not doubt(word):
            break
        unsure += 1
    # the longest ending that is too fast: a slow unsure word before it stays
    plain = next((count for count in range(unsure, ENDING_RUN - 1, -1)
                  if words[-1]["e"] - words[-count]["s"] < count / rate), 0)
    # the same with sure words inside it, when the clock gives it away: most of its words have no length
    mixed = 0
    for count in range(len(words), max(plain, ENDING_RUN - 1), -1):
        run = words[-count:]
        if (doubt(run[0]) and run[-1]["e"] - run[0]["s"] < count / rate
                and sum(map(doubt, run)) >= ENDING_UNSURE * count
                and sum(word["e"] - word["s"] < NO_TIME for word in run) >= ENDING_TIMELESS * count):
            mixed = count
            break
    return max(plain, mixed)


# When a recording stops in the middle of a word, Whisper guesses the word from the piece it has, and is
# sometimes wrong ("research for scientists." where the talk goes on "research, or understanding data").
# It says so itself: the guess comes with a low probability. A last word that ends within 0.35 s of the
# end of the recording and that Whisper gives under 0.5 is left out, and so is the word before it by the
# same rule. A sure word is kept, and so is any word followed by silence.
CUT_OFF_GAP = 0.35
CUT_OFF_SURE = 0.5


def cut_off(words: list[dict], length: float) -> int:
    """How many words at the end are unsure guesses at a word the end of the recording cuts."""
    count = 0
    for word in reversed(words):
        if length - word["e"] < CUT_OFF_GAP and word.get("p", 1.0) < CUT_OFF_SURE:
            count += 1
        else:
            break
    return count


def sentences(words: list[dict]) -> list[dict]:
    """Group words into spoken lines: a new line after . ? ! or a pause, so a repeated line can be spotted."""
    lines: list[list[dict]] = []
    for word in words:
        fresh = not lines or lines[-1][-1]["w"][-1:] in ".?!" or word["s"] - lines[-1][-1]["e"] > 0.7
        if fresh:
            lines.append([])
        lines[-1].append(word)
    return [
        {"s": line[0]["s"], "e": line[-1]["e"], "text": " ".join(w["w"] for w in line), "words": line}
        for line in lines
    ]


def normal(text: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", text.lower()).strip()


def drop_retakes(segments: list[dict]) -> list[dict]:
    """When a line is said twice, keep the last take."""
    keep = []
    for i, segment in enumerate(segments):
        text = normal(segment["text"])
        repeated = any(
            len(text) > 8 and SequenceMatcher(None, text, normal(later["text"])).ratio() > 0.8
            for later in segments[i + 1 : i + 4]
        )
        segment["retake"] = repeated
        if not repeated:
            keep.append(segment)
    return keep


def analyze_clip(clip: dict, whisper_size: str, language: str | None) -> dict:
    result = {"samples": visual(clip["proxy"], clip.get("transform", "rec709")), "speech": [], "segments": [], "kind": "broll", "transcribed": False}
    if clip.get("wav") and Path(clip["wav"]).exists():
        regions, modulation = speech_regions(clip["wav"])
        result["speech"] = regions
        spoken = sum(e - b for b, e in regions)
        ratio = spoken / max(clip["duration"], 0.1)
        likely_talk = 0.2 < ratio and modulation > 6 and spoken > 1.5
        text = transcribe(clip["wav"], whisper_size, language) if whisper_size != "off" and spoken > 0.8 else None
        if text is not None:
            result["transcribed"] = True
            result["language"] = text["language"]
            result["segments"] = text["segments"]
            result["unsaid"] = text.get("unsaid", [])
            result["cut_off"] = text.get("cut_off", [])
            words = sum(len(s["words"]) for s in text["segments"])
            result["kind"] = "talk" if words >= 5 else "broll"
        elif likely_talk:
            # No transcript: treat each loud stretch as one spoken line without caption text.
            result["kind"] = "talk"
            result["segments"] = [{"s": b, "e": e, "text": "", "words": []} for b, e in regions if e - b > 0.8]
    drop_retakes(result["segments"])
    return result


def analyze(project: dict, job: core.Job, whisper_size: str = "base", language: str | None = None) -> dict:
    folder = core.project_dir(project["id"]) / "analysis"
    folder.mkdir(parents=True, exist_ok=True)
    clips = project["clips"]
    talk = 0
    for index, clip in enumerate(clips):
        job.update(index / len(clips) * 0.98, f"watching {clip['name']} ({index + 1}/{len(clips)})")
        path = folder / f"{clip['id']}.json"
        cached = core.read_json(path)
        stale = cached is None or cached.get("whisper") != whisper_size or cached.get("rev") != ANALYSIS_REV
        if not stale and cached["kind"] == "talk" and not cached["transcribed"]:
            stale = whisper_model(whisper_size) is not None  # the model arrived after the first pass
        if stale:
            cached = analyze_clip(clip, whisper_size, language)
            cached["whisper"] = whisper_size
            cached["rev"] = ANALYSIS_REV
            core.write_json(path, cached)
        clip["kind"] = cached["kind"]
        clip["transcribed"] = cached["transcribed"]
        clip["text"] = " ".join(s["text"] for s in cached["segments"] if not s.get("retake"))[:400]
        talk += cached["kind"] == "talk"
    score_project(project)
    core.save_project(project)
    return {"clips": len(clips), "talk": talk, "broll": len(clips) - talk}


def load(project: dict, clip_id: str) -> dict:
    return core.read_json(core.project_dir(project["id"]) / "analysis" / f"{clip_id}.json", {"samples": [], "segments": []})


def score_project(project: dict) -> None:
    """Give every clip a 0-100 picture score, with sharpness ranked across the whole shoot."""
    every = []
    loaded = {}
    for clip in project["clips"]:
        loaded[clip["id"]] = load(project, clip["id"])
        every.extend(np.log1p(s["sharp"]) for s in loaded[clip["id"]]["samples"])
    low, high = (np.percentile(every, [5, 95]) if every else (0.0, 1.0))
    project["sharp_range"] = [float(low), float(max(high, low + 1e-6))]
    for clip in project["clips"]:
        windows = best_windows(loaded[clip["id"]]["samples"], 2.0, 1, project["sharp_range"])
        clip["score"] = round(windows[0]["score"] * 100) if windows else 0


def sample_scores(samples: list[dict], sharp_range: list[float]) -> np.ndarray:
    """Per-sample quality 0..1: sharp, steady and well exposed."""
    if not samples:
        return np.zeros(0)
    low, high = sharp_range
    sharp = np.clip((np.log1p([s["sharp"] for s in samples]) - low) / (high - low), 0, 1)
    shift = np.array([s["shift"] for s in samples])
    jitter = np.abs(np.diff(shift, prepend=shift[0]))
    steady = 1 - np.clip(jitter / 0.012, 0, 1)
    bright = np.array([s["bright"] for s in samples])
    clipped = np.array([s["clipped"] for s in samples])
    exposure = 1 - np.clip(np.abs(bright - 0.45) / 0.45, 0, 1) * 0.6 - np.clip(clipped * 4, 0, 0.4)
    return 0.45 * sharp + 0.35 * steady + 0.2 * exposure


def best_windows(samples: list[dict], length: float, count: int, sharp_range: list[float],
                 avoid: list[list[float]] | None = None) -> list[dict]:
    """The best non-overlapping stretches of a clip, skipping the shaky first and last moments."""
    if not samples:
        return []
    scores = sample_scores(samples, sharp_range)
    times = np.array([s["t"] for s in samples])
    motion = np.array([s["motion"] for s in samples])
    end_time = times[-1] + SAMPLE_STEP
    margin = 0.4 if end_time > length + 1.0 else 0.0
    span = max(1, round(length / SAMPLE_STEP))
    found = []
    for start in range(0, max(1, len(samples) - span + 1)):
        begin = times[start]
        if begin < margin or begin + length > end_time - margin + 1e-6:
            continue
        if avoid and any(begin < b and begin + length > a for a, b in avoid):
            continue
        window = scores[start : start + span]
        found.append(
            {
                "in": round(float(begin), 2),
                "out": round(float(begin + length), 2),
                "score": round(float(window.mean() * 0.8 + window.min() * 0.2), 3),
                "motion": round(float(motion[start : start + span].mean()), 4),
            }
        )
    found.sort(key=lambda w: w["score"], reverse=True)
    chosen: list[dict] = []
    for window in found:
        if all(window["in"] >= c["out"] or window["out"] <= c["in"] for c in chosen):
            chosen.append(window)
        if len(chosen) >= count:
            break
    return chosen
