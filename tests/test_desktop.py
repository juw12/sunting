"""Sunting as a program with its own window (sunting.desktop). Run: python -m pytest

The window itself needs a screen, so these tests stand a fake window in for pywebview. The real window is
checked by starting the app with SUNTING_WINDOW_TEST=<file>, which writes what happened and closes it.
"""

from __future__ import annotations

import json
import sys
import threading
import time
import types
import urllib.request
from pathlib import Path

from sunting import core, desktop, server
from test_sunting import ask


class FakeWindow:
    def __init__(self, picked=None):
        self.picked, self.asked, self.closed = picked, [], False

    def create_file_dialog(self, kind, file_types=()):
        self.asked.append((kind, file_types))
        return self.picked

    def get_current_url(self):
        return "http://127.0.0.1:1/"

    def destroy(self):
        self.closed = True


def fake_webview(monkeypatch, started, follows=False):
    """A pywebview that opens no window: start() loads the page like a browser would, then runs the callback.

    With `follows` the page keeps asking for the state, as the real start page does while ffmpeg is fetched.
    """
    module = types.ModuleType("webview")
    module.FOLDER_DIALOG, module.OPEN_DIALOG = 20, 10
    made = {}

    def create_window(title, url, **options):
        made.update(title=title, url=url, options=options, window=FakeWindow())
        return made["window"]

    def start(func=None, **options):
        made["start"] = options
        page = urllib.request.urlopen(made["url"], timeout=10).read().decode()
        token = page.split('name="sunting-token" content="')[1].split('"')[0]
        request = urllib.request.Request(made["url"] + "api/state", headers={"X-Sunting-Token": token, "User-Agent": "test window"})
        first = json.loads(urllib.request.urlopen(request, timeout=10).read())
        started.append(first["version"])
        made["first_state"] = first["doctor"]

        def keep_asking():
            while not made["window"].closed:
                try:
                    urllib.request.urlopen(request, timeout=10).read()
                except OSError:
                    return
                time.sleep(0.2)

        if follows:
            threading.Thread(target=keep_asking, daemon=True).start()
        if func:
            func()

    module.create_window, module.start = create_window, start
    monkeypatch.setitem(sys.modules, "webview", module)
    return made


def test_app_window_opens_the_editor_and_stops_it_when_closed(home, monkeypatch, tmp_path):
    started = []
    made = fake_webview(monkeypatch, started)
    monkeypatch.setattr(desktop.doctor, "check", lambda: {"ready": True, "ffmpeg": "ffmpeg"})
    report = tmp_path / "window.json"
    assert desktop.run(str(report)) == 0
    assert made["title"] == "Sunting" and made["url"].startswith("http://127.0.0.1:")  # this computer only
    assert made["start"]["private_mode"] is False  # the window keeps its settings between starts
    seen = core.read_json(report)
    assert seen["started"] is True and "/api/state" in seen["page_calls"] and seen["browser"] == "test window"
    assert made["window"].closed  # the smoke test closes its window
    assert server.PICKER is None
    try:  # the editor stopped with the window: nothing answers on its port any more
        urllib.request.urlopen(made["url"], timeout=2)
        raise AssertionError("the editor is still running")
    except OSError:
        pass


def test_on_a_first_start_the_window_fetches_ffmpeg_and_the_page_follows(home, monkeypatch, tmp_path):
    """Found with the released 0.8.0 on an office PC: the page showed a command to type and never changed."""
    made = fake_webview(monkeypatch, [], follows=True)
    have = {"ffmpeg": ""}
    during = []
    monkeypatch.setattr(desktop.doctor, "FETCH", {"state": "", "note": ""})
    monkeypatch.setattr(desktop.doctor, "check", lambda: {"ready": bool(have["ffmpeg"]), "ffmpeg": have["ffmpeg"], "fetch": desktop.doctor.FETCH["state"]})

    def fetch(echo):
        during.append(desktop.doctor.FETCH["state"])
        have["ffmpeg"] = "ffmpeg"
        return "bin"

    monkeypatch.setattr(desktop.doctor, "fetch_ffmpeg", fetch)
    monkeypatch.setattr(server, "PAGE_TOLD", {})
    report = tmp_path / "window.json"
    assert desktop.run(str(report)) == 0
    assert made["first_state"]["fetch"] == "fetching"  # said before the page loads: no command to type is shown
    assert during == ["fetching"]
    seen = core.read_json(report)
    assert seen["first_start"] == "fetched" and seen["ffmpeg"] is True
    assert seen["page_told"] == {"ready": True, "fetch": "", "settling": False}  # the page asked again and knows ffmpeg is here
    assert desktop.doctor.FETCH["state"] == ""


