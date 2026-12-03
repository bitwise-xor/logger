"""Short certain lines read without the AI (review items B1 and B2, 03.12.2026). A line made only of parts the logger can
read for certain becomes the parser's answer at once (logbook.log's no-AI path, as tape.py and waterline.py):

- a catalogue food by its exact name (or one of its words) with an amount in its own unit: "Oats 60 g", "60 g oats",
  "Skyr 150g". This is also what a food picked from the logging box's suggestions puts in the box (front: suggest.picked).
- a health value by a type's name or word: "weight 80.2", "sugar 98", "bp 128/82", "mood 4 energy 3", "mood 4/5".
- a habit or other event by its name or word, with or without a time: "yoga", "meds", "woke up 6:30", "bed at 23:15".

Several parts may share a line, split by commas, semicolons or new lines ("Oats 60 g, Milk 200 ml"); measures may also follow
one another without a comma ("mood 4 energy 3"). If any part is not certain (an unknown word, a food without an amount, a unit
that is not the food's own, a bare number, a date, "was", ...), the whole line goes to the AI as before: nothing is guessed.
The usual checks still run when it is saved (ranges, a weight jump, a second BP, already logged today) and ask as before.
The answer carries quick=True: record.read then never asks the AI for a second read."""
import re
from typing import Optional

from .privateline import blank
from .v1_food import _norm, _resolve_type, _types

MAX_AMOUNT = 5000  # as the Again chip (webfood.again)
MAX_PARTS = 12
_NUM = r"\d{1,4}(?:[.,]\d+)?"
_SPLIT = re.compile(r"\s*(?:[;\n]|(?<!\d),|,(?!\d))\s*")  # a comma between two digits is a decimal one ("80,2")
# a food: "<name> <amount> <unit>" or "<amount> <unit> [of] <name>"; the unit must be the food's own (g or ml)
_FOOD_AFTER = re.compile(rf"(?P<name>.*?[^\d\s].*?)\s+(?P<a>{_NUM})\s*(?P<u>g|ml)\.?", re.I)
_FOOD_BEFORE = re.compile(rf"(?P<a>{_NUM})\s*(?P<u>g|ml)\s+(?:of\s+)?(?P<name>.*?[^\d\s].*?)\.?", re.I)
# a measure: "<words> <number>[/<number>] [unit]"; several may follow one another
_MEASURE = re.compile(rf"(?P<w>[a-zäöüß]+(?:[ _-][a-zäöüß]+)*?)\s*:?\s*(?P<v>{_NUM})(?:\s*/\s*(?P<v2>{_NUM}))?"
                      r"(?:\s*(?:kg|cm|mg/dl|mmhg)\b)?(?![\w/.,:])", re.I)
_GAP = re.compile(r"\s*")
# an event: "<words> [at] [hh:mm]"
_NOT_A_TIME = {"slept", "sleep"}  # words of bed whose "hh:mm" may be a length of sleep
_EVENT = re.compile(r"(?P<w>[a-zäöüß]+(?:[ _-][a-zäöüß0-9]+)*?)(?:\s+(?:at\s+)?(?P<h>\d{1,2}):(?P<m>\d{2}))?\.?", re.I)


def _num(s: str) -> float:
    return float(s.replace(",", "."))


def _food(cur, part: str) -> Optional[dict]:
    m = _FOOD_AFTER.fullmatch(part) or _FOOD_BEFORE.fullmatch(part)
    if not m:
        return None
    name, a, unit = _norm(m["name"]), _num(m["a"]), m["u"].lower()
    if not 0 < a <= MAX_AMOUNT:
        return None
    # compared as _norm does: lower case, spaces, "_" and "-" as one space
    rows = cur.execute("""SELECT id, name, basis, is_drink FROM foods
                          WHERE active AND (regexp_replace(lower(btrim(name)), '[[:space:]_-]+', ' ', 'g') = %(n)s
                                OR %(n)s = ANY(SELECT regexp_replace(lower(btrim(x)), '[[:space:]_-]+', ' ', 'g')
                                               FROM unnest(aliases) x))""",
                       {"n": name}).fetchall()
    rows = [r for r in rows if _norm(r["name"]) == name] or rows  # a food's name wins over another food's word
    if len(rows) != 1 or rows[0]["basis"] != unit:
        return None
    f = rows[0]
    return {"food": f"N{f['id']}", "food_en": f["name"], "amount": a, "unit": f["basis"], "grams_per_unit": None,
            "cooked": False, "drink": f["is_drink"], "when": None, "note": None}


def _measures(idx: dict, part: str) -> Optional[list[dict]]:
    pos, out = 0, []
    while True:
        pos = _GAP.match(part, pos).end()
        if pos >= len(part):
            return out or None
        m = _MEASURE.match(part, pos)
        if not m:
            return None
        t, _ = _resolve_type(idx, m["w"])
        if not t or not t["active"] or t["kind"] != "measurement":
            return None
        v, v2 = _num(m["v"]), (_num(m["v2"]) if m["v2"] else None)
        if t["name"] in ("mood", "energy") and v2 == 5:
            v2 = None  # "mood 4/5" = 4
        if (t["name"] == "bp") != (v2 is not None):
            return None  # bp needs two values, everything else one
        out.append({"type": t["name"], "value": round(v, 1) if t.get("body_measure") else v, "value2": v2, "period": None,
                    "session": None, "when": None})
        pos = m.end()


def _event(idx: dict, part: str) -> Optional[dict]:
    m = _EVENT.fullmatch(part)
    if not m:
        return None
    t, session = _resolve_type(idx, m["w"])
    if not t or not t["active"] or t["kind"] != "event":
        return None
    when = None
    if m["h"] and _norm(m["w"]) in _NOT_A_TIME:
        return None  # "slept 7:30" may be how long: the AI reads it
    if m["h"]:
        hh, mm = int(m["h"]), int(m["m"])
        if hh > 23 or mm > 59:
            return None
        when = f"{hh:02d}:{mm:02d}"
    return {"type": t["name"], "value": None, "value2": None, "period": None, "session": session, "when": when}


def read(cur, text: str) -> Optional[dict]:
    """The parser's answer for a line the logger can read for certain, or None to let the AI read it."""
    parts = [p for p in _SPLIT.split((text or "").strip()) if p]
    if not parts or len(parts) > MAX_PARTS:
        return None
    _, idx = _types(cur)
    food, health = [], []
    for part in parts:
        if (f := _food(cur, part)) is not None:
            food.append(f)
        elif (ms := _measures(idx, part)) is not None:
            health += ms
        elif (e := _event(idx, part)) is not None:
            health.append(e)
        else:
            return None
    return blank(food=food, health=health, quick=True)
