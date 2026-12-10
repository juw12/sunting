"""Paths, ffmpeg helpers, JSON storage and background jobs."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import traceback
import uuid
from pathlib import Path

NO_WINDOW = 0x08000000 if os.name == "nt" else 0


MAC_FFMPEG = ("/opt/homebrew/opt/ffmpeg-full/bin", "/usr/local/opt/ffmpeg-full/bin")
PACKED_TOOLS = ""  # the bin folder inside Sunting.app / Sunting.exe, set by the packed program when it starts
NO_LIBASS = "This ffmpeg cannot draw titles and captions (it was built without libass). On a Mac: brew install ffmpeg-full, then start Sunting again."
_TITLES: dict[str, bool] = {}


class ToolMissing(RuntimeError):
    pass


def data_root() -> Path:
    """Where projects, proxies and renders live. Big files stay off C: when E: or D: exists."""
    env = os.environ.get("SUNTING_HOME")
    if env:
        root = Path(env)
    else:
        root = Path.home() / "Sunting"
        if os.name == "nt":
            for drive in ("E:/", "D:/"):
                if Path(drive).exists():
                    root = Path(drive) / "Sunting"
                    break
    root.mkdir(parents=True, exist_ok=True)
    return root


def tool(name: str) -> str:
    """Full path of ffmpeg / ffprobe: the one packed into the program, then the app's own bin folder, then PATH."""
    exe = name + (".exe" if os.name == "nt" else "")
    if PACKED_TOOLS and (Path(PACKED_TOOLS) / exe).is_file():
        return str(Path(PACKED_TOOLS) / exe)
    bin_dir = data_root() / "bin"
    if bin_dir.exists():
        for hit in bin_dir.rglob(exe):
            return str(hit)
    if sys.platform == "darwin":
        # Homebrew's plain ffmpeg has no libass since 8.0; the full build is not on PATH, so look for it first.
        for folder in MAC_FFMPEG:
            hit = Path(folder) / name
            if hit.exists():
                return str(hit)
    found = shutil.which(name)
    if found:
        return found
    if getattr(sys, "frozen", False):  # the packed program: there is no Python to type a command into
        raise ToolMissing(f"{name} not found. Put {exe} in {bin_dir} and start Sunting again.")
    raise ToolMissing(f"{name} not found. Run: python -m sunting doctor --fix")


def can_burn_titles() -> bool:
    """True when this ffmpeg has the ass filter (libass). Built-in titles and captions need it."""
    path = tool("ffmpeg")
    if path not in _TITLES:
        asked = run([path, "-hide_banner", "-filters"], check=False)
        if asked.returncode != 0:  # it did not answer: say no for now, and ask again next time
            return False
        _TITLES[path] = any(line.split()[1:2] == ["ass"] for line in asked.stdout.splitlines())
    return _TITLES[path]


def run(args: list[str], cwd: str | Path | None = None, check: bool = True) -> subprocess.CompletedProcess:
    proc = subprocess.run(
        args,
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=NO_WINDOW,
    )
    if check and proc.returncode != 0:
        tail = "\n".join(proc.stderr.strip().splitlines()[-12:])
        raise RuntimeError(f"{Path(args[0]).stem} failed ({proc.returncode}):\n{tail}")
    return proc


