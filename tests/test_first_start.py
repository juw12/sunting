"""The first start of the program on a computer that has nothing: ffmpeg has to be fetched.

Found on an office PC with the released 0.8.0 program: every download was refused over a certificate, the
program had no ffmpeg, and the start page asked for a Python command in a program that has no Python.
"""

import io
import os
import ssl
import urllib.error
import zipfile

import pytest

from sunting import core, doctor


class Reply(io.BytesIO):
    status = 200


def refusal():
    return urllib.error.URLError(ssl.SSLCertVerificationError(1, "certificate verify failed: unable to get issuer certificate"))


def test_a_refused_download_is_tried_with_the_other_certificate_lists(monkeypatch):
    seen = []

    def urlopen(request, timeout=None, context=None):
        seen.append(context)
        if len(seen) < 2:
            raise refusal()
        return Reply(b"ok")

    monkeypatch.setattr("urllib.request.urlopen", urlopen)
    assert core.open_url("https://example.org/file").read() == b"ok"
    assert seen[0] is None  # the first try is the system's list, as before
    # The second try is what Python 3.13 does by itself: a certificate the system trusts is enough.
    assert seen[1].verify_flags & ssl.VERIFY_X509_PARTIAL_CHAIN


def test_every_certificate_list_still_checks_the_certificate_and_the_name():
    lists = core.certificate_lists()
    assert lists
    for context in lists:
        assert context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname


def test_a_download_refused_by_every_list_is_refused(monkeypatch):
    seen = []

    def urlopen(request, timeout=None, context=None):
        seen.append(context)
        raise refusal()

    monkeypatch.setattr("urllib.request.urlopen", urlopen)
    with pytest.raises(urllib.error.URLError):
        core.open_url("https://example.org/file")
    assert len(seen) == 1 + len(core.certificate_lists())


def test_a_fault_that_is_not_a_certificate_is_not_tried_again(monkeypatch):
    seen = []

    def urlopen(request, timeout=None, context=None):
        seen.append(context)
        raise urllib.error.URLError("timed out")

    monkeypatch.setattr("urllib.request.urlopen", urlopen)
    with pytest.raises(urllib.error.URLError):
        core.open_url("https://example.org/file")
    assert len(seen) == 1


def test_a_request_is_never_sent_twice(monkeypatch):
    """Sending a request through a proxy rewrites it, so each try gets its own copy (seen as 502 on an office PC)."""
    import urllib.request

    sent = []

    def urlopen(request, timeout=None, context=None):
        assert not getattr(request, "used", False), "the same request was sent again"
        request.used = True
        request.host = "proxy.example:8080"  # what urllib does to a request that goes through a proxy
        sent.append(request)
        if len(sent) < 3:
            raise refusal()
        return Reply(b"ok")

    monkeypatch.setattr("urllib.request.urlopen", urlopen)
    mine = urllib.request.Request("https://example.org/file", headers={"Range": "bytes=5-", "User-Agent": "sunting"})
    assert core.open_url(mine).read() == b"ok"
    assert len(sent) == 3 and mine not in sent and not getattr(mine, "used", False)
    for copy in sent:
        assert copy.full_url == "https://example.org/file" and copy.get_method() == "GET"
        assert copy.get_header("Range") == "bytes=5-" and copy.get_header("User-agent") == "sunting"


@pytest.mark.skipif(os.name != "nt", reason="ffmpeg is fetched by the program on Windows only")
def test_ffmpeg_is_fetched_through_the_download_that_tries_again(monkeypatch, tmp_path):
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w") as bundle:
        bundle.writestr("ffmpeg-8.0-essentials_build/bin/ffmpeg.exe", b"ffmpeg")
        bundle.writestr("ffmpeg-8.0-essentials_build/bin/ffprobe.exe", b"ffprobe")
    asked = []

    def open_url(request, timeout=30):
        asked.append(request.full_url)
        return Reply(packed.getvalue())

    def no_other_way(*_, **__):
        raise AssertionError("ffmpeg was fetched past core.open_url")

    monkeypatch.setattr(core, "data_root", lambda: tmp_path)
    monkeypatch.setattr(core, "open_url", open_url)
    monkeypatch.setattr("urllib.request.urlopen", no_other_way)
    said = []
    assert doctor.fetch_ffmpeg(said.append) == str(tmp_path / "bin")
    assert asked == [doctor.FFMPEG_ZIP]
    assert (tmp_path / "bin" / "ffmpeg.exe").read_bytes() == b"ffmpeg" and (tmp_path / "bin" / "ffprobe.exe").read_bytes() == b"ffprobe"


