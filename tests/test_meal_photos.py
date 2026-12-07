"""Meal photos, step 1 (07.12.2026, web 44; migration 040, mealphotos.py): a photo on a meal as a memory aid. POST /api/v1/food/photo
(multipart: the photo of at most 3000 px and its preview), GET /api/v1/food/photo (the full photo or the preview, inline), POST
/api/v1/food/photo/delete, the photos on Today's and the Food day's meals, and the nightly clean-up that deletes the full photo after 90
days and keeps the preview. The JPEGs are made up here byte by byte (no real photo); every food and number is invented."""
from datetime import datetime, timedelta

import pytest

from app import maintenance, mealphotos
from app.rules import BERLIN
from conftest import owner_sql
from test_api_door import door as client, signed_in
from test_api_door import door_on  # noqa: F401 - autouse: the door is on
from test_food_space import eat, food
from test_webtoday import day, no_targets  # noqa: F401 - no_targets: clean targets and usual meals


def seg(marker: int, payload: bytes) -> bytes:
    return bytes([0xFF, marker]) + (len(payload) + 2).to_bytes(2, "big") + payload


def jpeg(w: int = 3000, h: int = 2250, exif: bool = True) -> bytes:
    """A made-up JPEG: the blocks a reader needs (size in SOF0, a scan) and, with exif, an EXIF block with a GPS position, an XMP
    block, an IPTC block and a comment, as a phone's original photo has (the canvas on the phone leaves none of them)."""
    out = b"\xff\xd8" + seg(0xE0, b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00")
    if exif:
        out += seg(0xE1, b"Exif\x00\x00MM\x00*GPSLatitude 52.5200 N GPSLongitude 13.4050 E")
        out += seg(0xE1, b"http://ns.adobe.com/xap/1.0/\x00<x:xmpmeta>exif:GPSLatitude</x:xmpmeta>")
        out += seg(0xED, b"Photoshop 3.0\x00IPTC city")
        out += seg(0xFE, b"a comment")
    out += seg(0xDB, bytes(65))
    out += seg(0xC0, b"\x08" + h.to_bytes(2, "big") + w.to_bytes(2, "big") + b"\x03\x01\x22\x00\x02\x11\x01\x03\x11\x01")
    out += seg(0xC4, bytes(20))
    out += seg(0xDA, b"\x03\x01\x00\x02\x11\x03\x11\x00\x3f\x00") + b"\x12\x34\xff\x00\x56" * 40 + b"\xff\xd9"
    return out


FULL, SMALL = jpeg(), jpeg(400, 300)


@pytest.fixture(autouse=True)
def photo_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(mealphotos, "DIR", tmp_path / "photos")
    return tmp_path / "photos"


@pytest.fixture
def door():
    c, h, _ = signed_in()

    def add(d, meal, full=FULL, preview=SMALL, status=200, taken_at="", kind="image/jpeg", **extra):
        files = [("photo", ("meal.jpg", full, kind)), ("preview", ("meal-small.jpg", preview, kind))]
        r = c.post("/api/v1/food/photo", headers=h, files=files, data={"day": d.isoformat(), "meal": str(meal), "taken_at": taken_at, **extra})
        assert r.status_code == status, r.text
        return r.json()

    def get(path):
        return c.get("/api/v1" + path, headers=h)

    def post(path, **body):
        return c.post("/api/v1" + path, headers=h, json=body)

    class D:
        pass
    x = D()
    x.c, x.h, x.add, x.get, x.post = c, h, add, get, post
    return x


@pytest.fixture
def meals():
    """Yesterday with two meals (08:00, 13:00) and a drink; -> the day."""
    d = day() - timedelta(days=1)
    oats, soup, tea = food("Test oats", kcal=380), food("Test soup", kcal=50), food("Test tea", drink=True)
    eat(d, "08:00", oats, 60)
    eat(d, "13:00", soup, 300)
    eat(d, "13:05", tea, 250)
    return d


def files(folder) -> list:
    return sorted(p.name for p in folder.iterdir()) if folder.exists() else []


# ---- the JPEG check ----------------------------------------------------------------------------------------------------------

def test_clean_reads_the_size_and_cuts_out_exif_xmp_iptc_and_comments():
    w, h, kept = mealphotos.clean(FULL)
    assert (w, h) == (3000, 2250)
    for gone in (b"Exif", b"GPSLatitude", b"xap/1.0", b"Photoshop", b"a comment"):
        assert gone in FULL and gone not in kept
    assert kept.startswith(b"\xff\xd8\xff\xe0") and b"JFIF" in kept and kept.endswith(b"\xff\xd9")
    assert mealphotos.clean(kept) == (3000, 2250, kept)  # a clean JPEG stays as it is
    assert mealphotos.clean(jpeg(exif=False))[2] == jpeg(exif=False)


@pytest.mark.parametrize("data", [b"", b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff", FULL[:40], b"\xff\xd8" + seg(0xE0, b"JFIF") + b"\xff\xd9"])
def test_what_is_not_a_readable_jpeg_is_refused(data):
    with pytest.raises(mealphotos.BadPhoto):
        mealphotos.clean(data)


def test_a_scan_without_a_size_is_refused():
    no_sof = jpeg().replace(seg(0xC0, b"\x08" + (2250).to_bytes(2, "big") + (3000).to_bytes(2, "big") + b"\x03\x01\x22\x00\x02\x11\x01\x03\x11\x01"), b"")
    with pytest.raises(mealphotos.BadPhoto):
        mealphotos.clean(no_sof)


# ---- add, show, read, delete ---------------------------------------------------------------------------------------------------

def test_a_photo_is_added_to_a_meal_kept_without_its_exif_and_shown_on_both_days(door, meals, photo_dir):
    j = door.add(meals, 2, taken_at="2026-12-06T13:07:00+01:00")
    assert j["v"] == 1 and j["outcome"] == "changed" and j["head"] == "Photo added."
    p = j["photo"]
    assert p == {"id": p["id"], "taken_at": "2026-12-06T13:07:00+01:00", "width": 3000, "height": 2250, "bytes": p["bytes"], "full": True,
                 "kept_until": (meals + timedelta(days=90)).isoformat(), "removed_on": None}
    [row] = owner_sql("SELECT * FROM meal_photos")
    assert row["at"] == datetime(meals.year, meals.month, meals.day, 13, 0, tzinfo=BERLIN)  # the meal's first entry
    assert files(photo_dir) == sorted([row["file"], row["preview"]]) and row["file"] != row["preview"]
    kept = (photo_dir / row["file"]).read_bytes()
    assert b"GPS" not in kept and b"Exif" not in kept and p["bytes"] == len(kept) == row["bytes"] < len(FULL)
    assert b"GPS" not in (photo_dir / row["preview"]).read_bytes()

    f = door.get(f"/food/day?day={meals.isoformat()}").json()["food_day"]
    assert [m["photos"] for m in f["meals"]] == [[], [p], []] and f["day_photos"] == []  # Meal 1, Meal 2, the drinks
    t = door.get(f"/day?day={meals.isoformat()}").json()["day"]
    assert [(m["meal"], m["photos"]) for m in t["energy"]["meals"]] == [(1, []), (2, [p]), (0, [])]

    r = door.get(f"/food/photo?id={p['id']}")
    assert r.status_code == 200 and r.content == kept and r.headers["content-type"] == "image/jpeg"
    assert r.headers["content-disposition"] == f'inline; filename="meal-{meals.isoformat()}-{p["id"]}.jpg"'
    assert r.headers["cache-control"] == "no-store" and "x-session-expires" in r.headers
    small = door.get(f"/food/photo?id={p['id']}&size=preview")
    assert small.status_code == 200 and small.content == (photo_dir / row["preview"]).read_bytes()

    gone = door.post("/food/photo/delete", id=p["id"]).json()
    assert gone == {"v": 1, "outcome": "changed", "head": "Photo deleted."}
    assert owner_sql("SELECT id FROM meal_photos") == [] and files(photo_dir) == []
    assert door.post("/food/photo/delete", id=p["id"]).json()["outcome"] == "rejected"
    r = door.get(f"/food/photo?id={p['id']}")
    assert r.status_code == 404 and r.json()["error"] == "no_photo"


def test_a_meal_takes_four_photos_and_no_fifth(door, meals, photo_dir):
    for _ in range(4):
        assert door.add(meals, 1)["outcome"] == "changed"
    j = door.add(meals, 1)
    assert j == {"v": 1, "outcome": "rejected", "reason": "A meal has at most 4 photos. Delete one to add another."}
    assert door.add(meals, 2)["outcome"] == "changed"  # another meal has its own four
    assert len(files(photo_dir)) == 10
    f = door.get(f"/food/day?day={meals.isoformat()}").json()["food_day"]
    assert [len(m["photos"]) for m in f["meals"]] == [4, 1, 0]
    ids = [p["id"] for p in f["meals"][0]["photos"]]
    assert ids == sorted(ids)  # in the order they were added


def test_what_is_refused_and_why(door, meals, photo_dir):
    assert door.add(meals, 3)["reason"] == "That meal is not there any more."
    assert door.add(day() + timedelta(days=1), 1)["reason"] == "That day has not started yet."
    old = day() - timedelta(days=90)
    assert door.add(old, 1)["reason"] == "A photo is kept for 90 days, and this day is older than that."
    assert door.add(meals, 1, full=jpeg(3001, 2000), status=400)["message"] == "The photo is too large: at most 3000 pixels on its longest side."
    assert door.add(meals, 1, preview=jpeg(800, 600), status=400)["message"] == "The preview is too large."
    assert door.add(meals, 1, full=b"\x89PNG\r\n\x1a\n not a jpeg", status=400)["message"] == "A meal photo must be a JPEG."
    assert door.add(meals, 1, kind="image/png", status=400)["message"] == "A meal photo must be a JPEG."
    assert door.add(meals, 1, full=b"\xff\xd8\xff" + b"\x00" * (mealphotos.MAX_BYTES + 1), status=413)["error"] == "too_large"
    assert door.add(meals, 1, taken_at="2026-12-06T13:07:00", status=400)["message"] == "taken_at must have its offset (e.g. +01:00)."
    assert door.add(meals, 1, taken_at="yesterday", status=400)["error"] == "bad_request"
    assert door.add(meals, 0, status=400)["error"] == "bad_request"  # the drinks never take one
    r = door.c.post("/api/v1/food/photo", headers=door.h, files=[("photo", ("meal.jpg", FULL, "image/jpeg"))], data={"day": meals.isoformat(), "meal": "1"})
    assert r.status_code == 400 and r.json()["message"] == "Send one preview file."
    r = door.c.post("/api/v1/food/photo", headers=door.h, json={"day": meals.isoformat(), "meal": 1})
    assert r.status_code == 400 and "multipart" in r.json()["message"]
    r = door.c.post("/api/v1/food/photo", headers={**door.h, "Content-Length": "99999999", "Content-Type": "multipart/form-data; boundary=x"},
                    content=b"--x--")
    assert r.status_code == 413
    assert door.get("/food/photo?id=abc").status_code == 400 and door.get("/food/photo?id=1&size=huge").status_code == 400
    assert owner_sql("SELECT id FROM meal_photos") == [] and files(photo_dir) == []  # nothing kept, no file left behind


def test_a_failed_save_leaves_no_file(door, meals, photo_dir, monkeypatch):
    real = mealphotos._write
    calls = []

    def second_fails(data):
        calls.append(1)
        if len(calls) == 2:
            raise OSError("disk full")
        return real(data)
    monkeypatch.setattr(mealphotos, "_write", second_fails)
    r = door.c.post("/api/v1/food/photo", headers=door.h, files=[("photo", ("m.jpg", FULL, "image/jpeg")), ("preview", ("s.jpg", SMALL, "image/jpeg"))],
                    data={"day": meals.isoformat(), "meal": "1"})
    assert r.status_code == 500 and files(photo_dir) == [] and owner_sql("SELECT id FROM meal_photos") == []


def test_signed_out_and_outside_the_door_nothing_is_shown(door, meals):
    pid = door.add(meals, 1)["photo"]["id"]
    out = door.c.get(f"/api/v1/food/photo?id={pid}", headers={k: v for k, v in door.h.items() if k.lower() != "authorization"})
    assert out.status_code == 401 and out.json()["error"] == "signed_out"
    no_token = client(token=None).get(f"/api/v1/food/photo?id={pid}", headers=door.h)
    assert no_token.status_code == 404


# ---- where a photo is shown when meals change --------------------------------------------------------------------------------

def test_a_photo_follows_its_meal_when_renumbered_and_goes_to_the_day_when_its_meal_is_gone(door, meals):
    pid = door.add(meals, 2)["photo"]["id"]
    eat(meals, "05:00", food("Test toast", kcal=200), 40)  # an earlier meal: lunch becomes Meal 3
    f = door.get(f"/food/day?day={meals.isoformat()}").json()["food_day"]
    assert [[p["id"] for p in m["photos"]] for m in f["meals"]] == [[], [], [pid], []]
    owner_sql("DELETE FROM food_entries WHERE day = %s AND NOT is_drink", meals)
    f = door.get(f"/food/day?day={meals.isoformat()}").json()["food_day"]
    assert [p["id"] for p in f["day_photos"]] == [pid]
    assert door.add(meals, 1)["reason"] == "That meal is not there any more."


# ---- the nightly clean-up ------------------------------------------------------------------------------------------------------

def test_the_clean_up_deletes_the_full_photo_after_90_days_and_keeps_the_preview(door, meals, photo_dir):
    old = door.add(meals, 1)["photo"]["id"]
    young = door.add(meals, 2)["photo"]["id"]
    owner_sql("UPDATE meal_photos SET day = day - 88, at = at - interval '88 days' WHERE id = %s", old)
    assert maintenance.cleanup()["full_meal_photos"] == 0  # its day is 89 days ago: kept
    [row] = owner_sql("UPDATE meal_photos SET day = day - 1, at = at - interval '1 day' WHERE id = %s RETURNING file, preview, day", old)
    assert row["day"] == day() - timedelta(days=90)  # 90 days: deleted that night
    eat(row["day"], "08:00", food("Test bread", kcal=250), 50)
    assert maintenance.cleanup()["full_meal_photos"] == 1
    assert not (photo_dir / row["file"]).exists() and (photo_dir / row["preview"]).exists()
    assert maintenance.cleanup()["full_meal_photos"] == 0
    [r] = owner_sql("SELECT file, full_removed_at FROM meal_photos WHERE id = %s", old)
    assert r["file"] is None and r["full_removed_at"] is not None
    gone = door.get(f"/food/photo?id={old}")
    assert gone.status_code == 404 and gone.json() == {"v": 1, "error": "photo_removed",
                                                       "message": "The full photo was removed 90 days after its day; the small preview stays."}
    assert door.get(f"/food/photo?id={old}&size=preview").status_code == 200
    assert door.get(f"/food/photo?id={young}").status_code == 200  # a younger one stays whole
    d = row["day"].isoformat()
    f = door.get(f"/food/day?day={d}").json()["food_day"]
    [p] = f["meals"][0]["photos"]
    assert p["full"] is False and p["bytes"] is None and p["removed_on"] == day().isoformat()
    assert door.post("/food/photo/delete", id=old).json()["outcome"] == "changed"  # Delete still works
    assert not (photo_dir / row["preview"]).exists()


def test_a_file_that_cannot_be_deleted_is_tried_again_the_next_night(door, meals, photo_dir, monkeypatch):
    pid = door.add(meals, 1)["photo"]["id"]
    owner_sql("UPDATE meal_photos SET day = day - 100 WHERE id = %s", pid)
    monkeypatch.setattr(mealphotos, "_remove", lambda *names: False)
    assert maintenance.cleanup()["full_meal_photos"] == 0
    assert owner_sql("SELECT file IS NOT NULL AS kept FROM meal_photos")[0]["kept"]
    monkeypatch.undo()
    monkeypatch.setattr(mealphotos, "DIR", photo_dir)
    assert maintenance.cleanup()["full_meal_photos"] == 1


def test_no_path_from_outside_reaches_the_folder(photo_dir):
    photo_dir.mkdir()
    for bad in ("../x.jpg", "/etc/passwd", "a" * 30 + ".png", "", None, "short.jpg"):
        assert mealphotos._path(bad) is None
    assert mealphotos._path("A" * 32 + ".jpg") == photo_dir / ("A" * 32 + ".jpg")
