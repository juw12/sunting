"""The editor's brain: pick the best moments and lay them out as beats for the Review Board."""

from __future__ import annotations

import re
import subprocess
from collections import Counter, defaultdict
from difflib import SequenceMatcher

import numpy as np

from . import analyze, core

SIZES = {"9:16": (1080, 1920), "16:9": (1920, 1080), "1:1": (1080, 1080), "4:5": (1080, 1350)}

TEMPLATES = [
    {
        "id": "day-diary",
        "name": "Day X diary",
        "aspect": "9:16",
        "target": 40,
        "blurb": "Vertical reel. Three fast shots, the DAY card, you talking over cutaways, one closing shot.",
        "fields": [
            {"key": "day", "label": "Day number", "value": "1"},
            {"key": "title", "label": "Hook line on the first shots", "value": ""},
            {"key": "outro", "label": "Closing line", "value": ""},
        ],
        "sections": [
            {"kind": "montage", "count": 3, "role": "hook", "title": "{title}"},
            {"kind": "card", "text": "DAY {day}", "sub": "{date}"},
            {"kind": "body"},
            {"kind": "montage", "count": 1, "role": "outro", "length": "broll", "title": "{outro}"},
        ],
    },
    {
        "id": "week-recap",
        "name": "Week recap",
        "aspect": "16:9",
        "target": 150,
        "blurb": "Wide video for YouTube. Opens on your strongest line, title card, then the days in order "
                 "with a card whenever the date changes.",
        "fields": [{"key": "title", "label": "Title", "value": "A week of building"}],
        "sections": [
            {"kind": "cold_open"},
            {"kind": "card", "text": "{title}", "sub": "{date}"},
            {"kind": "body", "day_cards": True},
            {"kind": "montage", "count": 2, "role": "outro", "length": "broll"},
        ],
    },
    {
        "id": "montage",
        "name": "Music montage",
        "aspect": "9:16",
        "target": 25,
        "blurb": "No talking. Best shots only, cut to the beat of the music you pick.",
        "fields": [{"key": "title", "label": "Line on the first shots", "value": ""}],
        "sections": [
            {"kind": "montage", "count": 2, "role": "hook", "title": "{title}"},
            {"kind": "body", "talk": False, "length": "montage"},
            {"kind": "montage", "count": 1, "role": "outro", "length": "broll"},
        ],
    },
    {
        "id": "talking-point",
        "name": "Talking point",
        "aspect": "9:16",
        "target": 45,
        "blurb": "One idea to camera. Pauses and repeated takes removed, captions on, cutaways over the joins.",
        "fields": [{"key": "title", "label": "Topic line", "value": ""}],
        "sections": [{"kind": "body", "talk_ratio": 0.9, "title": "{title}"}],
    },
]


def get_template(template_id: str) -> dict:
    for template in TEMPLATES:
        if template["id"] == template_id:
            return template
    raise KeyError(f"no template {template_id}")


def beat_grid(music: str) -> dict | None:
    """Tempo and first-beat offset of a music file, from its loudness onsets."""
    proc = subprocess.run(
        [core.tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-t", "60", "-i", music,
         "-ac", "1", "-ar", "11025", "-f", "s16le", "-"],
        capture_output=True,
        creationflags=core.NO_WINDOW,
    )
    data = np.frombuffer(proc.stdout, dtype=np.int16).astype(np.float32)
    hop = 256
    frames = len(data) // hop
    if frames < 200:
        return None
    energy = np.log1p((data[: frames * hop].reshape(frames, hop) ** 2).mean(axis=1))
    onset = np.maximum(0, np.diff(energy, prepend=energy[0]))
    onset -= onset.mean()
    rate = 11025 / hop
    lags = np.arange(int(rate * 60 / 180), int(rate * 60 / 70))
    strength = [float((onset[:-lag] * onset[lag:]).sum()) for lag in lags]
    lag = int(lags[int(np.argmax(strength))])
    phase = int(np.argmax([onset[offset::lag].sum() for offset in range(lag)]))
    return {"beat": round(lag / rate, 4), "offset": round(phase / rate, 3), "bpm": round(60 * rate / lag, 1)}