@pytest.mark.skipif(os.name != "nt", reason="ffmpeg is fetched by the program on Windows only")
def test_ffmpeg_is_never_there_under_its_name_before_it_is_whole(monkeypatch, tmp_path):
    """The start page asks for ffmpeg while it is fetched. A program that is still being written cannot be started."""
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w") as bundle:
        bundle.writestr("build/bin/ffmpeg.exe", b"ffmpeg" * 1000)
        bundle.writestr("build/bin/ffprobe.exe", b"ffprobe" * 1000)
    monkeypatch.setattr(core, "data_root", lambda: tmp_path)
    monkeypatch.setattr(core, "open_url", lambda request, timeout=30: Reply(packed.getvalue()))
    moved, put_in_place = [], os.replace

    def replace(source, target):
        # The moment before a tool gets its name: it is whole under the other name, and not there under its own.
        moved.append((os.path.basename(source), os.path.basename(target), os.path.getsize(source), os.path.exists(target)))
        put_in_place(source, target)

    monkeypatch.setattr(doctor.os, "replace", replace)
    doctor.fetch_ffmpeg(lambda line: None)
    assert sorted(moved) == [("ffmpeg.exe.part", "ffmpeg.exe", 6000, False), ("ffprobe.exe.part", "ffprobe.exe", 7000, False)]
    assert sorted(path.name for path in (tmp_path / "bin").iterdir()) == ["ffmpeg.exe", "ffprobe.exe"]


def test_the_start_page_gets_an_answer_while_ffmpeg_cannot_be_started(monkeypatch):
    """Seen on a first start: the page asked while ffmpeg.exe was being written, got an error and stayed empty."""
    from sunting import server

    def in_use(*_, **__):
        raise PermissionError(32, "The process cannot access the file because it is being used by another process")

    works = core.run
    monkeypatch.setattr(core, "_TITLES", {})
    monkeypatch.setattr(core, "run", in_use)
    monkeypatch.setattr(server, "PAGE_TOLD", {})
    told = server.state()["doctor"]
    assert told["ffmpeg"] and told["titles"] is False and told["ready"] is False
    assert server.PAGE_TOLD["ready"] is False
    # the page is told that ffmpeg is there and has not answered, so it asks again instead of staying off
    assert told["settling"] is True and server.PAGE_TOLD["settling"] is True
    monkeypatch.setattr(core, "run", works)  # a moment later it can be started: the no was not kept
    assert doctor.check()["titles"] is True and doctor.check()["ready"] is True
    assert server.state()["doctor"]["settling"] is False and server.PAGE_TOLD == {"ready": True, "fetch": "", "settling": False}


def test_an_ffmpeg_that_did_not_answer_is_not_called_missing_or_without_titles(monkeypatch, tmp_path):
    """Twice on a first start (0.10.0 and 0.11.0, GitHub's Windows machine) the page was last told "not ready,
    nothing being fetched" and stayed there. `settling` tells the three cases apart for the page."""
    refused = type("Refused", (), {"returncode": 1, "stdout": "", "stderr": ""})()
    monkeypatch.setattr(core, "_TITLES", {})
    monkeypatch.setattr(core, "run", lambda *_, **__: refused)  # it starts and ends with an error
    assert doctor.check()["settling"] is True and doctor.check()["ready"] is False

    no_ass = type("Answered", (), {"returncode": 0, "stdout": " T.. scale  V->V  Scale the input video size.\n", "stderr": ""})()
    monkeypatch.setattr(core, "run", lambda *_, **__: no_ass)  # it answers, and has no libass: that is an answer
    status = doctor.check()
    assert status["settling"] is False and status["titles"] is False and status["ready"] is False

    monkeypatch.setattr(core, "data_root", lambda: tmp_path)  # no ffmpeg anywhere: missing, not settling
    monkeypatch.setattr(core, "PACKED_TOOLS", "")
    monkeypatch.setattr(core, "MAC_FFMPEG", ())
    monkeypatch.setattr(core.shutil, "which", lambda name: None)
    monkeypatch.setattr(doctor.shutil, "which", lambda name: None)
    status = doctor.check()
    assert status["ffmpeg"] == "" and status["settling"] is False and status["ready"] is False


