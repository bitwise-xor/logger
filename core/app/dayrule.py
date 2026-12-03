"""Which day it is: one rule for the whole core (core item 57, the sweep, 03.12.2026).

The logging day: an entry, and "today", belong to the day of the last wake-up in the 18 hours before (cycle.py), else the 05:00
rule (before 05:00 Berlin time counts as the day before). The database's log_day() holds the rule (migrations 002 and 029), and
this module is the one place the Python side asks for a day, so no page counts its own "today" again. In SQL, log_day(now()) is
today and log_day(ts) is a moment's day.

Berlin's calendar date (calendar()) only where a date is meant as a calendar date: watch data per calendar date, the sleep-times
chart's rows, a new food's source date, a wake-up's own date. Never the container's date: the container and the database set no
time zone, so their own dates are UTC's (tests/test_no_utc_date.py).

Words in a message ("today", "yesterday", a weekday, a bare time) count from Berlin's calendar date (when.parse_when), not
from the logging day: the owner's choice on 03.12.2026, so nothing typed between midnight and the wake-up moves day."""
from datetime import date, datetime, timedelta
from typing import Optional

from .when import BERLIN

EARLY_H = 5  # without a wake-up, a day ends at 05:00 (log_day()'s else branch)


def today(c) -> date:
    """The logging day now. c: a connection or a cursor."""
    return c.execute("SELECT log_day(now()) AS d").fetchone()["d"]


def of(c, ts: datetime) -> date:
    """The logging day of a moment: log_day(ts)."""
    return c.execute("SELECT log_day(%s) AS d", (ts,)).fetchone()["d"]


def early(ts: datetime) -> date:
    """The 05:00 rule alone: log_day()'s answer when no wake-up lies in the 18 hours before ts."""
    return (ts.astimezone(BERLIN) - timedelta(hours=EARLY_H)).date()


def fallback(ts: datetime, kind: Optional[str] = None) -> date:
    """An entry's day when no wake-up decides it: a wake-up's own calendar date, anything else the 05:00 rule."""
    return calendar(ts) if kind == "wake" else early(ts)


def calendar(ts: Optional[datetime] = None) -> date:
    """Berlin's calendar date of ts (now when not given)."""
    return (ts or datetime.now(BERLIN)).astimezone(BERLIN).date()
