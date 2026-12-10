"""The app: a small web server on this computer only, plus the JSON API the page talks to."""

from __future__ import annotations

import json
import mimetypes
import os
import re
import secrets
import subprocess
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from . import __version__, analyze, core, doctor, engines, ingest, phone, planner, render, style

UI = Path(__file__).parent / "ui"
STATIC = {"/": "index.html", "/app.js": "app.js", "/app.css": "app.css", "/theme.css": "theme.css", "/logo.svg": "logo.svg"}
MEDIA_KINDS = {"proxies", "thumbs", "renders", "phone", "cuts"}
MAX_BODY = 2_000_000
TOKEN = secrets.token_urlsafe(24)
BEAT_TYPES = {"broll", "talk", "card"}


class ApiError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def changelog() -> list[dict]:
    return core.read_json(Path(__file__).parent / "changelog.json") or []


def busy(project_id: str) -> core.Job | None:
    for job in core.JOBS.values():
        if job.project == project_id and job.status == "running":
            return job
    return None


def project_view(project: dict) -> dict:
    """What the page needs: clips without disk paths, the edit, its length, the renders."""
    clips = [
        {key: clip.get(key) for key in ("id", "name", "duration", "width", "height", "fps", "camera", "gamma", "transform",
                                        "kind", "score", "text", "transcribed", "created", "has_audio", "hdr",
                                        "portrait", "variable")}
        for clip in project["clips"]
    ]
    shots = [c["score"] for c in clips if c["kind"] != "talk" and c["score"] is not None]
    floor = 0.6 * sorted(shots)[len(shots) // 2] if shots else 0
    for clip in clips:
        clip["weak"] = clip["kind"] != "talk" and (clip["score"] or 0) < floor
    edl = project.get("edl")
    job = busy(project["id"])
    return {
        "id": project["id"], "name": project["name"], "footage": project["footage"], "clips": clips,
        "style": project.get("style"), "template": project.get("template"), "params": project.get("params", {}),
        "whisper": project.get("whisper", "base"), "edl": edl, "summary": planner.summary(edl) if edl else None,
        "changes": planner.changes(project.get("first_cut"), edl),
        "renders": [dict(r, file=Path(r["path"]).name) for r in project.get("renders", [])],
        "job": job.public() if job else None,
    }


def state() -> dict:
    tools = doctor.check()
    PAGE_TOLD.update(ready=bool(tools.get("ready")), fetch=tools.get("fetch", ""), settling=bool(tools.get("settling")))
    return {
        "version": __version__, "changelog": changelog(), "doctor": tools, "projects": core.list_projects(),
        "styles": [dict(item, refs=len(style.reference_stills(item["id"]))) for item in style.all_styles()],
        "templates": planner.TEMPLATES, "engines": engines.status(),
        "neutral": style.NEUTRAL, "sizes": {key: list(value) for key, value in planner.SIZES.items()},
    }


def clean_text(value, limit: int) -> str:
    return str(value or "").replace("\r", "").strip()[:limit]


def clean_edl(project: dict, data: dict) -> dict:
    """Accept an edit from the Review Board, keeping only known fields with sane values."""
    old = project.get("edl")
    if not old or not isinstance(data, dict) or not isinstance(data.get("beats"), list):
        raise ApiError(400, "no edit to save")
    clips = {clip["id"]: clip for clip in project["clips"]}
    beats = []
    for raw in data["beats"][:400]:
        if not isinstance(raw, dict) or raw.get("type") not in BEAT_TYPES:
            raise ApiError(400, "unknown beat type")
        beat = {
            "id": clean_text(raw.get("id"), 12), "type": raw["type"], "role": clean_text(raw.get("role"), 12),
            "reason": clean_text(raw.get("reason"), 160), "enabled": bool(raw.get("enabled", True)),
            "status": raw.get("status") if raw.get("status") in ("", "ok", "flag") else "",
            "note": clean_text(raw.get("note"), 300),
        }
        if raw["type"] == "card":
            beat.update(dur=min(6.0, max(0.6, float(raw.get("dur", 1.5)))), text=clean_text(raw.get("text"), 60),
                        sub=clean_text(raw.get("sub"), 60))
        else:
            clip = clips.get(raw.get("clip"))
            if not clip:
                raise ApiError(400, "beat points at a clip that is not in this project")
            start = min(max(0.0, float(raw.get("in", 0))), max(0.0, clip["duration"] - 0.3))
            end = min(clip["duration"], max(start + 0.3, float(raw.get("out", start + 1))))
            beat.update(clip=clip["id"], crop=min(1.0, max(0.0, float(raw.get("crop", 0.5)))), score=float(raw.get("score") or 0))
            beat["in"], beat["out"] = round(start, 2), round(end, 2)
            beat["alts"] = [
                {"clip": a["clip"], "in": round(float(a["in"]), 2), "out": round(float(a["out"]), 2), "score": float(a.get("score") or 0)}
                for a in (raw.get("alts") or [])[:6] if isinstance(a, dict) and a.get("clip") in clips
            ]
            title = raw.get("title")
            if isinstance(title, dict) and clean_text(title.get("text"), 60):
                beat["title"] = {"text": clean_text(title.get("text"), 60), "sub": clean_text(title.get("sub"), 60),
                                 "dur": min(8.0, max(0.5, float(title.get("dur", 2.5))))}
            if raw["type"] == "talk":
                beat["phrases"] = [
                    {"s": round(float(p["s"]), 2), "e": round(float(p["e"]), 2), "text": clean_text(p.get("text"), 80),
                     # when each word was said, kept so a caption can light up the word being said
                     "w": [round(float(at), 2) for at in p["w"][:12]] if isinstance(p.get("w"), list)
                     and all(isinstance(at, (int, float)) for at in p["w"]) else []}
                    for p in (raw.get("phrases") or [])[:60] if isinstance(p, dict)
                ]
                beat["cutaways"] = [
                    {"clip": c["clip"], "in": round(float(c["in"]), 2), "out": round(float(c["out"]), 2), "at": round(float(c.get("at", 2.0)), 2),
                     **({"edge": c["edge"]} if c.get("edge") in ("start", "end") else {})}
                    for c in (raw.get("cutaways") or [])[:4] if isinstance(c, dict) and c.get("clip") in clips
                ]
        beats.append(beat)
    if not beats:
        raise ApiError(400, "an edit needs at least one beat")
    edl = dict(old, beats=beats)
    music = data.get("music")
    if isinstance(music, dict):
        path = clean_text(music.get("path"), 400).strip('"')
        if path != (old.get("music") or {}).get("path", ""):
            grid = planner.beat_grid(path) if path and Path(path).is_file() else None
            edl["music"] = {"path": path if grid else "", "offset": grid["offset"] if grid else 0.0, "bpm": grid["bpm"] if grid else 0}
    return edl


PAGE_CALLS: list[tuple[str, str]] = []  # the last calls the page made with the right token
PAGE_TOLD: dict = {}  # what the page was last told about the tools: {'ready': bool, 'fetch': str, 'settling': bool}
PICKER = None  # the app window sets this to its own 'choose' window (sunting.desktop)


def pick(kind: str) -> str:
    """A native 'choose folder / file' window (the browser cannot hand over a real path)."""
    if PICKER:
        return PICKER(kind)
    ask = "askdirectory(title='Folder with your camera clips')" if kind == "folder" else \
          "askopenfilename(title='Choose a file', filetypes=[('Media', '*.mp3 *.wav *.m4a *.flac *.mp4 *.mov *.mkv *.cube'), ('All', '*.*')])"
    code = ("import tkinter, tkinter.filedialog as d; r = tkinter.Tk(); r.withdraw(); r.attributes('-topmost', True); "
            f"print(d.{ask})")
    try:
        done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=300,
                              creationflags=core.NO_WINDOW)
    except subprocess.TimeoutExpired:
        return ""
    return done.stdout.strip()


