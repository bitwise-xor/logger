"""The core never takes the container's date (core item 57, 03.12.2026): the container sets no TZ, so date.today() and a naive
datetime.now() are UTC's, and between midnight and 01:00 (02:00 in summer) Berlin's day is already the next one. A medication's
"active" and a new food's date used it; the rest takes Berlin's clock (when.BERLIN) or the logging day (log_day)."""
import pathlib
import re

APP = pathlib.Path(__file__).resolve().parent.parent / "core" / "app"
UTC_DATE = re.compile(r"\bdate\.today\(\)|\bdatetime\.now\(\)|\bdatetime\.today\(\)")


def test_no_container_date_in_the_core():
    found = [f"{p.relative_to(APP)}:{i}: {line.strip()}" for p in sorted(APP.rglob("*.py"))
             for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1) if UTC_DATE.search(line)]
    assert found == []


def test_the_rule_finds_them():
    assert UTC_DATE.search("x = date.today()") and UTC_DATE.search("datetime.now()") and not UTC_DATE.search("datetime.now(BERLIN)")
