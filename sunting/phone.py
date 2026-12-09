"""Review on the phone: a small file that carries the cut list out, and the notes that come back.

The phone page (the `phone/` folder of the repo, also the Android app) opens the review file, lets
you mark cuts good, to fix or dropped, reword titles and cards, reorder, and write a note per cut.
It saves a notes file; apply_notes() puts those changes on the Review Board. No footage leaves the
computer: the review file holds one small still per cut, nothing else.
"""

from __future__ import annotations

import base64
import json
import subprocess
import time
from pathlib import Path

from . import core

FORMAT = 1
THUMB_WIDTH = 240


def still(proxy: str, at: float) -> str:
    """One small JPEG frame as a data URL, or an empty string when it cannot be read."""
    proc = subprocess.run(
        [core.tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-ss", f"{max(0.0, at):.2f}", "-i", proxy,
         "-frames:v", "1", "-vf", f"scale={THUMB_WIDTH}:-2", "-f", "image2pipe", "-c:v", "mjpeg", "-q:v", "7", "-"],
        capture_output=True,
        creationflags=core.NO_WINDOW,
    )
    if proc.returncode != 0 or not proc.stdout:
        return ""
    return "data:image/jpeg;base64," + base64.b64encode(proc.stdout).decode("ascii")


def pack(project: dict, job: core.Job | None = None) -> dict:
    """The cut list as the phone page reads it."""
    edl = project.get("edl")
    if not edl:
        raise ValueError("plan the edit first")
    clips = {clip["id"]: clip for clip in project["clips"]}
    beats = []
    for index, beat in enumerate(edl["beats"]):
        if job:
            job.update(index / len(edl["beats"]), f"cut {index + 1} of {len(edl['beats'])}")
        row = {
            "id": beat["id"], "type": beat["type"], "role": beat.get("role", ""), "reason": beat.get("reason", ""),
            "enabled": bool(beat.get("enabled", True)), "status": beat.get("status", ""), "note": beat.get("note", ""),
        }
        if beat["type"] == "card":
            row.update(text=beat.get("text", ""), sub=beat.get("sub", ""), seconds=round(float(beat.get("dur", 1.5)), 2))
        else:
            clip = clips.get(beat["clip"], {})
            row.update(
                clip=clip.get("name", ""),
                seconds=round(float(beat["out"]) - float(beat["in"]), 2),
                title=(beat.get("title") or {}).get("text", ""),
                has_title=bool(beat.get("title")),
                said=" ".join(phrase["text"] for phrase in beat.get("phrases", []))[:400],
                thumb=still(clip["proxy"], float(beat["in"]) + 0.3) if clip.get("proxy") else "",
            )
        beats.append(row)
    return {
        "sunting": FORMAT, "kind": "review", "project": project["id"], "name": project["name"],
        "made": time.strftime("%Y-%m-%dT%H:%M:%S"), "target": edl.get("target", 0), "beats": beats,
    }


def write_pack(project: dict, job: core.Job | None = None) -> dict:
    folder = core.project_dir(project["id"]) / "phone"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{project['id']}-review.json"
    data = pack(project, job)
    target.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8", newline="\n")
    return {"file": target.name, "path": str(target), "cuts": len(data["beats"]), "kb": round(target.stat().st_size / 1024)}


def apply_notes(project: dict, notes: dict) -> dict:
    """Put the phone's changes on the cut list. Returns what changed, in counts."""
    if not isinstance(notes, dict) or notes.get("kind") != "notes" or not isinstance(notes.get("beats"), list):
        raise ValueError("this is not a Sunting notes file")
    if notes.get("sunting") != FORMAT:
        raise ValueError("this notes file was made by a different version of the phone page")
    if notes.get("project") != project["id"]:
        raise ValueError(f"these notes belong to the project \"{notes.get('project')}\", not this one")
    edl = project.get("edl")
    if not edl:
        raise ValueError("this project has no edit yet")
    by_id = {beat["id"]: beat for beat in edl["beats"]}
    changed = {"good": 0, "to_fix": 0, "dropped": 0, "restored": 0, "reworded": 0, "notes": 0, "moved": 0, "unknown": 0}
    for row in notes["beats"][:400]:
        beat = by_id.get(str(row.get("id", "")))
        if not beat:
            changed["unknown"] += 1
            continue
        enabled = bool(row.get("enabled", True))
        if enabled != bool(beat.get("enabled", True)):
            changed["restored" if enabled else "dropped"] += 1
            beat["enabled"] = enabled
        status = row.get("status") if row.get("status") in ("", "ok", "flag") else ""
        if status != beat.get("status", ""):
            if status:
                changed["good" if status == "ok" else "to_fix"] += 1
            beat["status"] = status
        note = str(row.get("note") or "").replace("\r", "").strip()[:300]
        if note != beat.get("note", ""):
            changed["notes"] += 1
            beat["note"] = note
        if beat["type"] == "card":
            for key in ("text", "sub"):
                text = str(row.get(key) or "").strip()[:60]
                if key in row and text != beat.get(key, ""):
                    beat[key] = text
                    changed["reworded"] += 1
        elif beat.get("title") and "title" in row:
            text = str(row.get("title") or "").strip()[:60]
            if text and text != beat["title"].get("text", ""):
                beat["title"]["text"] = text
                changed["reworded"] += 1
    order = [str(item) for item in notes.get("order", []) if str(item) in by_id]
    if order:
        seen = set(order)
        wanted = order + [beat["id"] for beat in edl["beats"] if beat["id"] not in seen]
        before = [beat["id"] for beat in edl["beats"]]
        if wanted != before:
            changed["moved"] = sum(1 for old, new in zip(before, wanted) if old != new)
            edl["beats"] = [by_id[beat_id] for beat_id in wanted]
    return changed


def read_notes(text: str) -> dict:
    """Notes arrive as a file or as pasted text; both are the same JSON."""
    try:
        return json.loads(text.strip().lstrip("\ufeff"))
    except json.JSONDecodeError as error:
        raise ValueError("could not read the notes: the text is not complete") from error
