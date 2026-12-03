"""Three things for the 2 GB server (03.12.2026): every AI call a person waits for gets the short wait (core item 51), the reads
that grow with the history have indexes (item 55, the index part, migration 039), and an unexpected error is logged with where it
happened, never with its own text (item 58)."""
import asyncio
import logging

import psycopg
import pytest

from app import api, coach, faults, labelread, logbook, mcp_app, web
from app.ai import provider
from app.ai.provider import ProviderError
from app.db import connect
from conftest import owner_sql
from test_api_saves import sv  # noqa: F401 - a signed-in door client
from test_api_door import door_on  # noqa: F401 - autouse in its own module: the door is open
from test_log import fake, off, skyr  # noqa: F401 - fixtures reused

SECRET = "my secret words 4711"


# ---- 51: the short wait on every live path -------------------------------------------------------------------------

class Seen(Exception):
    pass


def probe(seen):
    def connect_probe(*a, **k):
        seen.append(provider.LIVE.get())
        raise Seen()
    return connect_probe


@pytest.mark.parametrize("call,mode", [
    (lambda: logbook.log("tick meds", "k-live", {"food": []}), True),  # a button's save (it may look up a food or place a to-do)
    (lambda: logbook.answer("p123", "yes"), True),
    (lambda: logbook.food_lookup(name="oat cookie"), True),
    (lambda: logbook.lab_report("Hb 14.2 g/dl"), provider.LONG),
])
def test_every_entry_point_a_person_waits_for_is_live(monkeypatch, call, mode):
    seen = []
    monkeypatch.setattr(logbook, "connect", probe(seen))
    with pytest.raises(Seen):
        call()
    assert seen == [mode] and provider.LIVE.get() is False  # set while it ran, and reset after


def test_a_label_photo_is_live(monkeypatch):
    seen = []

    class Photo:
        def image_json(self, *a, **k):
            seen.append(provider.LIVE.get())
            raise ProviderError("down")
    monkeypatch.setattr(logbook, "PROVIDER", Photo())
    out = labelread.read([("image/jpeg", b"jpeg")])
    assert out["ok"] is False and seen == [True] and provider.LIVE.get() is False


class Client:
    def __init__(self):
        self.used, self.messages = [], self

    def with_options(self, **o):
        self.used.append(o)
        return self

    def create(self, **_):
        raise ProviderError("stop here")


def test_the_provider_gives_a_lab_report_one_try_of_the_full_minute():
    p = provider.AnthropicProvider.__new__(provider.AnthropicProvider)
    p.client, p.effort = Client(), "low"
    for mode in (False, True, provider.LONG):
        token = provider.LIVE.set(mode)
        with pytest.raises(ProviderError):
            p.json("s", "u", {}, "claude-sonnet-5-5")
        provider.LIVE.reset(token)
    assert p.client.used == [{"timeout": 20.0, "max_retries": 1}, {"max_retries": 0}]  # the client's own 60 s stays


def test_the_coaching_keeps_its_own_long_wait_even_from_a_live_request(monkeypatch):
    seen = []
    monkeypatch.setattr(coach, "_run", lambda cid: seen.append(provider.LIVE.get()))
    provider.live()(coach.run)(1)
    assert seen == [False] and provider.LIVE.get() is False


# ---- 55: indexes for the reads that grow ---------------------------------------------------------------------------

INDEXES = {"raw_inbox_received", "audit_log_at", "measurements_day", "thoughts_review", "food_entries_review",
           "measurements_review", "events_review"}


def plan(sql, *args):
    with connect() as c:
        c.execute("SET LOCAL enable_seqscan = off")  # the test tables are tiny: ask what the planner can use, not what it would pick
        return "\n".join(r["QUERY PLAN"] for r in c.execute("EXPLAIN " + sql, args).fetchall())


def test_migration_039_adds_the_indexes():
    have = {r["indexname"] for r in owner_sql("SELECT indexname FROM pg_indexes WHERE schemaname = 'public'")}
    assert INDEXES <= have


@pytest.mark.parametrize("sql,args,index", [
    ("SELECT max(received_at) AS t FROM raw_inbox WHERE channel = ANY(%s)", (["web"],), "raw_inbox_received"),  # nudges.py
    ("SELECT received_at, content FROM raw_inbox WHERE received_at > now() - interval '6 hours' AND received_at <= now()", (),
     "raw_inbox_received"),  # the parser's previous messages (logbook._context)
    ("SELECT count(*) AS n FROM audit_log WHERE tool = 'nudge' AND log_day(at) BETWEEN current_date - 6 AND current_date"
     " AND at >= current_date - 2 - 6 AND at < current_date + 3", (), "audit_log_at"),  # usagepage.py's bounds
    ("SELECT m.id FROM measurements m WHERE m.day = current_date", (), "measurements_day"),  # reads.day
    ("SELECT t.id FROM thoughts t WHERE t.needs_review ORDER BY t.logged_at DESC LIMIT 5", (), "thoughts_review"),
    ("SELECT e.id FROM food_entries e WHERE e.needs_review", (), "food_entries_review"),
    ("SELECT m.id FROM measurements m WHERE m.needs_review", (), "measurements_review"),
    ("SELECT e.id FROM events e WHERE e.needs_review", (), "events_review"),
])
def test_the_growing_reads_can_use_them(sql, args, index):
    assert index in plan(sql, *args)


