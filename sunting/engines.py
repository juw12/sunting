"""Title engines. The built-in one is ASS text burned in by ffmpeg (see render.py).

Remotion and HyperFrames are optional: each draws the same titles and captions as a transparent
video (ProRes 4444), which ffmpeg then lays over the cut. They need Node and a Chrome headless shell.
"""

from __future__ import annotations

import html
import json
import os
import shutil
import subprocess
import urllib.request
from pathlib import Path

from . import core

SOURCE = Path(__file__).parent / "engine_src"
REGISTRIES = ("https://registry.npmjs.org", "https://registry.npmmirror.com")
INFO = {
    "builtin": {"name": "Built-in", "blurb": "ffmpeg text. Fast, always there."},
    "remotion": {"name": "Remotion", "blurb": "React titles: words spring up one by one. Free for individuals and small teams (Remotion licence)."},
    "hyperframes": {"name": "HyperFrames", "blurb": "HTML + GSAP titles: words wipe up from a mask. Apache-2.0."},
}


class EngineError(RuntimeError):
    pass


def engines_dir() -> Path:
    return core.data_root() / "engines"


def node(name: str) -> str:
    return shutil.which(name + ".cmd") or shutil.which(name) or ""


def browser() -> str:
    """A Chrome headless shell both engines can drive: SUNTING_CHROME, then Playwright's copy."""
    chosen = os.environ.get("SUNTING_CHROME", "")
    if chosen and Path(chosen).is_file():
        return chosen
    homes = [Path(os.environ.get("LOCALAPPDATA", "")) / "ms-playwright", Path.home() / ".cache" / "ms-playwright",
             Path.home() / "Library" / "Caches" / "ms-playwright"]
    for home in homes:
        if home.is_dir():
            shells = [*home.glob("chromium_headless_shell-*/*/headless_shell*"),
                      *home.glob("chromium_headless_shell-*/*/chrome-headless-shell*")]
            newest = lambda path: int(path.parts[-3].rsplit("-", 1)[-1]) if path.parts[-3].rsplit("-", 1)[-1].isdigit() else 0
            for shell in sorted(shells, key=newest, reverse=True):
                if shell.is_file():
                    return str(shell)
    return ""


def stamp(name: str) -> str:
    return core.short_hash((SOURCE / name / "package.json").read_text(encoding="utf-8"))


def ready(name: str) -> bool:
    if name == "builtin":
        return True
    marker = engines_dir() / name / ".ready"
    return marker.exists() and marker.read_text(encoding="utf-8").strip() == stamp(name) and bool(node("node"))


def status() -> list[dict]:
    have_node, shell = bool(node("npm")), browser()
    rows = []
    for key, info in INFO.items():
        row = {"id": key, **info, "ready": ready(key), "note": ""}
        if key != "builtin":
            if not have_node:
                row["note"] = "needs Node.js (nodejs.org)"
            elif not shell:
                row["note"] = "needs a Chrome headless shell: python -m playwright install chromium-headless-shell"
            elif not row["ready"]:
                row["note"] = "not installed yet"
            row["ready"] = row["ready"] and bool(shell)
        rows.append(row)
    return rows


def registry() -> str:
    """The first npm registry that answers from this network (some office proxies block npmjs.org)."""
    for url in REGISTRIES:
        try:
            with urllib.request.urlopen(url + "/gsap/latest", timeout=8) as response:
                if response.status == 200:
                    return url
        except OSError:
            continue
    raise EngineError("no npm registry can be reached from this network")


def install(name: str, job: core.Job | None = None) -> dict:
    """Copy the engine's small project into the data folder and install its npm packages there."""
    if name not in ("remotion", "hyperframes"):
        raise EngineError(f"unknown engine: {name}")
    npm = node("npm")
    if not npm:
        raise EngineError("Node.js is not installed (nodejs.org)")
    target = engines_dir() / name
    shutil.copytree(SOURCE / name, target, dirs_exist_ok=True)
    if job:
        job.update(0.1, f"installing {INFO[name]['name']} packages (a few minutes the first time)")
    env = dict(os.environ, PUPPETEER_SKIP_DOWNLOAD="1", DO_NOT_TRACK="1", HYPERFRAMES_SKIP_SKILLS="1")
    done = subprocess.run(
        [npm, "install", "--no-audit", "--no-fund", "--loglevel=error", "--registry", registry()],
        cwd=target, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
        creationflags=core.NO_WINDOW, timeout=1500,
    )
    if done.returncode != 0:
        raise EngineError("npm install failed: " + (done.stderr or done.stdout)[-400:])
    (target / ".ready").write_text(stamp(name), encoding="utf-8", newline="\n")
    return {"engine": name, "folder": str(target)}


