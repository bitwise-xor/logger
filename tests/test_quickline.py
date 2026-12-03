"""Short certain lines read without the AI (quickline.py, review items B1 and B2): a food picked from the suggestions
("Oats 60 g"), a health value ("weight 80.2", "bp 128/82"), a habit ("yoga", "woke up 6:30"). Anything uncertain goes to the AI."""
import contextlib

import pytest

from app import logbook, quickline
from app.db import connect
from conftest import owner_sql
from test_log import fake  # noqa: F401 - fixture reused
from test_web import n


@pytest.fixture
def foods():
    ids = {}
    for name, basis, drink, words in [("Oats", "g", False, []), ("Milk 1.5%", "ml", True, []),
                                      ("Greek-Yogurt", "g", False, ["skyr"]), ("Old bread", "g", False, [])]:
        ids[name] = owner_sql("""INSERT INTO foods (name, basis, kcal, protein, fat, carbs, source, is_drink, aliases)
                                 VALUES (%s, %s, 100, 5, 2, 10, 'label', %s, %s) RETURNING id""", name, basis, drink, words)[0]["id"]
    owner_sql("UPDATE foods SET active = false WHERE name = 'Old bread'")
    return ids


def read(text):
    with connect() as c, c.cursor() as cur:
        return quickline.read(cur, text)


def food_of(pred):
    return [(f["food_en"], f["amount"], f["unit"], f["drink"]) for f in pred["food"]]


def health_of(pred):
    return [(h["type"], h["value"], h["value2"], h["when"]) for h in pred["health"]]


@pytest.mark.parametrize("text,want", [
    ("Oats 60 g", [("Oats", 60, "g", False)]),  # what a picked suggestion puts in the box
    ("oats 60g", [("Oats", 60, "g", False)]),
    ("60 g oats", [("Oats", 60, "g", False)]),
    ("60 g of Oats", [("Oats", 60, "g", False)]),
    ("Oats 42,5 g", [("Oats", 42.5, "g", False)]),
    ("Milk 1.5% 200 ml", [("Milk 1.5%", 200, "ml", True)]),
    ("greek yogurt 150 g", [("Greek-Yogurt", 150, "g", False)]),  # spaces, "_" and "-" alike, as everywhere
    ("skyr 150 g", [("Greek-Yogurt", 150, "g", False)]),  # one of the food's words
    ("Oats 60 g, Milk 1.5% 200 ml", [("Oats", 60, "g", False), ("Milk 1.5%", 200, "ml", True)]),
    ("Oats 60 g\nskyr 100 g", [("Oats", 60, "g", False), ("Greek-Yogurt", 100, "g", False)]),
])
def test_a_known_food_with_its_amount(foods, text, want):
    pred = read(text)
    assert pred["quick"] and food_of(pred) == want and pred["health"] == []


@pytest.mark.parametrize("text,want", [
    ("weight 80.2", [("weight", 80.2, None, None)]),
    ("Weight: 80,2 kg", [("weight", 80.2, None, None)]),
    ("gewicht 80.2", [("weight", 80.2, None, None)]),
    ("sugar 98", [("blood_sugar", 98, None, None)]),
    ("blood pressure 128/82", [("bp", 128, 82, None)]),
    ("bp 128 / 82 mmHg", [("bp", 128, 82, None)]),
    ("mood 4 energy 3", [("mood", 4, None, None), ("energy", 3, None, None)]),
    ("mood 4/5, energy 3", [("mood", 4, None, None), ("energy", 3, None, None)]),
    ("weight 80.2, bp 128/82", [("weight", 80.2, None, None), ("bp", 128, 82, None)]),
    ("yoga", [("yoga", None, None, None)]),
    ("Meds.", [("meds", None, None, None)]),
    ("woke 6:30", [("wake", None, None, "06:30")]),
    ("wake up at 6:30", [("wake", None, None, "06:30")]),
    ("up at 06:05", [("wake", None, None, "06:05")]),
    ("bed 23:15", [("bed", None, None, "23:15")]),
    ("yoga, meds", [("yoga", None, None, None), ("meds", None, None, None)]),
])
def test_a_health_value_or_a_habit(text, want):
    pred = read(text)
    assert pred["quick"] and health_of(pred) == want and pred["food"] == []