LISTEN = ("tiny", "base", "small", "medium", "off")  # how carefully speech is heard; "off" means no captions


def listen_choice(data: dict, project: dict | None = None) -> str:
    """The speech model asked for, else the one this project used last, else base."""
    asked = clean_text(data.get("whisper"), 10)
    if asked and asked not in LISTEN:
        raise ApiError(400, "whisper must be one of: " + ", ".join(LISTEN))
    return asked or (project or {}).get("whisper") or "base"


def prepare(project_id: str, whisper: str, language: str):
    def work(job: core.Job):
        project = core.load_project(project_id)
        project["whisper"] = whisper
        ingest.ingest(project, StageJob(job, 0.0, 0.55))
        return analyze.analyze(project, StageJob(job, 0.55, 1.0), whisper, language or None)

    return core.start_job("prepare", work, project_id)


class StageJob:
    """Maps a step's 0..1 progress onto a slice of the real job's bar."""

    def __init__(self, job: core.Job, start: float, end: float):
        self.job, self.start, self.end = job, start, end

    def update(self, progress: float, message: str) -> None:
        self.job.update(self.start + (self.end - self.start) * progress, message)


class Handler(BaseHTTPRequestHandler):
    server_version = "Sunting"
    protocol_version = "HTTP/1.1"

    def log_message(self, *args) -> None:  # keep the console quiet
        pass

    # ---- plumbing
    def send_bytes(self, status: int, body: bytes, kind: str, extra: dict | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def send_json(self, data, status: int = 200) -> None:
        self.send_bytes(status, json.dumps(data).encode("utf-8"), "application/json; charset=utf-8")

    def allowed_host(self) -> bool:
        port = self.server.server_address[1]
        return self.headers.get("Host", "") in (f"127.0.0.1:{port}", f"localhost:{port}")

    def has_token(self, query: dict) -> bool:
        given = self.headers.get("X-Sunting-Token") or (query.get("k") or [""])[0]
        return secrets.compare_digest(given, TOKEN)

    def body(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            raise ApiError(413, "request too large")
        raw = self.rfile.read(length) if length else b""
        try:
            data = json.loads(raw or b"{}")
        except ValueError:
            raise ApiError(400, "not JSON") from None
        if not isinstance(data, dict):
            raise ApiError(400, "expected an object")
        return data

    def handle_any(self) -> None:
        url = urlparse(self.path)
        query = parse_qs(url.query)
        path = unquote(url.path)
        try:
            if not self.allowed_host():
                raise ApiError(403, "wrong host")
            if self.command in ("GET", "HEAD") and path in STATIC:
                return self.static(STATIC[path])
            if not self.has_token(query):
                raise ApiError(403, "missing token: reload the page")
            if path.startswith("/media/") and self.command in ("GET", "HEAD"):
                return self.media(path)
            if path.startswith("/api/"):
                # Only the page's own script knows the token, so a call here means the page is drawn and running.
                PAGE_CALLS.append((path, self.headers.get("User-Agent", "")[:160]))
                del PAGE_CALLS[:-20]
                return self.api(path[5:].strip("/").split("/"), query)
            raise ApiError(404, "not found")
        except ApiError as error:
            self.send_json({"error": str(error)}, error.status)
        except (FileNotFoundError, KeyError) as error:
            self.send_json({"error": str(error).strip("'") or "not found"}, 404)
        except (ValueError, TypeError, RuntimeError, OSError) as error:
            self.send_json({"error": str(error) or type(error).__name__}, 400)

    do_GET = do_HEAD = do_POST = do_PUT = handle_any

    # ---- files
    def static(self, name: str) -> None:
        data = (UI / name).read_bytes()
        kind = mimetypes.guess_type(name)[0] or "application/octet-stream"
        extra = {}
        if name == "index.html":
            data = data.replace(b"__TOKEN__", TOKEN.encode())
            extra["Content-Security-Policy"] = (
                "default-src 'self'; img-src 'self' blob: data:; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; "
                "script-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
            )
        self.send_bytes(200, data, f"{kind}; charset=utf-8" if kind.startswith(("text/", "application/javascript")) else kind, extra)

    def media(self, path: str) -> None:
        parts = path.split("/")[2:]
        if len(parts) != 3 or parts[1] not in MEDIA_KINDS or not re.fullmatch(r"[\w.\-]+", parts[2]):
            raise ApiError(404, "not found")
        root = core.project_dir(parts[0]).resolve()
        target = (root / parts[1] / parts[2]).resolve()
        if root not in target.parents or not target.is_file():
            raise ApiError(404, "not found")
        size = target.stat().st_size
        start, end = 0, size - 1
        span = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
        if span and (span.group(1) or span.group(2)):
            if span.group(1):
                start = int(span.group(1))
                end = min(int(span.group(2)), size - 1) if span.group(2) else size - 1
            else:
                start = max(0, size - int(span.group(2)))
            if start > end or start >= size:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
        self.send_response(206 if span else 200)
        self.send_header("Content-Type", mimetypes.guess_type(target.name)[0] or "application/octet-stream")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "private, max-age=3600")
        if span:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        if self.command == "HEAD":
            return
        left = end - start + 1
        try:
            with open(target, "rb") as handle:
                handle.seek(start)
                while left > 0:
                    chunk = handle.read(min(1 << 18, left))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    left -= len(chunk)
        except (ConnectionError, OSError):
            pass  # the player stopped asking

    # ---- API
    def api(self, parts: list[str], query: dict) -> None:
        method = self.command
        head = parts[0] if parts else ""
        if method == "GET":
            if head == "state":
                return self.send_json(state())
            if head == "cards":
                return self.send_json({"cards": ingest.find_cards()})
            if head == "project" and len(parts) == 2:
                return self.send_json(project_view(core.load_project(parts[1])))
            if head == "job" and len(parts) == 2:
                job = core.JOBS.get(parts[1])
                if not job:
                    raise ApiError(404, "no such job")
                return self.send_json(job.public())
            if head == "refstill" and len(parts) == 3 and parts[2] in ("0", "1", "2"):
                stills = {path.name: path for path in style.reference_stills(parts[1])}
                found = stills.get(f"{core.slugify(parts[1])}-{parts[2]}.jpg")
                if not found:
                    raise ApiError(404, "no reference still")
                return self.send_bytes(200, found.read_bytes(), "image/jpeg")
            raise ApiError(404, "not found")
        if method not in ("POST", "PUT"):
            raise ApiError(405, "method not allowed")
        data = self.body()

        if head == "pick" and len(parts) == 2 and parts[1] in ("folder", "file"):
            return self.send_json({"path": pick(parts[1])})
        if head == "sample":
            from . import demo

            def work(job: core.Job):
                job.update(0.05, "making sample clips")
                folder = demo.make(core.data_root() / "sample-footage")
                project = ingest.new_project("Sample day", str(folder))
                job.project = project["id"]
                ingest.ingest(project, StageJob(job, 0.25, 0.65))
                analyze.analyze(project, StageJob(job, 0.65, 1.0), "base", None)
                return {"project": project["id"]}

            return self.send_json(core.start_job("prepare", work).public())
        if head == "project" and len(parts) == 1:
            folder = clean_text(data.get("footage"), 400).strip('"')
            if not folder or not Path(folder).is_dir():
                raise ApiError(400, "that folder does not exist")
            if not ingest.scan(folder):
                raise ApiError(400, "no video files in that folder")
            listen = listen_choice(data)
            project = ingest.new_project(clean_text(data.get("name"), 60) or Path(folder).name, folder)
            job = prepare(project["id"], listen, clean_text(data.get("language"), 8))
            return self.send_json({"project": project["id"], "job": job.public()})
        if head == "project" and len(parts) == 3:
            return self.project_action(parts[1], parts[2], data)
        if head == "style" and len(parts) == 1:
            if not isinstance(data.get("style"), dict):
                raise ApiError(400, "no style")
            return self.send_json(style.save_style(data["style"]))
        if head == "style" and len(parts) == 3 and parts[2] == "delete":
            style.delete_style(parts[1])
            return self.send_json({"ok": True})
        if head == "still":
            project = core.load_project(clean_text(data.get("project"), 60))
            clip = next((c for c in project["clips"] if c["id"] == data.get("clip")), None)
            if not clip:
                raise ApiError(404, "no such clip")
            look = style.merged(data["style"]) if isinstance(data.get("style"), dict) else style.get_style("founder-pov")
            at = min(max(0.0, float(data.get("at", clip["duration"] / 2))), max(0.0, clip["duration"] - 0.1))
            image = style.preview_still(clip["proxy"], at, look, clip["transform"], bool(data.get("graded", True)),
                                            clip.get("primaries", ""))
            return self.send_bytes(200, image, "image/jpeg")
        if head == "learn":
            source = clean_text(data.get("source"), 500)
            if not source:
                raise ApiError(400, "paste a link or choose a file")
            name = clean_text(data.get("name"), 40)
            return self.send_json(core.start_job("learn", lambda job: style.learn(source, name, job)).public())
        if head in ("match", "tune"):
            project = core.load_project(clean_text(data.get("project"), 60))
            if head == "match":
                look = style.merged(data["style"]) if isinstance(data.get("style"), dict) else style.get_style(clean_text(data.get("style"), 60))
                return self.send_json(style.match(look, project["clips"]))
            look = style.get_style(clean_text(data.get("style"), 60))
            if look.get("preset"):
                raise ApiError(400, "only a style learned from a reference can be matched")

            def tune(job: core.Job):
                return style.save_style(style.tune_to_reference(look, project["clips"], job))

            return self.send_json(core.start_job("tune", tune).public())
        if head == "engine" and len(parts) == 3 and parts[2] == "install":
            if parts[1] not in ("remotion", "hyperframes"):
                raise ApiError(404, "unknown engine")
            return self.send_json(core.start_job("engine", lambda job: engines.install(parts[1], job)).public())
        raise ApiError(404, "not found")

    def project_action(self, project_id: str, action: str, data: dict) -> None:
        project = core.load_project(project_id)
        running = busy(project_id)
        if action == "open":
            folder = core.project_dir(project_id) / "renders"
            folder.mkdir(exist_ok=True)
            if os.name == "nt":
                os.startfile(folder)  # noqa: S606 - a folder inside the app's own data, never a user-supplied path
            else:
                subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(folder)])
            return self.send_json({"ok": True, "folder": str(folder)})
        if running:
            raise ApiError(409, f"busy: {running.message}")
        if action == "plan":
            look = style.get_style(clean_text(data["style"], 60)) if data.get("style") else style.saved_or_default(project["style"])
            template = planner.get_template(clean_text(data.get("template"), 60) or project["template"])
            params = {key: clean_text(value, 400) for key, value in (data.get("params") or {}).items() if re.fullmatch(r"[a-z_]{1,20}", str(key))}
            project["style"], project["template"], project["params"] = look["id"], template["id"], params
            project["edl"] = planner.plan(project, look, template, params)
            project["first_cut"] = planner.first_cut(project["edl"])  # what is changed after this is counted
            core.save_project(project)
            return self.send_json(project_view(project))
        if action == "edl":
            project["edl"] = clean_edl(project, data.get("edl") or {})
            if data.get("style"):
                project["style"] = style.get_style(clean_text(data["style"], 60))["id"]
                project["edl"]["style"] = project["style"]
            core.save_project(project)
            return self.send_json(project_view(project))
        if action == "render":
            if not project.get("edl"):
                raise ApiError(400, "plan the edit first")
            mode = "final" if data.get("mode") == "final" else "preview"
            engine = data.get("engine") if data.get("engine") in engines.INFO else "builtin"
            look = style.saved_or_default(project["style"])

            def work(job: core.Job):
                return render.render(core.load_project(project_id), look, job, mode, engine)

            return self.send_json(core.start_job("render", work, project_id).public())
        if action == "cut":
            edl = project.get("edl") or {}
            wanted = clean_text(data.get("beat"), 40)
            beat = next((item for item in edl.get("beats", []) if item.get("id") == wanted and item.get("type") != "card"), None)
            if not beat:
                raise ApiError(404, "no such cut")
            if data.get("scrub"):  # the stretch under the slider, frame for frame, with the look and the sound
                return self.send_json(render.scrub_preview(project, beat, edl, style.saved_or_default(project["style"])))
            return self.send_json({"file": render.cut_preview(project, beat, edl, style.saved_or_default(project["style"]))})
        if action == "phone":
            return self.send_json(core.start_job("phone", lambda job: phone.write_pack(core.load_project(project_id), job), project_id).public())
        if action == "notes":
            notes = data.get("notes") if isinstance(data.get("notes"), dict) else phone.read_notes(str(data.get("text") or ""))
            changed = phone.apply_notes(project, notes)
            core.save_project(project)
            return self.send_json(dict(project_view(project), applied=changed))
        if action == "transform":
            # The colour a clip was shot in, corrected by hand (Apple Log is inferred, not tagged).
            wanted = clean_text(data.get("transform"), 12)
            clip = next((c for c in project["clips"] if c["id"] == clean_text(data.get("clip"), 20)), None)
            if clip is None or wanted not in ingest.TRANSFORM_IDS:
                raise ApiError(400, "unknown clip or colour")
            clip["transform"] = wanted
            if clip.get("thumb"):
                Path(clip["thumb"]).unlink(missing_ok=True)
            ingest.make_proxy(clip, core.project_dir(project_id))
            core.save_project(project)
            return self.send_json(project_view(project))
        if action == "rescan":
            job = prepare(project_id, listen_choice(data, project), clean_text(data.get("language"), 8))
            return self.send_json(job.public())
        if action == "delete":
            import shutil

            shutil.rmtree(core.project_dir(project_id))
            return self.send_json({"ok": True})
        raise ApiError(404, "not found")