def spec(marks: dict, style: dict, width: int, height: int, fps: float) -> dict:
    text = style["text"]
    return {
        "width": width, "height": height, "fps": int(round(fps)), "seconds": marks["seconds"],
        "font": text["font"], "color": text["color"], "accent": text["accent"], "titleSize": text["title_size"],
        "titles": marks["titles"], "captions": marks["captions"],
    }


def engine_env() -> dict:
    env = dict(os.environ, DO_NOT_TRACK="1", HYPERFRAMES_SKIP_SKILLS="1", HYPERFRAMES_NO_TELEMETRY="1")
    # Both engines talk to their own page server on localhost. Behind an office proxy that call gets
    # sent to the proxy and the browser never connects, so the proxy settings are left out here.
    for key in list(env):
        if key.upper() in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"):
            del env[key]
    env["NO_PROXY"] = "localhost,127.0.0.1"
    env["HYPERFRAMES_FFMPEG_PATH"] = core.tool("ffmpeg")
    env["HYPERFRAMES_FFPROBE_PATH"] = core.tool("ffprobe")
    env["PRODUCER_HEADLESS_SHELL_PATH"] = browser()
    env["PATH"] = str(Path(core.tool("ffmpeg")).parent) + os.pathsep + env.get("PATH", "")
    return env


def run_engine(command: list[str], cwd: Path, output: Path) -> Path:
    output.unlink(missing_ok=True)
    done = subprocess.run(command, cwd=cwd, env=engine_env(), capture_output=True, text=True, encoding="utf-8",
                          errors="replace", creationflags=core.NO_WINDOW, timeout=1200)
    if done.returncode != 0 or not output.exists() or output.stat().st_size < 1000:
        tail = " ".join((done.stderr or done.stdout or "").split())[-500:]
        raise EngineError(f"title engine failed: {tail}")
    return output


def remotion_overlay(data: dict, work: Path) -> Path:
    folder = engines_dir() / "remotion"
    props = work / "titles.json"
    props.write_text(json.dumps(data), encoding="utf-8", newline="\n")
    output = work / "titles-remotion.mov"
    command = [
        node("node"), str(folder / "node_modules" / "@remotion" / "cli" / "remotion-cli.js"), "render",
        "src/index.jsx", "Overlay", str(output), f"--props={props}", "--codec=prores", "--prores-profile=4444",
        "--pixel-format=yuva444p10le", "--image-format=png", f"--browser-executable={browser()}", "--timeout=60000", "--log=error",
    ]
    return run_engine(command, folder, output)


