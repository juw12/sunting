"""A camera card in the computer is found by the folder that holds its video.

A Sony a6400 writes video to PRIVATE/M4ROOT/CLIP. The folder a person looks in first, DCIM/100MSDCF, holds the
photos, and until 0.11.2 that folder was the example the start page and the README gave.
"""

import http.client
import json
import os
import shutil
import threading
import time
from pathlib import Path

from sunting import core, ingest, server


def sony_card(root: Path, clips: int = 2, when: float | None = None) -> Path:
    folder = root / "PRIVATE" / "M4ROOT" / "CLIP"
    folder.mkdir(parents=True)
    for number in range(1, clips + 1):
        clip = folder / f"C{number:04d}.MP4"
        clip.write_bytes(b"not a real clip")
        (folder / f"C{number:04d}M01.XML").write_text("<NonRealTimeMeta/>", encoding="utf-8")
        if when:
            os.utime(clip, (when, when))
    photos = root / "DCIM" / "100MSDCF"
    photos.mkdir(parents=True)
    (photos / "DSC00001.JPG").write_bytes(b"a photo")
    return folder


def test_an_a6400_card_is_found_by_its_video_folder_and_not_by_its_photos(tmp_path):
    folder = sony_card(tmp_path / "card")
    found = ingest.find_cards([tmp_path / "card"])
    assert [(card["path"], card["clips"], card["kind"]) for card in found] == [(str(folder), 2, "Sony XAVC S")]
    assert ingest.scan(found[0]["path"]) == sorted(folder.glob("*.MP4"))  # the folder offered is one the editor can read


def test_other_cameras_are_found_under_dcim_and_the_newest_card_comes_first(tmp_path):
    old = sony_card(tmp_path / "old", clips=1, when=1_700_000_000)
    phone = tmp_path / "phone" / "DCIM"
    (phone / "100APPLE").mkdir(parents=True)
    (phone / "100APPLE" / "IMG_0001.MOV").write_bytes(b"x")
    (phone / "100APPLE" / "IMG_0002.HEIC").write_bytes(b"x")
    (phone / "100APPLE" / "._IMG_0001.MOV").write_bytes(b"x")  # what a Mac leaves on a card
    plain = tmp_path / "plain" / "MP_ROOT"  # Sony's plain MP4 setting: one folder deep as well
    (plain / "100ANV01").mkdir(parents=True)
    (plain / "100ANV01" / "MAH00001.MP4").write_bytes(b"x")
    os.utime(plain / "100ANV01" / "MAH00001.MP4", (1_600_000_000, 1_600_000_000))
    found = ingest.find_cards([tmp_path / "plain", tmp_path / "old", tmp_path / "phone"])
    assert [(card["path"], card["clips"]) for card in found] == [(str(phone), 1), (str(old), 1), (str(plain), 1)]
    assert found[1]["newest"].startswith("2023-11-1")


def test_no_card_a_card_without_video_and_a_drive_that_is_gone_are_no_cards(tmp_path):
    photos_only = tmp_path / "photos" / "DCIM" / "100MSDCF"
    photos_only.mkdir(parents=True)
    (photos_only / "DSC00001.JPG").write_bytes(b"a photo")
    (tmp_path / "empty" / "PRIVATE" / "M4ROOT" / "CLIP").mkdir(parents=True)
    assert ingest.find_cards([tmp_path / "photos", tmp_path / "empty", tmp_path / "gone", tmp_path]) == []


def test_the_page_can_ask_which_cards_are_in_the_computer(tmp_path, monkeypatch):
    folder = sony_card(tmp_path / "card", clips=3)
    monkeypatch.setenv("SUNTING_CARD_ROOTS", os.pathsep.join([str(tmp_path / "card"), str(tmp_path / "gone")]))
    assert ingest.card_roots() == [tmp_path / "card", tmp_path / "gone"]
    web = server.make_server(0)
    threading.Thread(target=web.serve_forever, daemon=True).start()
    try:
        port = web.server_address[1]
        link = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
        link.request("GET", "/api/cards", headers={"X-Sunting-Token": server.TOKEN})
        reply = link.getresponse()
        cards = json.loads(reply.read())["cards"]
        link.close()
        refused = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
        refused.request("GET", "/api/cards")
        without_token = refused.getresponse().status
        refused.close()
    finally:
        web.shutdown()
        web.server_close()
    assert reply.status == 200 and [(card["path"], card["clips"]) for card in cards] == [(str(folder), 3)]
    assert without_token in (401, 403)  # like every other question: not without the page's token
    monkeypatch.setenv("SUNTING_CARD_ROOTS", "")
    assert ingest.find_cards() == []  # an empty list of places means: do not look at this computer's drives


def test_a_card_read_with_the_name_left_empty_is_named_by_the_day_of_its_newest_clip(tmp_path):
    # Until 0.11.3 the project took the folder's name, and on every a6400 card that is "CLIP".
    folder = sony_card(tmp_path / "card", clips=2, when=1_700_000_000)
    os.utime(folder / "C0002.MP4", (1_700_600_000, 1_700_600_000))  # a week later: the newest clip names it
    day = time.strftime("%Y-%m-%d", time.localtime(1_700_600_000))
    assert ingest.default_name(folder) == f"Card {day}"
    assert ingest.default_name(str(folder) + os.sep) == f"Card {day}"
    first = ingest.new_project(ingest.default_name(folder), str(folder))
    try:
        assert (first["name"], first["id"]) == (f"Card {day}", f"card-{day}")
        assert ingest.default_name(folder) == f"Card {day} (2)"  # the same card read again is told apart in the list
    finally:
        shutil.rmtree(core.project_dir(first["id"]))
    assert ingest.default_name(folder) == f"Card {day}"


def test_only_a_camera_s_own_folder_names_are_replaced(tmp_path):
    for camera_folder in ("STREAM", "100ANV01", "100APPLE", "101_PANA", "DCIM", "clip"):
        made = tmp_path / "card" / camera_folder
        made.mkdir(parents=True)
        (made / "A001.MP4").write_bytes(b"x")
        assert ingest.default_name(made).startswith("Card 20"), camera_folder
    for own_folder in ("Day 12", "clips", "Bali 2026", "100 days"):
        made = tmp_path / own_folder
        made.mkdir()
        assert ingest.default_name(made) == own_folder
    assert ingest.default_name(tmp_path / "gone" / "CLIP") == "Card"  # no clip to take a day from