def test_a_fetch_that_ends_while_the_tools_are_looked_at_is_still_called_fetching(monkeypatch):
    """The cause of the page that stayed "not ready" after a first start (0.10.0, 0.11.0, 0.11.1). The page asked
    while ffmpeg.exe was in place and ffprobe.exe was not. The first look at the new ffmpeg took 2.8 s, the fetch
    ended inside them, and the answer said: ffprobe missing, nothing being fetched. True of no moment."""
    here = {"ffmpeg": "bin/ffmpeg.exe", "ffprobe": ""}

    def tool(name):
        if not here[name]:
            raise core.ToolMissing(name)
        return here[name]

    def first_look():  # the fetch ends while ffmpeg is asked what it can do
        here["ffprobe"] = "bin/ffprobe.exe"
        doctor.FETCH.update(state="", note="")
        return True

    monkeypatch.setattr(doctor, "FETCH", {"state": "fetching", "note": ""})
    monkeypatch.setattr(doctor, "have", lambda module: True)
    monkeypatch.setattr(core, "tool", tool)
    monkeypatch.setattr(core, "_TITLES", {"bin/ffmpeg.exe": True})
    monkeypatch.setattr(core, "can_burn_titles", first_look)
    told = doctor.check()
    assert told["ffprobe"] == "" and told["ready"] is False
    assert told["fetch"] == "fetching"  # so the page asks again
    again = doctor.check()
    assert again["ready"] is True and again["fetch"] == ""


def test_the_start_page_is_told_what_happens_to_ffmpeg(monkeypatch):
    monkeypatch.setattr(doctor, "FETCH", {"state": "", "note": ""})
    assert doctor.check()["fetch"] == ""

    def fails(echo):
        assert doctor.check()["fetch"] == "fetching"  # while it runs the page says it is being fetched
        raise RuntimeError("could not download ffmpeg; put ffmpeg.exe and ffprobe.exe in X")

    said = []
    monkeypatch.setattr(doctor, "fetch_ffmpeg", fails)
    assert doctor.fetch_for_window(said.append) is False
    state = doctor.check()
    assert state["fetch"] == "failed" and "put ffmpeg.exe and ffprobe.exe in X" in state["fetch_note"]
    assert said and "could not be fetched" in said[0]

    monkeypatch.setattr(doctor, "fetch_ffmpeg", lambda echo: "bin")
    assert doctor.fetch_for_window(said.append) is True
    assert doctor.check()["fetch"] == "" and doctor.check()["fetch_note"] == ""


def test_the_packed_program_does_not_ask_for_a_python_command(monkeypatch, tmp_path):
    monkeypatch.setattr(core, "data_root", lambda: tmp_path)
    monkeypatch.setattr(core, "PACKED_TOOLS", "")
    monkeypatch.setattr(core, "MAC_FFMPEG", ())
    monkeypatch.setattr(core.shutil, "which", lambda name: None)
    with pytest.raises(core.ToolMissing) as plain:
        core.tool("ffmpeg")
    assert "python -m sunting doctor --fix" in str(plain.value)
    monkeypatch.setattr(core.sys, "frozen", True, raising=False)
    with pytest.raises(core.ToolMissing) as packed:
        core.tool("ffmpeg")
    assert "python" not in str(packed.value) and str(tmp_path / "bin") in str(packed.value)