def joined(words: list[dict]) -> str:
    """Words back into text. Whisper gives a web address as 'site', '.gov': no space before the dot."""
    return re.sub(r"\s+(?=[.,!?;:])", "", " ".join(word["w"] for word in words)).strip()


def spoken_lines(segments: list[dict], longest: float) -> list[dict]:
    """Words grouped into takes of at most `longest` seconds.

    A new take starts after a full stop or a long pause. A sentence that is too long is split at its last comma
    or breath, not at the word where the time ran out, and the later parts are numbered (part 1, 2, ...) so the
    planner never uses the end of a sentence without its beginning.
    """
    groups: list[dict] = []
    for segment in segments:
        if segment.get("retake"):
            continue
        words = segment["words"] or [{"s": segment["s"], "e": segment["e"], "w": "", "p": 0.6}]
        for word in words:
            if not groups:
                groups.append({"words": [word], "line": 0, "part": 0})
                continue
            current = groups[-1]
            said = current["words"]
            last = said[-1]
            gap = word["s"] - last["e"]
            stopped = last["w"][-1:] in ".?!" or not last["w"] or not word["w"]
            if (stopped and (last["e"] - said[0]["s"] >= 2.0 or current["part"])) or (gap > 0.7 and stopped) or gap > 1.5:
                groups.append({"words": [word], "line": current["line"] + 1, "part": 0})
            elif gap > 0.7:  # a breath in the middle of a sentence
                groups.append({"words": [word], "line": current["line"], "part": current["part"] + 1})
            elif word["e"] - said[0]["s"] > longest:
                carry = []
                for index in range(len(said) - 2, 0, -1):
                    pause = said[index + 1]["s"] - said[index]["e"] > 0.25
                    if (said[index]["w"][-1:] in ",;:" or pause) and said[index]["e"] - said[0]["s"] >= 1.5:
                        carry = said[index + 1:]
                        del said[index + 1:]
                        break
                groups.append({"words": carry + [word], "line": current["line"], "part": current["part"] + 1})
            else:
                said.append(word)
    return groups