def test_the_window_report_waits_for_the_answer_to_the_pages_first_question(home, monkeypatch, tmp_path):
    """Seen on GitHub's Windows machine (run 48411044038): the page had asked, the answer was still being worked
    out (the first look at a new ffmpeg takes seconds), and the report wrote down that the page knew nothing."""
    monkeypatch.setattr(desktop.doctor, "check", lambda: {"ready": True, "ffmpeg": "ffmpeg"})
    monkeypatch.setattr(server, "PAGE_CALLS", [("/api/state", "test window")])
    monkeypatch.setattr(server, "PAGE_TOLD", {})
    threading.Timer(1.2, lambda: server.PAGE_TOLD.update(ready=True, fetch="")).start()
    window = FakeWindow()
    seen = desktop.window_report(window, str(tmp_path / "window.json"), first="fetched")
    assert seen["started"] is True and seen["page_told"] == {"ready": True, "fetch": ""}
    assert window.closed


def test_the_window_report_waits_while_the_page_is_told_that_ffmpeg_has_not_answered(home, monkeypatch, tmp_path):
    """Seen on GitHub's Windows machine (runs 48465664601 and 48496346729): after the fetch the page was told
    "not ready, nothing being fetched", and the report wrote that down as the end. Since 0.11.1 the page is
    told that ffmpeg has not answered yet and asks again, and the report waits for what it is told next."""
    monkeypatch.setattr(desktop.doctor, "check", lambda: {"ready": True, "ffmpeg": "ffmpeg"})
    monkeypatch.setattr(server, "PAGE_CALLS", [("/api/state", "test window")])
    monkeypatch.setattr(server, "PAGE_TOLD", {"ready": False, "fetch": "", "settling": True})
    threading.Timer(1.2, lambda: server.PAGE_TOLD.update(ready=True, fetch="", settling=False)).start()
    window = FakeWindow()
    seen = desktop.window_report(window, str(tmp_path / "window.json"), first="fetched")
    assert seen["page_told"] == {"ready": True, "fetch": "", "settling": False}
    assert window.closed


def test_choosing_a_folder_uses_the_windows_own_dialog(monkeypatch):
    module = types.ModuleType("webview")
    module.FOLDER_DIALOG, module.OPEN_DIALOG = 20, 10
    monkeypatch.setitem(sys.modules, "webview", module)
    window = FakeWindow(picked=("/Volumes/CARD/DCIM",))
    assert desktop.choose(window, "folder") == "/Volumes/CARD/DCIM"
    assert window.asked[0][0] == 20
    assert desktop.choose(FakeWindow(picked=None), "file") == ""  # cancelled
    assert desktop.choose(FakeWindow(picked="/music/song.mp3"), "file") == "/music/song.mp3"


def test_the_page_asks_the_app_window_for_a_folder(planned, monkeypatch):
    """Inside the packed app there is no second Python for a tkinter dialog: the server must use the window's."""
    web = server.make_server(0)
    threading.Thread(target=web.serve_forever, daemon=True).start()
    monkeypatch.setattr(server, "PICKER", lambda kind: f"/picked/{kind}")
    try:
        reply, payload = ask(web.server_address[1], "POST", "/api/pick/folder", body={})
        assert reply.status == 200 and json.loads(payload)["path"] == "/picked/folder"
    finally:
        web.shutdown()
        web.server_close()