def hyperframes_page(data: dict) -> str:
    """One HTML page: every title and caption is a timed clip, moved by a paused GSAP timeline."""
    width, height = data["width"], data["height"]
    unit = min(width, height)
    size = round(unit * 0.13 * data["titleSize"])
    bottom = round(height * (0.2 if height > width else 0.09))
    clips, moves = [], []
    for index, item in enumerate(data["titles"]):
        words = "".join(f'<span class="mask"><span class="word">{html.escape(w)}</span></span>' for w in item["text"].split())
        sub = f'<div class="sub">{html.escape(item["sub"])}</div>' if item.get("sub") else ""
        clips.append(
            f'<div class="clip title" id="t{index}" data-start="{item["at"]:.3f}" data-duration="{item["dur"]:.3f}" '
            f'data-track-index="{1 + index % 2}"><div class="line">{words}</div><div class="bar"></div>{sub}</div>'
        )
        at, end = item["at"], item["at"] + item["dur"]
        moves.append(f'tl.set("#t{index}", {{opacity: 1}}, {at:.3f});')
        moves.append(f'tl.fromTo("#t{index} .word", {{yPercent: 112}}, {{yPercent: 0, duration: 0.42, ease: "power4.out", stagger: 0.07}}, {at:.3f});')
        moves.append(f'tl.fromTo("#t{index} .bar", {{scaleX: 0}}, {{scaleX: 1, duration: 0.5, ease: "expo.out"}}, {at + 0.18:.3f});')
        if sub:
            moves.append(f'tl.fromTo("#t{index} .sub", {{opacity: 0, y: 14}}, {{opacity: 1, y: 0, duration: 0.3, ease: "power2.out"}}, {at + 0.3:.3f});')
        moves.append(f'tl.to("#t{index}", {{opacity: 0, duration: 0.2, ease: "power1.in"}}, {max(at, end - 0.2):.3f});')
    for index, item in enumerate(data["captions"]):
        clips.append(
            f'<div class="clip caption" id="c{index}" data-start="{item["at"]:.3f}" data-duration="{item["dur"]:.3f}" '
            f'data-track-index="{3 + index % 2}">{html.escape(item["text"])}</div>'
        )
        moves.append(f'tl.fromTo("#c{index}", {{opacity: 0, scale: 0.9}}, {{opacity: 1, scale: 1, duration: 0.14, ease: "back.out(2)"}}, {item["at"]:.3f});')
        moves.append(f'tl.set("#c{index}", {{opacity: 0}}, {item["at"] + item["dur"]:.3f});')
    font = html.escape(data["font"])
    return f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={width}, height={height}" />
    <script src="gsap.min.js"></script>
    <style>
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ width: {width}px; height: {height}px; overflow: hidden; background: transparent; }}
      #root {{ position: relative; width: {width}px; height: {height}px; font-family: "{font}", "Segoe UI", sans-serif;
               font-weight: 700; color: {data["color"]}; text-align: center; }}
      .clip {{ position: absolute; left: 7%; width: 86%; opacity: 0;
               text-shadow: 0 2px 4px rgba(0,0,0,.55), 0 0 22px rgba(0,0,0,.45); }}
      .title {{ top: 46%; transform: translateY(-50%); }}
      .line {{ font-size: {size}px; line-height: 1.05; letter-spacing: .01em; }}
      .mask {{ display: inline-block; overflow: hidden; padding: 0 .12em; vertical-align: top; }}
      .word {{ display: inline-block; }}
      .bar {{ height: {max(3, round(unit * 0.007))}px; width: {round(size * 1.6)}px; margin: {round(size * 0.16)}px auto 0;
              background: {data["accent"]}; border-radius: 99px; transform-origin: 50% 50%; }}
      .sub {{ margin-top: {round(size * 0.18)}px; font-size: {round(unit * 0.042)}px; letter-spacing: .12em; color: {data["accent"]}; }}
      .caption {{ bottom: {bottom}px; font-size: {round(unit * 0.068)}px; }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{data["seconds"]:.3f}"
         data-width="{width}" data-height="{height}" data-fps="{data["fps"]}">
      {chr(10).join(clips)}
    </div>
    <script>
      const tl = gsap.timeline({{ paused: true }});
      {chr(10).join(moves)}
      tl.set({{}}, {{}}, {data["seconds"]:.3f});
      window.__timelines = window.__timelines || {{}};
      window.__timelines["main"] = tl;
      tl.seek(0);
    </script>
  </body>
</html>
"""


def hyperframes_overlay(data: dict, work: Path) -> Path:
    folder = engines_dir() / "hyperframes"
    page = folder / "edit"
    page.mkdir(exist_ok=True)
    shutil.copyfile(folder / "node_modules" / "gsap" / "dist" / "gsap.min.js", page / "gsap.min.js")
    shutil.copyfile(folder / "hyperframes.json", page / "hyperframes.json")
    (page / "index.html").write_text(hyperframes_page(data), encoding="utf-8", newline="\n")
    output = work / "titles-hyperframes.mov"
    command = [
        node("node"), str(folder / "node_modules" / "hyperframes" / "bin" / "hyperframes.mjs"), "render", str(page),
        "-o", str(output), "--format", "mov", "--fps", str(data["fps"]), "--quality", "draft", "--quiet",
    ]
    return run_engine(command, folder, output)


def overlay_video(engine: str, marks: dict, style: dict, width: int, height: int, fps: float, work: Path) -> Path | None:
    """The titles as a transparent video, or None when there is nothing to draw."""
    if engine == "builtin" or not (marks["titles"] or marks["captions"]):
        return None
    if not ready(engine):
        raise EngineError(f"{INFO[engine]['name']} is not installed yet: python -m sunting engines --install {engine}")
    if not browser():
        raise EngineError("no Chrome headless shell found: python -m playwright install chromium-headless-shell")
    data = spec(marks, style, width, height, fps)
    return remotion_overlay(data, work) if engine == "remotion" else hyperframes_overlay(data, work)