class Picker:
    """Hands out b-roll windows and talk takes without using the same moment twice."""

    def __init__(self, project: dict):
        self.project = project
        self.clips = {clip["id"]: clip for clip in project["clips"]}
        self.range = project.get("sharp_range", [0.0, 1.0])
        self.analysis = {clip_id: analyze.load(project, clip_id) for clip_id in self.clips}
        self.used: dict[str, list[list[float]]] = defaultdict(list)
        shots = [c.get("score", 60) / 100 for c in self.clips.values() if c.get("kind") != "talk"]
        self.floor = 0.6 * float(np.median(shots)) if shots else 0.0

    def candidates(self, length: float) -> list[dict]:
        found = []
        for clip_id, clip in self.clips.items():
            data = self.analysis[clip_id]
            talking = clip.get("kind") == "talk"
            if talking and sum(e - b for b, e in data.get("speech", [])) > 0.4 * clip["duration"]:
                continue  # a clip of someone talking to camera is not b-roll
            spoken = [[s["s"] - 0.2, s["e"] + 0.2] for s in data["segments"]] if talking else []
            avoid = spoken + self.used[clip_id]
            windows = analyze.best_windows(data["samples"], length, 3, self.range, avoid)
            if not windows and not avoid and 0.6 <= clip["duration"] < length + 1.0:
                whole = analyze.best_windows(data["samples"], min(length, clip["duration"]), 1, self.range)
                windows = whole
            for window in windows:
                penalty = 0.15 * len(self.used[clip_id]) + (0.2 if clip.get("kind") == "talk" else 0.0)
                found.append(dict(window, clip=clip_id, rank=window["score"] - penalty))
        found.sort(key=lambda w: w["rank"], reverse=True)
        strong = [w for w in found if w["score"] >= self.floor]
        # Soft or dark shots are left out; they are only used when the footage has nothing better at all.
        return strong or ([] if any(self.used.values()) else found)

    def broll(self, length: float, count: int, lively: bool = False) -> list[dict]:
        """The `count` best unused windows of this length, plus spare ones as alternatives."""
        picked = []
        for _ in range(count):
            options = self.candidates(length)
            if lively:
                options.sort(key=lambda w: w["rank"] + min(w["motion"], 0.05) * 4, reverse=True)
            if not options:
                break
            best = options[0]
            self.used[best["clip"]].append([best["in"], best["out"]])
            picked.append(best)
        spare = [
            {"clip": w["clip"], "in": w["in"], "out": w["out"], "score": w["score"]}
            for w in self.candidates(length)[:3]
        ]
        for window in picked:
            window["alts"] = spare
        return picked

    def visual_score(self, clip_id: str, start: float, end: float) -> float:
        samples = [s for s in self.analysis[clip_id]["samples"] if start <= s["t"] <= end]
        scores = analyze.sample_scores(samples, self.range)
        return float(scores.mean()) if len(scores) else 0.5

    def takes(self, style: dict) -> list[dict]:
        """Spoken lines, cut at pauses and sentence ends, never longer than the style allows."""
        longest = style["pace"]["talk_max"]
        per = max(1, int(style["text"]["caption_words"]))
        takes = []
        for clip_id, clip in self.clips.items():
            if clip.get("kind") != "talk":
                continue
            for line in spoken_lines(self.analysis[clip_id]["segments"], longest):
                group = line["words"]
                start = max(0.0, group[0]["s"] - 0.12)
                end = min(clip["duration"], group[-1]["e"] + 0.18)
                if end - start < 0.8:
                    continue
                phrases, chunk = [], []
                for i, word in enumerate(group):
                    if not word["w"]:
                        continue
                    chunk.append(word)
                    pause = i + 1 < len(group) and group[i + 1]["s"] - word["e"] > 0.35
                    if len(chunk) >= per or word["w"][-1:] in ",.?!" or pause or i + 1 == len(group):
                        text = joined(chunk).strip(" ,.")
                        phrases.append({"s": chunk[0]["s"], "e": chunk[-1]["e"], "text": text,
                                        "w": [round(said["s"] - chunk[0]["s"], 2) for said in chunk]})
                        chunk = []
                sure = float(np.mean([w["p"] for w in group]))
                score = 0.4 * sure + 0.4 * self.visual_score(clip_id, start, end) + 0.2 * min((end - start) / 4, 1)
                takes.append(
                    {
                        "clip": clip_id,
                        "in": round(start, 2),
                        "out": round(end, 2),
                        "phrases": phrases,
                        "score": round(score, 3),
                        "text": joined(group),
                        "line": line["line"],
                        "part": line["part"],
                    }
                )
        # The same line said again in a later clip is a retake too: keep the last one.
        takes.sort(key=lambda t: (self.clips[t["clip"]]["created"], self.clips[t["clip"]]["name"], t["in"]))
        kept = []
        for index, take in enumerate(takes):
            text = analyze.normal(take["text"])
            again = any(
                len(text) > 8 and SequenceMatcher(None, text, analyze.normal(later["text"])).ratio() > 0.8
                for later in takes[index + 1 : index + 4]
            )
            if not again:
                kept.append(take)
        return kept


def timeline_fps(clips) -> int:
    """The shoot's most common frame rate; 50p and 60p footage lands on a 25 or 30 timeline."""
    rates = [round(clip["fps"]) for clip in clips]
    common = max(set(rates), key=rates.count)
    return {24: 24, 25: 25, 30: 30, 50: 25, 60: 30}.get(common, 25)