def test_without_pywebview_the_app_opens_in_the_browser(monkeypatch):
    monkeypatch.setitem(sys.modules, "webview", None)  # import webview now fails
    opened = []
    monkeypatch.setattr(server, "serve", lambda port, browser: opened.append((port, browser)) or 0)
    assert desktop.run() == 0 and opened == [(8787, True)]


def test_packed_ffmpeg_comes_first(monkeypatch, tmp_path):
    (tmp_path / "bin").mkdir()
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    monkeypatch.setenv("PATH", "/usr/bin")
    monkeypatch.setattr(core, "PACKED_TOOLS", "")
    assert desktop.use_packed_tools() == str(tmp_path / "bin")
    import os

    assert os.environ["PATH"].split(os.pathsep)[0] == str(tmp_path / "bin")
    # Found by the packed-program field check on a Mac: an ffmpeg installed with Homebrew was used instead of
    # the one packed inside, because on a Mac that folder is looked at before PATH.
    name = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
    installed = tmp_path / "homebrew"
    installed.mkdir()
    for folder in (tmp_path / "bin", installed):
        (folder / name).write_bytes(b"x")
    monkeypatch.setattr(core, "MAC_FFMPEG", (str(installed),))
    monkeypatch.setattr(sys, "platform", "darwin")
    assert core.tool("ffmpeg") == str(tmp_path / "bin" / name)
    monkeypatch.setattr(core, "PACKED_TOOLS", "")  # not packed: the installed one, as before
    monkeypatch.setenv("SUNTING_HOME", str(tmp_path / "empty-home"))
    if os.name != "nt":
        assert core.tool("ffmpeg") == str(installed / name)


def test_the_packed_program_is_also_the_command_line(home, monkeypatch, capsys):
    """Sunting.exe doctor / Sunting.exe edit <folder>: words after the name go to the command line, no window."""
    import sunting.__main__ as command_line

    seen = []
    monkeypatch.setattr(command_line.doctor, "report", lambda fix=False: seen.append(("doctor", fix)) or 0)
    monkeypatch.setattr(desktop, "run", lambda report="": seen.append(("window", report)) or 0)
    assert desktop.main(["doctor", "--fix"]) == 0 and seen == [("doctor", True)]
    said = capsys.readouterr().out
    assert "command: doctor --fix" in said and "ended with 0" in said
    assert desktop.main(["no-such-command"]) == 2  # wrong words end the program, they do not open a window
    assert seen == [("doctor", True)]
    capsys.readouterr()

    def broken(fix=False):
        raise FileNotFoundError("a tool is missing")

    monkeypatch.setattr(command_line.doctor, "report", broken)
    assert desktop.main(["doctor"]) == 1  # a fault ends the program with its story in the log, not in a box
    told = capsys.readouterr()
    assert "a tool is missing" in told.err and "ended with 1" in told.out
    monkeypatch.delenv("SUNTING_WINDOW_TEST", raising=False)
    for words in ([], ["app"], ["-psn_0_12345"]):  # by itself, or as macOS once started apps: the window
        assert desktop.main(words) == 0
    assert seen[1:] == [("window", "")] * 3


def test_sample_clips_do_not_need_a_voice_that_cannot_be_started(monkeypatch, tmp_path):
    """Found by the packed-program field check: with no PowerShell on PATH the sample clips stopped half made."""
    from sunting import demo

    import os

    if os.name == "nt":  # the fault as it happened: a PowerShell that is not there is really started
        monkeypatch.setattr(demo, "powershell", lambda: str(tmp_path / "no-such-program.exe"))
        assert demo.speak("hello", tmp_path / "voice.wav") is False  # the caller then uses tone bursts
        monkeypatch.undo()
        assert demo.powershell().lower().endswith("powershell.exe") and os.path.isabs(demo.powershell())

    def cannot_start(words, **_):  # the same on every system: whichever voice program it is, it cannot be started
        raise FileNotFoundError(words[0])

    monkeypatch.setattr(demo.subprocess, "run", cannot_start)
    assert demo.speak("hello", tmp_path / "voice.wav") is False


