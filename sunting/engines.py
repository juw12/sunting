"""Title engines. The built-in one is ASS text burned in by ffmpeg (see render.py).

Remotion and HyperFrames are optional: each draws the same titles and captions as a transparent
video (ProRes 4444), which ffmpeg then lays over the cut. They need Node and a Chrome headless shell.
"""

from __future__ import annotations

import html
import json
import os
import re
import shutil
import subprocess
import urllib.request
from pathlib import Path

from . import core

SOURCE = Path(__file__).parent / "engine_src"
REGISTRIES = ("https://registry.npmjs.org", "https://registry.npmmirror.com")
INFO = {
    "builtin": {"name": "Built-in", "blurb": "ffmpeg text. Fast, always there. A plainer version of each design: fades, a plate that wipes in, typed letters, no rolling number."},
    "remotion": {"name": "Remotion", "blurb": "React titles, moved by springs: the three title designs, the rolling day number, the word being said. Free for individuals and small teams (Remotion licence)."},
    "hyperframes": {"name": "HyperFrames", "blurb": "HTML + GSAP titles: the same designs, moved by GSAP eases. Apache-2.0."},
}


def ink(accent: str) -> str:
    """The text colour that reads on a plate of the accent colour: near black on a light one, white on a dark one."""
    value = accent.lstrip("#")
    red, green, blue = (int(value[spot:spot + 2], 16) for spot in (0, 2, 4))
    return "#111111" if 0.299 * red + 0.587 * green + 0.114 * blue > 140 else "#FFFFFF"


def type_step(text: str) -> float:
    """Seconds per typed letter: 45 ms, quicker when the title is long so it is always typed within 0.9 s."""
    return min(0.045, 0.9 / max(1, len(text)))