def describe(window: dict) -> str:
    feel = "moving shot" if window.get("motion", 0) > 0.03 else "steady shot"
    return f"{feel}, picture score {window['score'] * 100:.0f}"


def same_shot_joins(beats: list[dict]) -> int:
    """How many times two cuts in a row are pieces of the same clip."""
    return sum(1 for a, b in zip(beats, beats[1:]) if a["type"] == b["type"] == "broll" and a["clip"] == b["clip"])


def untangle(beats: list[dict], day=lambda beat: "") -> list[dict]:
    """Two pieces of one clip back to back look like a jump. Where another shot of the same day can go between them, it does.

    Only the plain shots of the body change places (never a hook, a closing shot, a shot that carries a title, a talk cut
    or a card), each with the nearest shot that helps, so the order of the day is kept as far as it can be.
    """
    free = lambda beat: beat["type"] == "broll" and beat.get("role") == "broll" and not beat.get("title")
    for _ in range(len(beats)):
        now = same_shot_joins(beats)
        swap = None
        for index in range(1, len(beats)):
            a, b = beats[index - 1], beats[index]
            if not (a["type"] == b["type"] == "broll" and a["clip"] == b["clip"]):
                continue
            for mine in (index, index - 1):
                if not free(beats[mine]):
                    continue
                for other in sorted(range(len(beats)), key=lambda place: abs(place - mine)):
                    if other == mine or not free(beats[other]) or beats[other]["clip"] == beats[mine]["clip"] or day(beats[other]) != day(beats[mine]):
                        continue
                    beats[mine], beats[other] = beats[other], beats[mine]
                    better = same_shot_joins(beats) < now
                    beats[mine], beats[other] = beats[other], beats[mine]
                    if better:
                        swap = (mine, other)
                        break
                if swap:
                    break
            if swap:
                break
        if not swap:
            break
        beats[swap[0]], beats[swap[1]] = beats[swap[1]], beats[swap[0]]
    return beats


THOUGHT_PAUSE = 1.5  # seconds of the recording between two kept sentences after which the second is a new thought
BACK = 1  # shots the viewer has already seen that may come back between two thoughts
COVER = 1.0  # seconds: the longest a shot lies over each side of the join between two takes
FACE = 1.0  # seconds of the speaker that stay in view in a take that has a shot over one of its ends


def cover_half(window: dict, fps: int) -> float:
    """How long a shot lies over each side of a join: half of it, COVER at most, in whole frames. 0 when that is too short to read."""
    half = int(min((window["out"] - window["in"]) / 2, COVER) * fps + 1e-6) / fps
    return round(half, 3) if half >= 0.5 else 0.0


def new_thought(before: dict, after: dict) -> bool:
    """Is `after` the start of something new, so that shots may go in front of it?"""
    if after["clip"] != before["clip"]:
        return True
    if after["part"] and after["line"] == before["line"]:
        return False  # the second half of one sentence
    return after["in"] - before["out"] > THOUGHT_PAUSE


