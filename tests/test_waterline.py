"""Typed water (core item 42, 03.12.2026): a line that is only water is the water bar's save, without the AI. The parser's
prompt says "Water is never logged.", so before this a typed glass of water became an unsorted thought to review."""
import pytest

from app import logbook, waterline
from app.db import connect
from conftest import owner_sql
from test_log import fake  # noqa: F401 - fixture reused
from test_web import n


@pytest.mark.parametrize("text,ml", [
    ("water", 250), ("Water.", 250), (" water ", 250), ("glass of water", 250), ("a glass of water", 250), ("A water", 250),
    ("water 300 ml", 300), ("Water 300ml", 300), ("300 ml water", 300), ("300ml of water", 300), ("water 0.5 l", 500),
    ("water 0,5 l", 500), ("1 l water", 1000), ("a glass of water 200 ml", 200),
])
def test_a_line_that_is_only_water(text, ml):
    assert waterline.amount(text) == ml


@pytest.mark.parametrize("text", [
    "water with lemon", "oats and a glass of water", "a glass of water and 60 g oats", "watermelon 200 g", "sparkling water",
    "water 5 l", "water 300 g", "2 glasses of water", "no water today", "water 0 ml", "water at 10:00", "water\nweight 82",
    "", "Wasser",
])
def test_anything_else_goes_to_the_ai(text):
    assert waterline.amount(text) is None


def test_typed_water_is_saved_as_the_water_bar_saves_it_without_the_ai(fake):
    out = logbook.log("a glass of water", "tw1")
    assert out["outcome"] == "saved" and fake.calls == []
    rows = owner_sql("SELECT e.amount, e.is_drink, f.name, f.basis FROM food_entries e JOIN foods f ON f.id = e.food_id")
    assert [(float(r["amount"]), r["is_drink"], r["name"], r["basis"]) for r in rows] == [(250, True, "Water", "ml")]
    assert logbook.log("water 330 ml", "tw2")["outcome"] == "saved" and fake.calls == []
    assert n("SELECT count(*) AS n FROM foods WHERE lower(name) = 'water'") == 1  # added once, as by the bar
    assert sorted(float(r["amount"]) for r in owner_sql("SELECT amount FROM food_entries")) == [250, 330]
    assert n("SELECT count(*) AS n FROM thoughts") == 0  # not an unsorted thought
    assert owner_sql("SELECT content FROM raw_inbox ORDER BY id")[0]["content"] == "a glass of water"  # the words as typed


def test_typed_water_twice_within_30_minutes_asks_as_any_typed_line(fake):
    logbook.log("water", "tw3")
    again = logbook.log("water", "tw4")
    assert again["outcome"] == "needs_confirmation" and n("SELECT count(*) AS n FROM food_entries") == 1


def test_water_that_cannot_be_used_is_left_to_the_ai():
    owner_sql("""INSERT INTO foods (name, basis, kcal, protein, fat, carbs, source, is_drink, active)
                 VALUES ('Water', 'ml', 0, 0, 0, 0, 'database', true, false)""")
    with connect() as c, c.cursor() as cur:
        assert waterline.read(cur, "water", logbook.CHANNEL) is None
        assert "retired" in waterline.food(cur, logbook.CHANNEL)