def test_food_and_health_in_one_line(foods):
    pred = read("weight 80.2, Oats 60 g, meds")
    assert food_of(pred) == [("Oats", 60, "g", False)]
    assert health_of(pred) == [("weight", 80.2, None, None), ("meds", None, None, None)]


@pytest.mark.parametrize("text", [
    "", "80.2",  # a bare number: the AI's rule (a weight between 30 and 300)
    "Oats", "Oats 2 tbsp", "Oats 60 ml", "Oats 60 g with honey", "oats and milk", "Old bread 50 g",  # no amount, not its unit, more
    "Oatmeal 60 g", "Oats 0 g", "Oats 6000 g", "Oats 60 g yesterday",
    "weight was 80.2", "weight 80.2 yesterday", "weight 80.2 at 07:00", "bp 128", "weight 80/82", "sugar 98 after lunch",
    "mood good", "woke up 6:30",  # "woke up" is not one of wake's words (woke, wake up, up are): the AI reads it
    "woke at 25:00", "slept 7:30", "slept 23:30", "yoga 30 min", "did yoga", "gym and yoga",
    "weight 80.2, had a great day", "bought milk", "?weight", "delete the oats", "private: weight 80",
    "Weight 80.2 kg 81",
])
def test_anything_uncertain_goes_to_the_ai(foods, text):
    assert read(text) is None


def test_a_picked_food_is_saved_without_the_ai(fake, foods):
    out = logbook.log("Oats 60 g", "q1")
    assert out["outcome"] == "saved" and fake.calls == []
    rows = owner_sql("SELECT food_id, amount FROM food_entries")
    assert [(r["food_id"], float(r["amount"])) for r in rows] == [(foods["Oats"], 60)]
    assert owner_sql("SELECT content FROM raw_inbox ORDER BY id")[0]["content"] == "Oats 60 g"  # the words as typed
    assert n("SELECT count(*) AS n FROM thoughts") == 0


def test_health_values_are_saved_without_the_ai(fake):
    assert logbook.log("weight 80.2, bp 128/82", "q2")["outcome"] == "saved" and fake.calls == []
    rows = owner_sql("""SELECT t.name, m.value1, m.value2 FROM measurements m JOIN log_types t ON t.id = m.type_id
                        ORDER BY t.name""")
    assert [(r["name"], float(r["value1"]), r["value2"] and float(r["value2"])) for r in rows] == [("bp", 128, 82), ("weight", 80.2, None)]
    assert logbook.log("yoga", "q3")["outcome"] == "saved" and fake.calls == []
    assert n("SELECT count(*) AS n FROM events e JOIN log_types t ON t.id = e.type_id WHERE t.name = 'yoga'") == 1


def test_the_usual_checks_still_ask_and_still_without_the_ai(fake):
    out = logbook.log("bp 300/82", "q4")  # above the type's range
    assert out["outcome"] != "saved" and fake.calls == []
    assert n("SELECT count(*) AS n FROM measurements") == 0
    logbook.log("weight 80.2", "q5")
    again = logbook.log("weight 80.2", "q6")  # the same words within 30 minutes
    assert again["outcome"] == "needs_confirmation" and fake.calls == []


def test_an_uncertain_line_still_goes_to_the_ai(fake, foods):
    with contextlib.suppress(Exception):  # the fake AI has no answer for it: the words stay kept
        logbook.log("Oats 60 g with honey", "q7")
    assert fake.calls and fake.calls[0][0] == "Oats 60 g with honey"