def plan(project: dict, style: dict, template: dict, params: dict | None = None) -> dict:
    """Build the edit: a list of beats (shots, talking takes, cards) that fits the template's length."""
    params = dict(params or {})
    if not project.get("clips"):
        raise ValueError("no footage yet")
    aspect = params.get("aspect") or template["aspect"]
    width, height = SIZES[aspect]
    target = float(params.get("target") or template["target"])
    picker = Picker(project)
    clips = picker.clips
    order = lambda item: (clips[item["clip"]]["created"], clips[item["clip"]]["name"], item["in"])
    fields = {f["key"]: f["value"] for f in template["fields"]}
    fields.update({k: str(v) for k, v in params.items() if v not in (None, "")})
    first_day = min(c["created"] for c in clips.values())[:10]
    fields.setdefault("date", first_day)
    fill = lambda text: (text or "").format_map(defaultdict(str, fields)).strip()

    pace = dict(style["pace"])
    music = params.get("music") or ""
    grid = beat_grid(music) if music else None
    if grid and template["id"] == "montage":
        for key in ("montage", "broll"):
            pace[key] = max(1, round(pace[key] / grid["beat"])) * grid["beat"]
    lengths = {"montage": pace["montage"], "broll": pace["broll"]}

    takes = picker.takes(style)
    fps = timeline_fps(clips.values())
    beats: list[dict] = []

    def shot(window: dict, role: str) -> dict:
        return {
            "type": "broll", "clip": window["clip"], "in": window["in"], "out": window["out"], "role": role,
            "score": window["score"], "reason": describe(window), "alts": window.get("alts", []),
        }

    def talk(take: dict, role: str = "talk") -> dict:
        said = take["text"][:70]
        label = "goes on" if take.get("part") else "says"
        return {
            "type": "talk", "clip": take["clip"], "in": take["in"], "out": take["out"], "role": role,
            "score": take["score"], "phrases": take["phrases"], "cutaways": [],
            "reason": f'{label}: "{said}"' if said else "speech (no transcript)",
        }

    fixed = 0.0
    for section in template["sections"]:
        if section["kind"] == "montage":
            fixed += section["count"] * lengths[section.get("length", "montage")]
        elif section["kind"] == "card":
            fixed += 1.5
    budget = max(4.0, target - fixed)

    parts: dict[int, list[dict]] = {}
    first_pick = sorted(range(len(template["sections"])), key=lambda i: template["sections"][i]["kind"] != "montage")
    for index in first_pick:  # hook and outro choose their shots before the body uses up the best ones
        section = template["sections"][index]
        beats = parts.setdefault(index, [])
        kind = section["kind"]
        if kind == "montage":
            length = lengths[section.get("length", "montage")]
            role = section.get("role", "broll")
            windows = picker.broll(length, section["count"], lively=role == "hook")
            if role != "hook":
                windows.sort(key=order)
            made = [shot(w, role) for w in windows]
            text = fill(section.get("title"))
            if made and text:
                made[0]["title"] = {"text": text, "sub": "", "dur": round(min(3.0, sum(b["out"] - b["in"] for b in made)), 2)}
            beats += made
        elif kind == "card":
            beats.append({"type": "card", "dur": 1.5, "text": fill(section["text"]), "sub": fill(section.get("sub")), "role": "card", "reason": "title card"})
        elif kind == "cold_open":
            opening = [t for t in takes if not t["part"]] or takes  # a hook is the start of a sentence
            short = [t for t in opening if t["out"] - t["in"] <= 6.0] or opening
            if short:
                best = max(short, key=lambda t: t["score"])
                takes = [t for t in takes if (t["clip"], t["line"]) != (best["clip"], best["line"])]
                budget -= best["out"] - best["in"]
                beats.append(talk(best, "hook"))
        elif kind == "body":
            use_talk = section.get("talk", True) and bool(takes)
            ratio = section.get("talk_ratio", pace["talk_ratio"])
            talk_budget = budget * ratio if use_talk else 0.0
            chosen, spent = [], 0.0
            for take in sorted(takes, key=lambda t: t["score"], reverse=True):
                if take in chosen:
                    continue
                # the end of a sentence only goes in together with its beginning
                whole = [t for t in takes if (t["clip"], t["line"]) == (take["clip"], take["line"]) and t["part"] < take["part"] and t not in chosen] + [take]
                length = sum(t["out"] - t["in"] for t in whole)
                if spent + length <= talk_budget or (not chosen and length <= budget):
                    chosen += whole
                    spent += length
            chosen.sort(key=order)
            length = lengths[section.get("length", "broll")]
            room = max(0.0, budget - spent)
            sources = sum(1 for c in clips.values() if c.get("kind") != "talk") or len(clips)
            if room / length > 3 * sources:
                # Thin footage: fewer, longer shots instead of slicing one clip into back-to-back pieces.
                longer = min(room / (3 * sources), 3.0)
                if grid:
                    longer = max(1, round(longer / grid["beat"])) * grid["beat"]
                length = max(length, round(longer, 2))
            wanted = int(room / length)
            cut_count = sum(1 for t in chosen if t["out"] - t["in"] > pace["cutaway_every"] + 1.5)
            windows = sorted(picker.broll(length, wanted + cut_count), key=order)
            cut_windows = windows[:cut_count] if len(windows) > wanted else []
            fill_windows = [w for w in windows if w not in cut_windows]
            made = []
            if chosen:
                slots = len(chosen)
                # Shots go between thoughts: where the clip changes or the talk really stops. A sentence that follows
                # straight on (a question and its answer) stays with the one before it, and so do the two halves of one.
                gaps = [i for i in range(slots - 1) if new_thought(chosen[i], chosen[i + 1])]
                if index + 1 == len(template["sections"]) or not gaps:
                    gaps.append(slots - 1)  # nothing closes the edit after the talk, or the talk is one thought
                share = [0] * slots
                # The target is a ceiling, not a quota. A shot the viewer has not seen yet is shown once. One that the
                # opening or the close already showed, or a second piece of one, comes back only where a gap would
                # otherwise have nothing: BACK of them, no more. Pieces that would only pad the talk are left out.
                ranked = sorted(fill_windows, key=lambda w: w["score"], reverse=True)
                once = list({w["clip"]: w for w in reversed(ranked)}.values())[::-1]
                shown = Counter(b["clip"] for made_so_far in parts.values() for b in made_so_far if b["type"] == "broll")
                fresh = [w for w in once if w["clip"] not in shown]
                # of the shots seen before, the one seen least often comes back first
                seen = sorted((w for w in once if w["clip"] in shown), key=lambda w: shown[w["clip"]]) \
                    + [w for w in ranked if not any(w is first for first in once)]
                for number in range(len(fresh)):
                    share[gaps[number % len(gaps)]] += 1
                bare = [gap for gap in gaps if not share[gap]]
                back = seen[:BACK * len(bare)]
                # A shot the viewer has seen already does not stop the talk a second time. Where two takes meet it lies
                # over the join, half on the end of one and half on the start of the next, and the talk goes on under
                # it. After the last take, or where a take is too short to lose an end, it stands between as before.
                over, between, hidden = {}, [], Counter()
                faces = lambda gap, half: all(chosen[i]["out"] - chosen[i]["in"] - hidden[i] - half >= FACE for i in (gap, gap + 1))
                placed = [(bare[number % len(bare)], window) for number, window in enumerate(back)]
                served = {gap for gap, _ in placed}
                # On a thin card no piece as long as this section's shots may be left for a gap. A join needs less:
                # twice COVER at most. (The opening and the close have chosen their shots already.)
                for gap in bare:
                    if gap not in served and gap + 1 < slots and faces(gap, 0.5):
                        piece = picker.broll(max(1.2, min(length, 2 * COVER)), 1) or picker.broll(1.2, 1)
                        placed += [(gap, dict(window, short=True)) for window in piece]
                for gap, window in placed:
                    if gap in over:
                        continue  # one shot over a join is enough: a second one would stop the talk after all
                    half = cover_half(window, fps) if gap + 1 < slots and not share[gap] else 0.0
                    if half and faces(gap, half):
                        over[gap] = (window, half)
                        hidden.update({gap: half, gap + 1: half})
                    elif not window.get("short"):  # a short piece was only picked to lie over a join
                        share[gap] += 1
                        between.append(window)
                fill_windows = sorted(fresh + between, key=order)
                queue = list(fill_windows)
                for number, (take, extra) in enumerate(zip(chosen, share)):
                    beat = talk(take)
                    length_take = take["out"] - take["in"]
                    if number - 1 in over:
                        window, half = over[number - 1]
                        beat["cutaways"].append({"clip": window["clip"], "in": round(window["in"] + half, 2),
                                                 "out": round(window["in"] + 2 * half, 2), "at": 0.0, "edge": "start"})
                    if cut_windows and length_take > pace["cutaway_every"] + 1.5:
                        window = cut_windows.pop(0)
                        span = round(min(window["out"] - window["in"], length_take - 3.0), 2)
                        beat["cutaways"].append({"clip": window["clip"], "in": window["in"], "out": round(window["in"] + span, 2), "at": 2.0})
                    if number in over:
                        window, half = over[number]
                        beat["cutaways"].append({"clip": window["clip"], "in": window["in"], "out": round(window["in"] + half, 2),
                                                 "at": round(length_take - half, 2), "edge": "end"})
                    made.append(beat)
                    for _ in range(extra):
                        made.append(shot(queue.pop(0), "broll"))
            else:
                made = [shot(w, "broll") for w in fill_windows]
            text = fill(section.get("title"))
            if made and text:
                made[0]["title"] = {"text": text, "sub": "", "dur": 2.5}
            if section.get("day_cards"):
                dated, day, number = [], "", 0
                for beat in made:
                    this_day = clips[beat["clip"]]["created"][:10]
                    if this_day != day:
                        day, number = this_day, number + 1
                        dated.append({"type": "card", "dur": 1.5, "text": f"DAY {number}", "sub": this_day, "role": "card", "reason": "date changed"})
                    dated.append(beat)
                made = dated
            beats += made

    beats = [beat for index in sorted(parts) for beat in parts[index]]
    if not any(b["type"] != "card" for b in beats):
        raise ValueError("nothing usable found in the footage")
    untangle(beats, lambda beat: clips[beat["clip"]]["created"][:10])
    for number, beat in enumerate(beats, 1):
        beat["id"] = f"b{number}"
        beat.setdefault("enabled", True)
        beat.setdefault("crop", 0.5)
        beat.setdefault("status", "")
        beat.setdefault("note", "")
    edl = {
        "aspect": aspect, "width": width, "height": height, "fps": fps,
        "style": style["id"], "template": template["id"], "target": target, "beats": beats,
        "music": {"path": music, "offset": grid["offset"] if grid else 0.0, "bpm": grid["bpm"] if grid else 0},
    }
    return edl


