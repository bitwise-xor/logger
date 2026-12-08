"""Meal photos, step 1: a photo on a meal as a memory aid (07.12.2026, web 44; migration 040). Up to 4 photos per meal.

The phone makes the photo before it is sent (front/src/lib/photos.ts): the longest side at most 3000 px, JPEG, drawn through a canvas,
so the location and every other EXIF field stay on the phone; and a preview of about 400 px. The time the photo was taken comes as a
field. Here both are checked again (JPEG, size in bytes and pixels) and any EXIF, XMP or IPTC block left in them is cut out
(clean), then they are kept as files in DIR under random names; the table keeps the names, the sizes and the times.

As a meal's note (mealnotes.py), a photo is anchored to a time, `at` (the time of the meal's first entry when it was added), and
belongs to the meal of the day's food entry nearest to `at` (drinks left out, ties: the earlier entry); a day with no such entry left
shows it as a photo on the day. Meals that merge show all their photos (the limit of 4 is checked when one is added).

The full photo is kept for KEEP_DAYS days after its day: the nightly clean-up (maintenance.py, cleanup below) deletes its file and
keeps the preview for ever. Nothing here goes to the MCP connector, the Google Sheet or the AI."""
import logging
import os
import pathlib
import re
import secrets
from datetime import date, datetime, timedelta
from typing import Optional

from . import mealnotes
from .config import PHOTOS_DIR
from .db import connect

log = logging.getLogger("logger.mealphotos")

DIR = pathlib.Path(PHOTOS_DIR)  # the folder mounted into the core (compose.yaml); the tests set their own
MAX_PER_MEAL = 4
KEEP_DAYS = 90
MAX_BYTES = 8 * 1024 * 1024  # the full photo (as labelread.MAX_BYTES); 3000 px at JPEG 0.88 is about 1 to 2 MB
MAX_SIDE = 3000  # the full photo's longest side, as the phone makes it
MAX_PREVIEW_BYTES = 256 * 1024  # the preview is about 30 KB
MAX_PREVIEW_SIDE = 600  # the phone makes about 400 px
NAME = re.compile(r"[A-Za-z0-9_-]{20,64}\.jpg")
_SIZES = ("full", "preview")


class BadPhoto(ValueError):
    """A photo this module does not keep: the reason in plain words."""


# ---- the JPEG check ----------------------------------------------------------------------------------------------------------

# Start-of-frame markers (they carry the size): C0 to CF but C4 (Huffman tables), C8 (reserved) and CC (arithmetic coding).
_SOF = {m for m in range(0xC0, 0xD0) if m not in (0xC4, 0xC8, 0xCC)}
# Blocks cut out: APP1 (EXIF with its GPS position, and XMP), APP13 (IPTC) and comments. A canvas's JPEG has none of them.
_DROPPED = {0xE1, 0xED, 0xFE}


def clean(data: bytes) -> tuple[int, int, bytes]:
    """-> (width, height, the JPEG without EXIF, XMP, IPTC and comments). BadPhoto when it is not a JPEG this can read."""
    if len(data) < 4 or data[:3] != b"\xff\xd8\xff":
        raise BadPhoto("A meal photo must be a JPEG.")
    out = bytearray(b"\xff\xd8")
    i, size = 2, None
    while True:
        if i + 4 > len(data) or data[i] != 0xFF:
            raise BadPhoto("The photo could not be read.")
        marker = data[i + 1]
        if marker == 0xFF:  # a fill byte before a marker
            i += 1
            continue
        if marker == 0x01 or 0xD0 <= marker <= 0xD7:  # markers without a length
            out += data[i:i + 2]
            i += 2
            continue
        if marker == 0xD9:  # the end before any image data
            raise BadPhoto("The photo could not be read.")
        n = int.from_bytes(data[i + 2:i + 4], "big")
        end = i + 2 + n
        if n < 2 or end > len(data):
            raise BadPhoto("The photo could not be read.")
        if marker in _SOF and size is None:
            if n < 7:
                raise BadPhoto("The photo could not be read.")
            size = (int.from_bytes(data[i + 7:i + 9], "big"), int.from_bytes(data[i + 5:i + 7], "big"))
        if marker == 0xDA:  # start of scan: the image data and everything after it as they are
            if not size or not size[0] or not size[1]:
                raise BadPhoto("The photo could not be read.")
            out += data[i:]
            return size[0], size[1], bytes(out)
        if marker not in _DROPPED:
            out += data[i:end]
        i = end


