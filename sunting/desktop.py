"""Sunting as a program of its own: the editor in its own window, with no browser tab and no terminal.

    python -m sunting app            # needs pywebview
    Sunting.app / Sunting.exe        # the same, packed with Python by scripts/build_app.py

The editor is still the local server (127.0.0.1, a free port, a token for this run); the window is the only
thing that talks to it, and closing the window stops it. Nothing leaves the computer.
"""

from __future__ import annotations

import json
import os
import sys
import threading
import time
from pathlib import Path

from . import __version__, core, doctor, server

TITLE = "Sunting"
BEGAN = time.time()  # the program's start, near enough: this module is loaded first
MEDIA = ("Media (*.mp3;*.wav;*.m4a;*.flac;*.mp4;*.mov;*.mkv;*.cube)", "All files (*.*)")


def packed() -> bool:
    """True inside Sunting.app / Sunting.exe, false when run from the source."""
    return bool(getattr(sys, "frozen", False))


def use_packed_tools() -> str:
    """Use the ffmpeg that was packed into the app (if any) before any other on this computer."""
    folder = Path(getattr(sys, "_MEIPASS", Path(__file__).parent.parent)) / "bin"
    if not folder.is_dir():
        return ""
    core.PACKED_TOOLS = str(folder)  # also before a Homebrew ffmpeg, which core.tool() looks for ahead of PATH on a Mac
    os.environ["PATH"] = str(folder) + os.pathsep + os.environ.get("PATH", "")
    return str(folder)


def keep_a_log() -> Path:
    """A packed app has no terminal: what the editor prints goes to a file in its data folder."""
    target = core.data_root() / "sunting-app.log"
    if packed():
        stream = open(target, "a", encoding="utf-8", buffering=1)  # noqa: SIM115 - open for the app's whole life
        sys.stdout = sys.stderr = stream
    return target


def hear_the_window() -> None:
    """What pywebview has to say (a browser engine that did not start, say) goes where the app's words go."""
    import logging

    logger = logging.getLogger("pywebview")
    if not any(getattr(handler, "sunting", False) for handler in logger.handlers):
        handler = logging.StreamHandler(sys.stdout)
        handler.sunting = True
        handler.setFormatter(logging.Formatter("window: %(levelname)s %(message)s"))
        logger.addHandler(handler)


def choose(window, kind: str) -> str:
    """The system's own 'choose a folder / file' window, owned by the app's window."""
    import webview

    kinds = getattr(webview, "FileDialog", None)
    if kind == "folder":
        picked = window.create_file_dialog(kinds.FOLDER if kinds else webview.FOLDER_DIALOG)
    else:
        picked = window.create_file_dialog(kinds.OPEN if kinds else webview.OPEN_DIALOG, file_types=MEDIA)
    if not picked:
        return ""
    return str(picked if isinstance(picked, str) else picked[0])


WINDOW = {"state": ""}  # how the window got its page: "waiting", then "window", "reloaded", "browser" or "closed"
PATIENCE = 25.0  # seconds without a call from the page before the next step


def step(what: str) -> None:
    """One line in the log with the seconds since the program started, so a slow start says where the time went."""
    print(f"+{time.time() - BEGAN:.1f} s: {what}", flush=True)


def page_asked() -> bool:
    """True once the window's page has called the editor: it is drawn and its script runs."""
    return bool(server.PAGE_CALLS)


def watch_window(window, address: str, stop: threading.Event, patience: float = PATIENCE, opener=None) -> str:
    """A window that stays empty is not left that way.

    Seen once on an office PC: the window opened, its page never loaded, and nothing said why. So: if the page
    has not called the editor after `patience` seconds the window is told to load it again, and after as long
    again the editor is opened in the browser, where it works the same. Closing the window still stops it.
    """

    def wait() -> bool:
        end = time.time() + patience
        while time.time() < end and not stop.is_set():
            if page_asked():
                return True
            stop.wait(min(0.5, patience / 10))
        return page_asked()

    WINDOW["state"] = "waiting"
    if wait():
        WINDOW["state"] = "window"
        step("the window's page called the editor")
    elif not stop.is_set():
        print(f"the window has not loaded the editor after {patience:.0f} s, loading it again", flush=True)
        try:
            window.load_url(address)
        except Exception as error:  # a window that never came up cannot be told anything
            print(f"the window could not be told to load it: {error}", flush=True)
        if wait():
            WINDOW["state"] = "reloaded"
        elif not stop.is_set():
            print(f"the window is still empty, opening the editor in the browser instead: {address}", flush=True)
            if opener is None:
                import webbrowser

                opener = webbrowser.open
            try:
                opener(address)
                WINDOW["state"] = "browser"
                window.set_title(f"{TITLE} - opened in your browser (close this window to stop)")
            except Exception as error:
                print(f"could not open the browser or name the window: {error}", flush=True)
    if WINDOW["state"] == "waiting":  # closed before any of it, or the browser could not be opened
        WINDOW["state"] = "closed" if stop.is_set() else "empty"
    return WINDOW["state"]