def beat_length(beat: dict) -> float:
    return float(beat["dur"]) if beat["type"] == "card" else round(beat["out"] - beat["in"], 3)


def picture_changes(live: list[dict]) -> int:
    """How often the picture changes. A shot over the middle of a take is two changes, one over an end is one,
    and a join that one shot lies across is none: the picture changes before it and after it, not at it."""
    edges = lambda beat, edge: [cut for cut in beat.get("cutaways", []) if cut.get("edge") == edge]
    cuts = max(0, len(live) - 1)
    for beat in live:
        cuts += sum(1 if cut.get("edge") else 2 for cut in beat.get("cutaways", []))
    for a, b in zip(live, live[1:]):
        if any(end["clip"] == start["clip"] for end in edges(a, "end") for start in edges(b, "start")):
            cuts -= 1
    return cuts


def summary(edl: dict) -> dict:
    live = [b for b in edl["beats"] if b.get("enabled", True)]
    total = sum(beat_length(b) for b in live)
    cuts = picture_changes(live)
    return {
        "seconds": round(total, 1),
        "beats": len(live),
        "cuts_per_min": round(cuts / total * 60, 1) if total else 0,
        "talk_seconds": round(sum(beat_length(b) for b in live if b["type"] == "talk"), 1),
    }


def beat_text(beat: dict) -> str:
    """Every word a viewer reads on this cut: the card, the title, the captions."""
    title = beat.get("title") or {}
    words = [beat.get("text", ""), beat.get("sub", ""), title.get("text", ""), title.get("sub", "")] if beat["type"] == "card" \
        else [title.get("text", ""), title.get("sub", "")]
    words += [phrase.get("text", "") for phrase in beat.get("phrases", [])]
    return "|".join(str(word).strip() for word in words)