def counted(item: dict) -> tuple[str, int] | None:
    """A card that ends in a number ("DAY 12") is split so the number can roll up from the one before it."""
    found = re.fullmatch(r"(.*\D)(\d{1,4})", item["text"]) if item.get("card") else None
    return (found.group(1).strip(), int(found.group(2))) if found and int(found.group(2)) > 0 else None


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
        "titleDesign": text.get("title_design", "rise"), "captionDesign": text.get("caption_design", "pop"),
        "ink": ink(text["accent"]),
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
    # the composition is copied in every time: an engine installed by an older version keeps its packages
    # (the stamp is package.json) but must draw this version's designs
    shutil.copytree(SOURCE / "remotion" / "src", folder / "src", dirs_exist_ok=True)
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
    design = data.get("titleDesign", "rise")
    by_word = data.get("captionDesign") == "word"
    clips, moves = [], []

    def risen(item: dict) -> tuple[str, int, bool]:
        """The words of a title, each in its own mask; on a card the last one is the number that rolls."""
        count = counted(item)
        words = (count[0] if count else item["text"]).split()
        marked = "".join(f'<span class="mask"><span class="word">{html.escape(w)}</span></span>' for w in words)
        if count:
            marked += (f'<span class="mask"><span class="word"><span class="roll"><span class="new">{count[1]}</span>'
                       f'<span class="old">{count[1] - 1}</span></span></span></span>')
        return marked, len(words) + bool(count), bool(count)

    for index, item in enumerate(data["titles"]):
        at, end = item["at"], item["at"] + item["dur"]
        name = f"#t{index}"
        sub = html.escape(item["sub"]) if item.get("sub") else ""
        head = (f'<div class="clip title {design}" id="t{index}" data-start="{at:.3f}" data-duration="{item["dur"]:.3f}" '
                f'data-track-index="{1 + index % 2}">')
        moves.append(f'tl.set("{name}", {{opacity: 1}}, {at:.3f});')
        if design == "type":
            letters = "".join(f'<span class="ch" id="t{index}k{spot}">{html.escape(letter)}</span>' for spot, letter in enumerate(item["text"]))
            clips.append(f'{head}<div class="line">{letters}<span class="cursor"></span></div>' + (f'<div class="sub">{sub}</div>' if sub else "") + "</div>")
            step = type_step(item["text"])
            for spot in range(len(item["text"])):
                moves.append(f'tl.set("{name}k{spot}", {{display: "inline"}}, {at + spot * step:.3f});')
            written = at + len(item["text"]) * step
            blink = written + 0.2
            while blink < end - 0.25:  # the cursor goes off and on five times in two seconds once the line is written
                moves.append(f'tl.set("{name} .cursor", {{opacity: 0}}, {blink:.3f});')
                moves.append(f'tl.set("{name} .cursor", {{opacity: 1}}, {blink + 0.2:.3f});')
                blink += 0.4
            if sub:
                moves.append(f'tl.fromTo("{name} .sub", {{opacity: 0}}, {{opacity: 1, duration: 0.28, ease: "power2.out"}}, {written:.3f});')
        else:
            words, count, rolls = risen(item)
            if design == "block":
                clips.append(f'{head}<div class="plate"><div class="fill"></div><div class="line">{words}</div></div>'
                             + (f'<div class="tagline"><span class="tag">{sub}</span></div>' if sub else "") + "</div>")
                moves.append(f'tl.fromTo("{name} .fill", {{scaleX: 0}}, {{scaleX: 1, duration: 0.34, ease: "expo.out"}}, {at:.3f});')
                moves.append(f'tl.fromTo("{name} .word", {{yPercent: 112}}, {{yPercent: 0, duration: 0.4, ease: "power4.out", stagger: 0.07}}, {at + 0.1:.3f});')
                if sub:
                    moves.append(f'tl.fromTo("{name} .tag", {{clipPath: "inset(0 100% 0 0)"}}, {{clipPath: "inset(0 0% 0 0)", duration: 0.32, ease: "power3.out"}}, {at + 0.36:.3f});')
            else:
                clips.append(f'{head}<div class="line">{words}</div><div class="bar"></div>' + (f'<div class="sub">{sub}</div>' if sub else "") + "</div>")
                moves.append(f'tl.fromTo("{name} .word", {{yPercent: 112}}, {{yPercent: 0, duration: 0.42, ease: "power4.out", stagger: 0.07}}, {at:.3f});')
                moves.append(f'tl.fromTo("{name} .bar", {{scaleX: 0}}, {{scaleX: 1, duration: 0.5, ease: "expo.out"}}, {at + 0.18:.3f});')
                if sub:
                    moves.append(f'tl.fromTo("{name} .sub", {{opacity: 0, y: 14}}, {{opacity: 1, y: 0, duration: 0.3, ease: "power2.out"}}, {at + 0.3:.3f});')
            if rolls:
                turn = at + 0.07 * count + 0.36
                moves.append(f'tl.fromTo("{name} .new", {{yPercent: 112}}, {{yPercent: 0, duration: 0.45, ease: "back.out(1.6)"}}, {turn:.3f});')
                moves.append(f'tl.fromTo("{name} .old", {{yPercent: 0}}, {{yPercent: -112, duration: 0.3, ease: "power2.in"}}, {turn:.3f});')
        moves.append(f'tl.to("{name}", {{opacity: 0, duration: 0.2, ease: "power1.in"}}, {max(at, end - 0.2):.3f});')
    for index, item in enumerate(data["captions"]):
        words = item.get("words") or []
        head = (f'<div class="clip caption" id="c{index}" data-start="{item["at"]:.3f}" data-duration="{item["dur"]:.3f}" '
                f'data-track-index="{3 + index % 2}">')
        if by_word and len(words) > 1:
            clips.append(head + " ".join(f'<span class="cw" id="c{index}w{spot}">{html.escape(word)}</span>' for spot, (_, word) in enumerate(words)) + "</div>")
            for spot, (begin, _) in enumerate(words):
                until = words[spot + 1][0] if spot + 1 < len(words) else item["dur"]
                moves.append(f'tl.set("#c{index}w{spot}", {{color: "{data["accent"]}"}}, {item["at"] + begin:.3f});')
                moves.append(f'tl.fromTo("#c{index}w{spot}", {{scale: 1}}, {{scale: 1.08, duration: 0.1, ease: "back.out(3)"}}, {item["at"] + begin:.3f});')
                if spot + 1 < len(words):
                    moves.append(f'tl.set("#c{index}w{spot}", {{color: "{data["color"]}", scale: 1}}, {item["at"] + until:.3f});')
        else:
            clips.append(head + html.escape(item["text"]) + "</div>")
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
      .cw {{ display: inline-block; }}
      .roll {{ display: inline-block; position: relative; overflow: hidden; vertical-align: top; }}
      .new {{ display: inline-block; }}
      .old {{ position: absolute; left: 0; right: 0; top: 0; text-align: center; }}
      .plate {{ display: inline-block; position: relative; padding: {round(size * 0.14)}px {round(size * 0.2)}px; text-shadow: none; }}
      .fill {{ position: absolute; left: 0; top: 0; right: 0; bottom: 0; background: {data["accent"]}; transform-origin: 0 50%; }}
      .plate .line {{ position: relative; color: {data.get("ink") or ink(data["accent"])}; }}
      .tagline {{ margin-top: {round(size * 0.14)}px; text-shadow: none; }}
      .tag {{ display: inline-block; padding: {round(unit * 0.012)}px {round(unit * 0.028)}px; background: rgba(0,0,0,.66);
              font-size: {round(unit * 0.04)}px; letter-spacing: .12em; }}
      .type .line {{ white-space: pre-wrap; }}
      .ch {{ display: none; }}
      .cursor {{ display: inline-block; width: {max(2, round(size * 0.09))}px; height: {round(size * 0.8)}px; margin-left: {round(size * 0.07)}px;
                 background: {data["accent"]}; transform: translateY({round(size * 0.1)}px); }}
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