def test_sample_clips_get_the_macs_own_voice(monkeypatch, tmp_path):
    """On a Mac the sample clips had tone bursts where the talk is, so the sample showed no talk cut and no caption."""
    from sunting import demo

    asked = []

    def say(words, **_):
        asked.append(words)
        if len(asked) == 1:
            Path(words[2]).write_bytes(b"RIFF" + bytes(4000))
            return types.SimpleNamespace(returncode=0)
        raise OSError("no voice on this Mac")

    monkeypatch.setattr(demo.sys, "platform", "darwin")
    monkeypatch.setattr(demo.subprocess, "run", say)
    assert demo.speak("Day twelve.", tmp_path / "voice.wav") is True
    assert asked[0][0] == "/usr/bin/say" and asked[0][-1] == "Day twelve." and "-o" in asked[0]
    assert demo.speak("Day twelve.", tmp_path / "other.wav") is False  # then tone bursts, as before


class EmptyWindow:
    """A window whose page never loads by itself, as seen once on an office PC."""

    def __init__(self, loads_when_told=False, deaf=False):
        self.loads_when_told, self.deaf, self.told, self.title = loads_when_told, deaf, [], ""

    def load_url(self, address):
        if self.deaf:
            raise RuntimeError("Main window failed to start")
        self.told.append(address)
        if self.loads_when_told:
            server.PAGE_CALLS.append(("/api/state", "test window"))

    def set_title(self, title):
        self.title = title


def test_a_window_that_loads_its_page_is_left_alone(monkeypatch):
    monkeypatch.setattr(server, "PAGE_CALLS", [("/api/state", "test window")])
    window, opened = EmptyWindow(), []
    assert desktop.watch_window(window, "http://127.0.0.1:1/", threading.Event(), patience=0.3, opener=opened.append) == "window"
    assert window.told == [] and opened == [] and window.title == ""


def test_an_empty_window_is_told_to_load_the_page_again(monkeypatch, capsys):
    monkeypatch.setattr(server, "PAGE_CALLS", [])
    window, opened = EmptyWindow(loads_when_told=True), []
    assert desktop.watch_window(window, "http://127.0.0.1:1/", threading.Event(), patience=0.3, opener=opened.append) == "reloaded"
    assert window.told == ["http://127.0.0.1:1/"] and opened == []
    assert "loading it again" in capsys.readouterr().out


def test_a_window_that_stays_empty_opens_the_editor_in_the_browser(monkeypatch, capsys):
    monkeypatch.setattr(server, "PAGE_CALLS", [])
    for window in (EmptyWindow(), EmptyWindow(deaf=True)):
        opened = []
        assert desktop.watch_window(window, "http://127.0.0.1:1/", threading.Event(), patience=0.3, opener=opened.append) == "browser"
        assert opened == ["http://127.0.0.1:1/"]
        assert "browser" in window.title and "close this window" in window.title
    said = capsys.readouterr().out
    assert "opening the editor in the browser instead: http://127.0.0.1:1/" in said
    assert "could not be told" in said  # the deaf window's own words are in the log


def test_a_closed_window_opens_no_browser(monkeypatch):
    monkeypatch.setattr(server, "PAGE_CALLS", [])
    window, opened, closed = EmptyWindow(), [], threading.Event()
    threading.Timer(0.2, closed.set).start()
    began = time.time()
    assert desktop.watch_window(window, "http://127.0.0.1:1/", closed, patience=5.0, opener=opened.append) == "closed"
    assert time.time() - began < 2 and window.told == [] and opened == []


def test_the_window_report_says_how_the_window_got_its_page(tmp_path, monkeypatch):
    monkeypatch.setenv("SUNTING_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(server, "PAGE_CALLS", [("/api/state", "test window")])
    monkeypatch.setattr(desktop, "WINDOW", {"state": "reloaded"})
    seen = desktop.window_report(FakeWindow(), str(tmp_path / "window.json"), wait=1)
    assert seen["started"] is True and seen["window"] == "reloaded"
    assert json.loads((tmp_path / "window.json").read_text(encoding="utf-8"))["window"] == "reloaded"