def checked(full: bytes, preview: bytes) -> dict:
    """The two JPEGs as kept: {full, preview (bytes, cleaned), width, height}. BadPhoto says what is wrong."""
    if not full:
        raise BadPhoto("No photo came with the request.")
    if len(full) > MAX_BYTES:
        raise BadPhoto(f"The photo is too large: at most {MAX_BYTES // (1024 * 1024)} MB.")
    if not preview:
        raise BadPhoto("No preview came with the photo.")
    if len(preview) > MAX_PREVIEW_BYTES:
        raise BadPhoto("The preview is too large.")
    w, h, full = clean(full)
    if max(w, h) > MAX_SIDE:
        raise BadPhoto(f"The photo is too large: at most {MAX_SIDE} pixels on its longest side.")
    pw, ph, preview = clean(preview)
    if max(pw, ph) > MAX_PREVIEW_SIDE:
        raise BadPhoto("The preview is too large.")
    return {"full": full, "preview": preview, "width": w, "height": h}


# ---- the files ---------------------------------------------------------------------------------------------------------------

def _path(name: Optional[str]) -> Optional[pathlib.Path]:
    """The file of a stored name; None for anything that is not one of this module's names (no path ever comes from outside)."""
    return DIR / name if name and NAME.fullmatch(name) else None