def ffmpeg(args: list[str], cwd: str | Path | None = None) -> subprocess.CompletedProcess:
    return run([tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y", *args], cwd=cwd)


def probe(path: str | Path) -> dict:
    out = run(
        [tool("ffprobe"), "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)]
    )
    return json.loads(out.stdout)


# Frame rates cameras and phones record at. A phone's clip is close to one of these, never exactly on it.
STANDARD_RATES = [(24000, 1001), (24, 1), (25, 1), (30000, 1001), (30, 1), (50, 1), (60000, 1001), (60, 1),
                  (100, 1), (120000, 1001), (120, 1), (240000, 1001), (240, 1)]


def rate(text: str) -> float:
    """'30000/1001' -> 29.97. 0.0 when ffprobe gives nothing usable."""
    num, _, den = str(text or "").partition("/")
    try:
        return float(num) / float(den or 1)
    except (ValueError, ZeroDivisionError):
        return 0.0


def steady_rate(average: float, nominal: float) -> str:
    """The constant rate to conform a clip to, as an ffmpeg fraction: the nearest standard rate."""
    pick = nominal if nominal and abs(nominal - average) / max(average, 1e-6) < 0.02 else average
    num, den = min(STANDARD_RATES, key=lambda r: abs(r[0] / r[1] - pick))
    if abs(num / den - pick) / max(pick, 1e-6) > 0.02:  # an unusual rate: keep it as it is
        return f"{round(pick * 1000)}/1000"
    return f"{num}/{den}"


def media_info(path: str | Path) -> dict:
    """Duration, size, frame rate, colour tags and device of a file, with rotation applied."""
    data = probe(path)
    video = next((s for s in data["streams"] if s["codec_type"] == "video"), None)
    audio = next((s for s in data["streams"] if s["codec_type"] == "audio"), None)
    tags = {str(key).lower(): str(value) for key, value in data["format"].get("tags", {}).items()}
    info = {
        "duration": float(data["format"].get("duration", 0) or 0),
        "bitrate": int(data["format"].get("bit_rate", 0) or 0),
        "has_audio": audio is not None,
        "has_video": video is not None,
        # A phone writes its own local time; the container's creation_time is UTC.
        "created": tags.get("com.apple.quicktime.creationdate") or tags.get("creation_time", ""),
        "make": tags.get("com.apple.quicktime.make") or tags.get("make", ""),
        "model": tags.get("com.apple.quicktime.model") or tags.get("model", ""),
    }
    if video:
        fps = rate(video.get("avg_frame_rate", "25/1")) or 25.0
        nominal = rate(video.get("r_frame_rate", ""))
        # Phones record a variable frame rate: the average is then not the stream's own rate.
        variable = bool(nominal) and abs(nominal - fps) / fps > 0.0002
        width, height = int(video["width"]), int(video["height"])
        rotation = 0
        for side in video.get("side_data_list", []):
            rotation = int(side.get("rotation", rotation) or 0)
        rotation = int(video.get("tags", {}).get("rotate", rotation) or 0)
        if abs(rotation) in (90, 270):
            width, height = height, width
        info.update(
            width=width,
            height=height,
            fps=round(fps or 25.0, 3),
            vcodec=video.get("codec_name", ""),
            pix_fmt=video.get("pix_fmt", ""),
            transfer=video.get("color_transfer", ""),
            primaries=video.get("color_primaries", ""),
            rotation=rotation,
            variable=variable,
            steady=steady_rate(fps, nominal) if variable else "",
        )
    return info


def read_json(path: str | Path, default=None):
    path = Path(path)
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: str | Path, data) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")
    os.replace(temp, path)


def short_hash(*parts) -> str:
    text = json.dumps(parts, sort_keys=True, default=str)
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]


def slugify(name: str) -> str:
    keep = "".join(c.lower() if c.isalnum() else "-" for c in name.strip())
    slug = "-".join(part for part in keep.split("-") if part)
    return slug[:40] or "project"


# ---------------------------------------------------------------- projects

def projects_dir() -> Path:
    path = data_root() / "projects"
    path.mkdir(parents=True, exist_ok=True)
    return path


def project_dir(project_id: str) -> Path:
    if slugify(project_id) != project_id:
        raise ValueError("bad project id")
    return projects_dir() / project_id


def load_project(project_id: str) -> dict:
    project = read_json(project_dir(project_id) / "project.json")
    if project is None:
        raise FileNotFoundError(f"no project {project_id}")
    return project


_save_lock = threading.Lock()


def save_project(project: dict) -> None:
    with _save_lock:
        project["updated"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        write_json(project_dir(project["id"]) / "project.json", project)


def list_projects() -> list[dict]:
    found = []
    for folder in sorted(projects_dir().iterdir()):
        project = read_json(folder / "project.json")
        if project:
            found.append(
                {
                    "id": project["id"],
                    "name": project["name"],
                    "clips": len(project.get("clips", [])),
                    "updated": project.get("updated", ""),
                }
            )
    return sorted(found, key=lambda p: p["updated"], reverse=True)


# -------------------------------------------------------------------- jobs

class Job:
    def __init__(self, kind: str, project: str = ""):
        self.id = uuid.uuid4().hex[:10]
        self.kind = kind
        self.project = project
        self.status = "running"
        self.progress = 0.0
        self.message = "starting"
        self.result = None
        self.error = ""

    def update(self, progress: float, message: str) -> None:
        self.progress = round(max(0.0, min(1.0, progress)), 3)
        self.message = message

    def public(self) -> dict:
        return {
            "id": self.id,
            "kind": self.kind,
            "project": self.project,
            "status": self.status,
            "progress": self.progress,
            "message": self.message,
            "result": self.result,
            "error": self.error,
        }


JOBS: dict[str, Job] = {}


def start_job(kind: str, work, project: str = "") -> Job:
    job = Job(kind, project)
    JOBS[job.id] = job

    def runner():
        try:
            job.result = work(job)
            job.status = "done"
            job.progress = 1.0
        except Exception as error:  # the UI shows the message; the trace goes to the console
            traceback.print_exc()
            job.status = "failed"
            job.error = str(error)

    threading.Thread(target=runner, daemon=True).start()
    return job


class QuietJob(Job):
    """Stand-in job for CLI and tests: prints progress lines."""

    def __init__(self, echo: bool = False):
        super().__init__("cli")
        self.echo = echo

    def update(self, progress: float, message: str) -> None:
        super().update(progress, message)
        if self.echo:
            print(f"[{self.progress * 100:5.1f}%] {message}", flush=True)


def certificate_lists() -> list:
    """The lists a download is checked against after the system's own list refused it, in order.

    1. The system's list, read the way Python 3.13 reads it: a certificate the system trusts is enough even when
       the one that signed it is not in the list. Windows keeps such in-between certificates, and the Python
       inside the packed program (3.12) refused every download on a computer that had one.
    2. certifi's list, for a Python with no list of its own (python.org builds on a Mac, a packed app).
    Every one of them still checks the certificate and the name of the site.
    """
    import ssl

    lists = []
    system = ssl.create_default_context()
    system.verify_flags |= getattr(ssl, "VERIFY_X509_PARTIAL_CHAIN", 0)
    lists.append(system)
    try:
        import certifi

        lists.append(ssl.create_default_context(cafile=certifi.where()))
    except (ImportError, OSError):
        pass
    return lists


def open_url(request, timeout: float = 30):
    """urlopen that tries the other certificate lists when the system's own list refuses the site."""
    import ssl
    import urllib.error
    import urllib.request

    def again():
        """A new copy for every try. Sending a request through a proxy rewrites it (the proxy becomes its host),
        so the same one sent a second time asks the proxy for the wrong place and comes back 502."""
        if isinstance(request, str):
            return request
        return urllib.request.Request(
            request.full_url,
            data=request.data,
            headers=dict(request.headers),
            origin_req_host=request.origin_req_host,
            unverifiable=request.unverifiable,
            method=getattr(request, "method", None),  # only there when one was given
        )

    try:
        return urllib.request.urlopen(again(), timeout=timeout)
    except urllib.error.URLError as error:
        if not isinstance(getattr(error, "reason", None), ssl.SSLCertVerificationError):
            raise
        refused = error
    for context in certificate_lists():
        try:
            return urllib.request.urlopen(again(), timeout=timeout, context=context)
        except urllib.error.URLError as error:
            if not isinstance(getattr(error, "reason", None), ssl.SSLCertVerificationError):
                raise
            refused = error
    raise refused


def download(url: str, target: Path, expect: int = 0, tries: int = 5) -> Path:
    """Fetch a file through the system proxy, resuming a partial download. `expect` is the size in bytes."""
    import urllib.request

    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    problem = None
    for _ in range(tries):
        start = part.stat().st_size if part.exists() else 0
        if expect and start == expect:
            break
        request = urllib.request.Request(url, headers={"Range": f"bytes={start}-", "User-Agent": "sunting"})
        try:
            with open_url(request, timeout=30) as response:
                with open(part, "ab" if response.status == 206 else "wb") as handle:
                    shutil.copyfileobj(response, handle, 1 << 20)
            if not expect or part.stat().st_size == expect:
                break
        except OSError as error:
            problem = error
            if getattr(error, "code", 0) == 416:
                part.unlink(missing_ok=True)
    size = part.stat().st_size if part.exists() else 0
    if not size or (expect and size != expect):
        raise OSError(f"download failed: {url} ({problem or 'incomplete file'})")
    part.replace(target)
    return target