def test_the_usage_page_still_counts_a_row_at_the_edge_of_its_range():
    from app import usagepage
    owner_sql("""INSERT INTO audit_log (at, tool, outcome, client, detail)
                 VALUES (now(), 'log', 'saved', 'web', '{"ai": [{"model": "claude-haiku-5-5", "usd": 0.001}]}'),
                        (now(), 'nudge', 'sent', 'nudges', '{}')""")
    got = usagepage.load("7")
    assert len(got["rows"]) == 1 and got["pushes"] == 1


# ---- 58: where an unexpected error happened, never its text --------------------------------------------------------

def inner_fault():
    {}["x"]


def outer_fault():
    try:
        raise psycopg.OperationalError(SECRET)
    except psycopg.OperationalError:
        inner_fault()


def test_where_names_the_kind_and_the_frames_never_the_text():
    try:
        try:
            raise ValueError(SECRET)
        except ValueError as e:
            raise KeyError(SECRET) from e
    except KeyError as e:
        line = faults.where(e)
    assert line.startswith("KeyError at tests/test_core_speed.py:") and "; from ValueError at" in line
    assert SECRET not in line and "\n" not in line
    try:
        outer_fault()
    except KeyError as e:
        line = faults.where(e)
    assert "outer_fault > tests/test_core_speed.py:" in line and line.split("; from ")[0].endswith("inner_fault")
    assert "; from OperationalError at" in line and SECRET not in line
    assert faults.where(ProviderError(SECRET, kind="APITimeoutError")) == "APITimeoutError"  # never raised: no frames


def test_the_reply_tells_a_fault_from_a_database_that_did_not_answer():
    assert "fault in its code" in faults.reason(KeyError("x"))
    assert "database did not answer" in faults.reason(psycopg.OperationalError("x"))
    assert "a service did not answer" in faults.reason(TimeoutError())
    for e in (KeyError("x"), psycopg.OperationalError("x"), TimeoutError()):
        assert faults.reason(e).startswith("Something went wrong") and "Nothing was saved" in faults.reason(e)


def crash(*a, **k):
    {}[SECRET]


def test_the_door_logs_where_a_save_failed(sv, fake, monkeypatch, caplog):
    monkeypatch.setattr(api.webactions, "habit", crash)
    with caplog.at_level(logging.ERROR, logger="logger.api"):
        j = sv.post("/habit", name="meds", action="tick")
    assert j["outcome"] == "rejected" and "fault in its code" in j["reason"] and SECRET not in str(j)
    line = next(r.getMessage() for r in caplog.records if "a door save failed" in r.getMessage())
    assert "KeyError at " in line and "test_core_speed.py:" in line and " crash" in line and SECRET not in caplog.text


def test_the_door_logs_where_a_handler_failed(sv, monkeypatch, caplog):
    monkeypatch.setattr(api.reads, "day", crash)
    with caplog.at_level(logging.ERROR, logger="logger.api"):
        r = sv.c.get("/api/v1/day", headers=sv.h)
    assert r.status_code == 500 and r.json()["error"] == "server_error"
    assert any("failed: KeyError at " in m and " crash" in m for m in caplog.messages) and SECRET not in caplog.text


def test_an_app_action_logs_where_it_failed(caplog):
    with caplog.at_level(logging.ERROR, logger="logger.web"):
        out = asyncio.run(web._run(crash))
    assert out["outcome"] == "rejected" and "fault in its code" in out["reason"]
    assert any("a web action failed: KeyError at " in m and " crash" in m for m in caplog.messages) and SECRET not in caplog.text


def test_a_kept_message_that_meets_a_fault_logs_where(fake, monkeypatch, caplog):
    monkeypatch.setattr(logbook, "_read", crash)
    with caplog.at_level(logging.WARNING, logger="logger.log"):
        out = logbook.log("150 g skyr " + SECRET, "k-fault")
    assert out["outcome"] == "held"  # the words are kept for the next try, as before
    assert any("not read yet: KeyError at " in m and " crash" in m for m in caplog.messages) and SECRET not in caplog.text


def test_an_mcp_tool_logs_where_it_failed(caplog):
    def food_words():
        crash()
    with caplog.at_level(logging.ERROR), pytest.raises(KeyError):
        mcp_app._logged(food_words)()
    assert any("tool food_words failed: KeyError at " in m and " crash" in m for m in caplog.messages)
    assert SECRET not in "\n".join(caplog.messages)