def shots_over(beat: dict) -> list[list]:
    """The shots that lie over a take: which clip, from where to where, and over which part of the take."""
    return [[cut["clip"], round(float(cut["in"]), 2), round(float(cut["out"]), 2), cut.get("edge") or "middle"] for cut in beat.get("cutaways", [])]


def first_cut(edl: dict) -> list[dict]:
    """The cut list as the planner made it, kept small, so that what a person changes afterwards can be counted."""
    kept = []
    for beat in edl["beats"]:
        if not beat.get("enabled", True):
            continue
        row = {"id": beat["id"], "type": beat["type"], "text": beat_text(beat)}
        if beat["type"] == "card":
            row["dur"] = round(float(beat["dur"]), 2)
        else:
            row.update({"clip": beat["clip"], "in": round(float(beat["in"]), 2), "out": round(float(beat["out"]), 2)})
            if beat["type"] == "talk":
                row["over"] = shots_over(beat)
        kept.append(row)
    return kept


def in_order(positions: list[int]) -> int:
    """How many of these are already in rising order (the longest run that needs no move)."""
    import bisect

    tails: list[int] = []
    for position in positions:
        spot = bisect.bisect_left(tails, position)
        if spot == len(tails):
            tails.append(position)
        else:
            tails[spot] = position
    return len(tails)