class QuietServer(ThreadingHTTPServer):
    daemon_threads = True

    def server_bind(self) -> None:
        """Bind without asking the system for this computer's full name.

        Python's own server asks for it on every start (a lookup of 127.0.0.1 by number) and nothing here uses the
        answer. On GitHub's macOS 15 machines that question took 35 s each time, before the app's first word.
        """
        import socketserver

        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]

    def handle_error(self, request, client_address) -> None:
        """A browser that closes a video request early is normal, not an error worth a traceback."""
        import sys

        if isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)):
            return
        super().handle_error(request, client_address)


def make_server(port: int = 8787) -> ThreadingHTTPServer:
    """Bind to this computer only. If the port is taken, the next free one is used."""
    last = None
    for candidate in [port, *range(port + 1, port + 20)] if port else [0]:
        try:
            server = QuietServer(("127.0.0.1", candidate), Handler)
            return server
        except OSError as error:
            last = error
    raise last


def serve(port: int = 8787, open_browser: bool = True) -> int:
    server = make_server(port)
    address = f"http://127.0.0.1:{server.server_address[1]}/"
    print(f"Sunting {__version__} is running at {address}  (Ctrl+C to stop)", flush=True)
    status = doctor.check()
    if not status["ready"]:
        print("ffmpeg is missing: run  python -m sunting doctor --fix", flush=True)
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(address)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("stopped")
    finally:
        server.server_close()
    return 0
