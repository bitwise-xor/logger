"""Typed water (core item 42, 03.12.2026): a line that is only water ("water", "a glass of water", "water 300 ml", "300 ml of
water", "water 0.5 l") is the water bar's save, read without the AI (logbook.log's no-AI path, as tape.py's body measurements).
Anything else in the line ("oats and a glass of water", "water with lemon") goes to the AI as before. The parser's prompt still
says "Water is never logged." (parser.md), so water inside a longer line stays uncounted for now: changing the prompt needs a
golden run against real past messages first (core item 42 in docs/CORE-IMPROVEMENTS.md).
The food is the water bar's own: the first one adds "Water" to the catalogue (food(), shared with webfood.water)."""
import re
from typing import Optional, Union

from .privateline import blank

MAX_ML = 3000  # more in one line goes to the AI (and its checks) as before
_NUM = r"\d{1,4}(?:[.,]\d+)?"
_LINE = re.compile(rf"""\s*(?:
      (?:(?:a|one|1)\s+)?(?:glass\s+of\s+)?water(?:\s+(?P<a1>{_NUM})\s*(?P<u1>ml|l)\b)?
    | (?P<a2>{_NUM})\s*(?P<u2>ml|l)\s+(?:of\s+)?water
    )\s*[.!]?\s*""", re.I | re.X)


def amount(text: str) -> Optional[int]:
    """The ml of a line that is only water (a glass when it gives none), or None."""
    m = _LINE.fullmatch(text or "")
    if not m:
        return None
    num, unit = (m["a1"], m["u1"]) if m["a1"] else (m["a2"], m["u2"])
    if num is None:
        from .todaypage import WATER_GLASS  # here: todaypage imports most of the app
        return WATER_GLASS
    ml = round(float(num.replace(",", ".")) * (1000 if unit.lower() == "l" else 1))
    return ml if 0 < ml <= MAX_ML else None


def food(cur, channel: str) -> Union[dict, str]:
    """The catalogue's Water ({"id": ...}), added on its first use; a str says why it cannot be used."""
    f = cur.execute("SELECT id, active, basis FROM foods WHERE lower(name) = 'water'").fetchone()
    if f and not f["active"]:
        return "Water is retired in your catalogue: bring it back on the Food page first."
    if f and f["basis"] != "ml":
        return "Water in your catalogue is measured in g: change it to ml on the Food page first."
    if not f:
        f = cur.execute("""INSERT INTO foods (name, basis, kcal, protein, fat, sat_fat, carbs, fibre, sugar_total, sugar_added,
                                              sodium_mg, caffeine_mg, source, source_note, is_drink, created_by)
                           VALUES ('Water', 'ml', 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 'database', 'plain water, added by the water bar',
                                   true, 'user') RETURNING id""").fetchone()
        from . import logbook  # here: logbook imports this module
        logbook._audit(cur, "web_change", "changed", {"what": "water added to the catalogue", "ids": [f["id"]]}, channel)
    return f


def item(food_id: int, ml: int) -> dict:
    """The parser's food item for water drunk now."""
    return {"food": f"N{food_id}", "food_en": "Water", "amount": ml, "unit": "ml", "grams_per_unit": None,
            "cooked": False, "drink": True, "when": None, "note": None}


def read(cur, text: str, channel: str) -> Optional[dict]:
    """The parser's answer for a line that is only water, or None to let the AI read it (also when the catalogue's Water
    cannot be used: retired, or measured in g)."""
    ml = amount(text)
    if ml is None:
        return None
    f = food(cur, channel)
    return None if isinstance(f, str) else blank(food=[item(f["id"], ml)])