def _write(data: bytes) -> str:
    """A new file with a random name, written whole or not at all (a temporary name, then renamed). -> its name."""
    DIR.mkdir(parents=True, exist_ok=True)
    name = secrets.token_urlsafe(24) + ".jpg"
    tmp = DIR / f".{name}.part"
    try:
        with open(tmp, "xb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, DIR / name)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    return name


def _remove(*names: Optional[str]) -> bool:
    """Delete these files; one already gone is fine, one that cannot be deleted goes to the log (its name only). -> all gone."""
    ok = True
    for name in names:
        p = _path(name)
        if p is None:
            continue
        try:
            p.unlink(missing_ok=True)
        except OSError as e:
            ok = False
            log.error("a meal photo file could not be deleted (%s): %s", name, type(e).__name__)
    return ok


def read(photo_id: int, size: str) -> tuple[dict, bytes]:
    """(the row, the bytes of its full photo or preview). LookupError("gone"): no such photo or its file is missing;
    LookupError("removed"): the full photo was removed after KEEP_DAYS days (the preview stays)."""
    if size not in _SIZES:
        raise ValueError(size)
    with connect() as c:
        row = c.execute("SELECT id, day, file, preview FROM meal_photos WHERE id = %s", (photo_id,)).fetchone()
    if not row:
        raise LookupError("gone")
    if size == "full" and row["file"] is None:
        raise LookupError("removed")
    p = _path(row["file"] if size == "full" else row["preview"])
    try:
        return row, p.read_bytes() if p else b""
    except FileNotFoundError:
        log.error("a meal photo's file is missing (photo %s, %s)", photo_id, size)
        raise LookupError("gone") from None


# ---- where each photo is shown -----------------------------------------------------------------------------------------------

COLUMNS = "id, day, at, file, preview, bytes, preview_bytes, width, height, taken_at, created_at, full_removed_at"


def of_days(cur, days: list) -> dict:
    """day -> {meal number (None: the day, no meal left) -> [photos, in the order they were added]}, for every day asked that has one."""
    if not days:
        return {}
    cur.execute(f"SELECT {COLUMNS} FROM meal_photos WHERE day = ANY(%s) ORDER BY created_at, id", (list(days),))
    photos: dict = {}
    for r in cur.fetchall():
        photos.setdefault(r["day"], []).append(r)
    rows = mealnotes.entries(cur, list(photos))
    out: dict = {}
    for d, ps in photos.items():
        where = out.setdefault(d, {})
        for p in ps:
            where.setdefault(mealnotes.meal_of(p["at"], rows.get(d, [])), []).append(p)
    return out


def shown(cur, day: date) -> dict:
    """The photos of one day: meal number -> [photos]; None -> the photos on the day (their meals are gone)."""
    return of_days(cur, [day]).get(day, {})


def kept_until(day: date) -> date:
    """The day the nightly clean-up deletes the full photo of a meal of `day` (the preview stays)."""
    return day + timedelta(days=KEEP_DAYS)


# ---- add, delete, clean up ---------------------------------------------------------------------------------------------------

def _rejected(reason: str) -> dict:
    return {"outcome": "rejected", "reason": reason}


def add(day: date, meal: int, full: bytes, preview: bytes, taken_at: Optional[datetime], today: date) -> dict:
    """A photo on meal `meal` (1, 2, …) of `day`. -> {"outcome": "changed", "head", "photo": the row} or rejected with the reason.
    BadPhoto when the photo or its preview is not one this keeps."""
    if day > today:
        return _rejected("That day has not started yet.")
    if kept_until(day) <= today:
        return _rejected(f"A photo is kept for {KEEP_DAYS} days, and this day is older than that.")
    got = checked(full, preview)
    names: list = []
    try:
        with connect() as conn, conn.cursor() as cur:
            cur.execute("SELECT pg_advisory_xact_lock(hashtext('meal_photos'), %s)", (day.toordinal(),))
            rows = mealnotes.entries(cur, [day]).get(day, [])
            first = [e for e in rows if e["meal"] == meal]
            if meal < 1 or not first:
                return _rejected("That meal is not there any more.")
            if len(shown(cur, day).get(meal, [])) >= MAX_PER_MEAL:
                return _rejected(f"A meal has at most {MAX_PER_MEAL} photos. Delete one to add another.")
            names.append(_write(got["full"]))
            names.append(_write(got["preview"]))
            cur.execute(f"""INSERT INTO meal_photos (day, at, file, preview, bytes, preview_bytes, width, height, taken_at)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING {COLUMNS}""",
                        (day, first[0]["eaten_at"], names[0], names[1], len(got["full"]), len(got["preview"]), got["width"],
                         got["height"], taken_at))
            row = cur.fetchone()
    except BaseException:
        _remove(*names)
        raise
    return {"outcome": "changed", "head": "Photo added.", "photo": row}


def delete(photo_id: int) -> dict:
    """Delete a photo, its row and both files (no Undo: the page asks first)."""
    with connect() as c:
        row = c.execute("DELETE FROM meal_photos WHERE id = %s RETURNING file, preview", (photo_id,)).fetchone()
    if not row:
        return _rejected("That photo is not there any more.")
    _remove(row["file"], row["preview"])
    return {"outcome": "changed", "head": "Photo deleted."}


def cleanup(conn) -> int:
    """The nightly part (maintenance.cleanup): the full photos of days KEEP_DAYS old or older are deleted, their previews stay.
    A file is deleted before its row says so, so a failure in between leaves a row that the next night tries again. -> how many."""
    rows = conn.execute("""SELECT id, file FROM meal_photos WHERE file IS NOT NULL AND day <= log_day(now()) - %s
                           ORDER BY id""", (KEEP_DAYS,)).fetchall()
    done = 0
    for r in rows:
        if _remove(r["file"]):
            conn.execute("UPDATE meal_photos SET file = NULL, full_removed_at = now() WHERE id = %s", (r["id"],))
            done += 1
    return done
