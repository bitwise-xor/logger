"""The core never takes the container's date (core item 57, 03.12.2026): the container sets no TZ, so date.today() and a naive
datetime.now() are UTC's, and between midnight and 01:00 (02:00 in summer) Berlin's day is already the next one. A medication's
"active" and a new food's date used it; the rest takes Berlin's clock (when.BERLIN) or the logging day (log_day).
The sweep (core item 57, 03.12.2026): the database runs in UTC too, so SQL's current_date is UTC's date; and the 05:00 rule
is written in one place only, app/dayrule.py (Python) and log_day() (SQL), so no page counts its own "today" again."""
import pathlib
import re

APP = pathlib.Path(__file__).resolve().parent.parent / "core" / "app"
UTC_DATE = re.compile(r"\bdate\.today\(\)|\bdatetime\.now\(\)|\bdatetime\.today\(\)")
SQL_DATE = re.compile(r"\bcurrent_date\b|\bnow\(\)::date|\(now\(\) AT TIME ZONE '[^']+'\)::date", re.I)
FIVE = re.compile(r"\bhours=5\b|interval '5 hours'|\.hour < 5\b|\.hour >= 5\b")


def _found(rule, skip=()):
    return [f"{p.relative_to(APP)}:{i}: {line.strip()}" for p in sorted(APP.rglob("*.py")) if p.name not in skip
            for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1) if rule.search(line)]


def test_no_container_date_in_the_core():
    assert _found(UTC_DATE) == []


def test_no_database_date_in_the_core():
    assert _found(SQL_DATE) == []


def test_the_05_rule_only_in_dayrule():
    assert _found(FIVE, skip=("dayrule.py",)) == []


def test_the_rule_finds_them():
    assert UTC_DATE.search("x = date.today()") and UTC_DATE.search("datetime.now()") and not UTC_DATE.search("datetime.now(BERLIN)")
    assert SQL_DATE.search("stop_date > current_date") and SQL_DATE.search("e.day > (now() AT TIME ZONE 'Europe/Berlin')::date - 30")
    assert not SQL_DATE.search("stop_date > log_day(now())") and not SQL_DATE.search("(at AT TIME ZONE 'Europe/Berlin')::date")
    assert FIVE.search("(ts - timedelta(hours=5)).date()") and FIVE.search("now.hour < 5") and not FIVE.search("timedelta(hours=50)")