def changes(first: list[dict] | None, edl: dict | None) -> dict | None:
    """What a person changed after the planner's first cut. One cut counts once, however much was done to it.

    dropped: a cut of the first cut that is gone or switched off.   added: a cut the planner did not make.
    swapped: another shot in its place.   trimmed: the same shot, a different start or end (or card length).
    reworded: a title, card or caption text was edited.   moved: cuts that had to move to get today's order.
    uncovered: a shot that lay over a take was taken off (first cuts kept before 0.11.0 do not say which lay there).
    Marks (good / to fix) and notes are not changes. None for an edit made before this was kept.
    """
    if not first or not edl:
        return None
    before = {row["id"]: row for row in first}
    now = [beat for beat in edl["beats"] if beat.get("enabled", True)]
    seen = {beat["id"] for beat in now}
    count = {"dropped": sum(1 for row in first if row["id"] not in seen), "added": 0, "swapped": 0, "trimmed": 0, "reworded": 0, "uncovered": 0}
    touched = 0
    for beat in now:
        row = before.get(beat["id"])
        if row is None:
            count["added"] += 1
            continue
        if beat["type"] == "card":
            swapped, trimmed = False, abs(float(beat["dur"]) - row.get("dur", 0)) > 0.005
        else:
            swapped = beat["clip"] != row.get("clip")
            trimmed = not swapped and (abs(float(beat["in"]) - row["in"]) > 0.005 or abs(float(beat["out"]) - row["out"]) > 0.005)
        reworded = beat_text(beat) != row["text"]
        uncovered = "over" in row and not swapped and shots_over(beat) != row["over"]
        count["swapped"] += swapped
        count["trimmed"] += trimmed
        count["reworded"] += reworded
        count["uncovered"] += uncovered
        touched += bool(swapped or trimmed or reworded or uncovered)
    order = {row["id"]: position for position, row in enumerate(first)}
    stayed = [order[beat["id"]] for beat in now if beat["id"] in order]
    count["moved"] = len(stayed) - in_order(stayed)
    fixes = count["dropped"] + count["added"] + touched + count["moved"]
    said = ", ".join(f"{number} {name}" for name, number in count.items() if number)
    line = f"{fixes} change{'' if fixes == 1 else 's'} to the first cut of {len(first)} cuts ({said})" if fixes \
        else f"Nothing changed: this is the first cut of {len(first)} cuts as it was planned"
    return dict(count, fixes=fixes, first=len(first), line=line)