def window_report(window, target: str, wait: float = 60.0, first: str = "") -> dict:
    """What the window really shows, written to a file, then the window is closed (the app's own smoke test).

    `first` says how a first start went: "fetched" or "failed" when ffmpeg had to be fetched, "" when it was there.
    """
    # The page's strict content policy refuses injected script, so the window is not asked what it shows.
    # The proof is on the server's side: only the page's own script can call the editor with this run's token.
    seen = {"version": __version__, "packed": packed(), "started": False, "ffmpeg": bool(doctor.check()["ffmpeg"]), "first_start": first}
    end, longer = time.time() + wait, False
    while time.time() < end and not seen["started"]:
        calls = list(server.PAGE_CALLS)
        if any(path.startswith("/api/state") for path, _ in calls):
            seen.update(started=True, page_calls=[path for path, _ in calls], browser=calls[0][1])
        if WINDOW["state"] == "browser" and not longer:  # the browser was just asked to stand in and may have to start first
            end, longer = max(end, time.time() + 45), True
        time.sleep(0.5)
    if first:
        # A page that loaded while ffmpeg was on its way was told so. Only by asking again, by itself, does it
        # learn how that ended. What it was last told is the proof that it is not left showing the old state.
        # Its first question may still be on its way to an answer (the first look at a new ffmpeg takes seconds),
        # and a new ffmpeg may not answer at once: then the page was told so and asks again every two seconds.
        patient = time.time() + 45
        while time.time() < patient and (
            not server.PAGE_TOLD or server.PAGE_TOLD.get("fetch") == "fetching" or server.PAGE_TOLD.get("settling")
        ):
            time.sleep(0.5)
        seen["page_told"] = dict(server.PAGE_TOLD)
    settled = time.time() + 3
    while seen["started"] and WINDOW["state"] == "waiting" and time.time() < settled:
        time.sleep(0.1)  # the watcher looks twice a second
    seen["window"] = WINDOW["state"]
    try:
        seen["address"] = window.get_current_url() or ""
    except Exception as error:  # some window kinds cannot say
        seen["address"] = f"unknown ({error})"[:120]
    core.write_json(target, seen)
    window.destroy()
    return seen


def run(report: str = "") -> int:
    """Open the editor in its own window and stay until it is closed."""
    try:
        import webview
    except ImportError:
        print("The app window needs pywebview:  pip install pywebview   (opening the browser instead)", flush=True)
        return server.serve(8787, True)
    log = keep_a_log()
    hear_the_window()
    tools = use_packed_tools()
    web = server.make_server(0)  # this computer only, any free port
    threading.Thread(target=web.serve_forever, daemon=True).start()
    address = f"http://127.0.0.1:{web.server_address[1]}/"
    print(f"Sunting {__version__} app window on {address} (packed: {packed()}, tools: {tools or 'PATH'}, log: {log})", flush=True)
    ready = doctor.check()["ready"]
    step(f"looked at the tools (ffmpeg {'there' if ready else 'missing, the program fetches it'})")
    if not ready:  # said before the page loads, so the page never shows a command to type
        doctor.FETCH.update(state="fetching", note="")
    window = webview.create_window(TITLE, address, width=1440, height=900, min_size=(390, 600), background_color="#0E0E0E")
    server.PICKER = lambda kind: choose(window, kind)

    def after_start() -> None:
        step("the window is on the screen")
        first = ""
        if doctor.FETCH["state"] == "fetching":  # the page follows it and switches its buttons on
            first = "fetched" if doctor.fetch_for_window(print) else "failed"
        if report:
            print("window report:", json.dumps(window_report(window, report, first=first)), flush=True)

    store = core.data_root() / "window"
    store.mkdir(parents=True, exist_ok=True)
    closed = threading.Event()
    del server.PAGE_CALLS[:]  # only this window's page counts
    threading.Thread(target=watch_window, args=(window, address, closed), daemon=True).start()
    step("starting the window")
    try:
        webview.start(after_start, private_mode=False, storage_path=str(store))
    finally:
        closed.set()
        server.PICKER = None
        web.shutdown()
        web.server_close()
    return 0


def main(argv: list[str] | None = None) -> int:
    """Entry of the packed app. Started by itself it opens the window. Started with words after its name it
    is the command line (Sunting.exe doctor, Sunting.exe edit <folder>), and what that prints goes to the
    app's log file, because a packed app has no terminal. SUNTING_WINDOW_TEST=<file> writes what the window
    shows there and closes."""
    import multiprocessing

    multiprocessing.freeze_support()
    words = [word for word in (sys.argv[1:] if argv is None else argv) if not word.startswith("-psn_")]
    if words and words[0] != "app":
        from .__main__ import main as command_line

        log = keep_a_log()
        tools = use_packed_tools()
        print(f"Sunting {__version__} command: {' '.join(words)} (packed: {packed()}, tools: {tools or 'PATH'}, log: {log})", flush=True)
        try:
            code = command_line(words)
        except SystemExit as stop:  # the command line's own way to say "wrong words"
            code = stop.code if isinstance(stop.code, int) else 1
        except Exception:  # left alone, a packed app shows this in a box and waits for a click nobody sees
            import traceback

            traceback.print_exc()
            code = 1
        print(f"Sunting command ended with {code}", flush=True)
        return code
    return run(os.environ.get("SUNTING_WINDOW_TEST", ""))
