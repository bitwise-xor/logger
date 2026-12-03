"""Never lose a message (01.11.2026, core items 1 and 2): a typed message is kept in `private.incoming` before the AI
reads it, and deleted in the transaction that saves what it said (logbook.read_held). When the AI or the save fails it
stays "not read yet": cron reads it again every 5 minutes for 2 hours (`docker exec logger-core python -m app.held`),
then the phone is told once; the web app shows it on Today and Recent with Try again and Delete. A retry reads it with
its original time. Kept until read or deleted (the owner's choice); a deleted one is removed for good a day later.
The same job sends the to-dos that wait because Todoist was down (core item 43; before, every save tried them first).
Only the kind of an error is stored, never the words outside this table."""
import json
import logging
from datetime import datetime, timezone
from typing import Optional

from . import faults
from .db import connect

AUTO_HOURS = 2  # automatic tries for this long after the message came in
LEASE_MINUTES = 10  # a read that started longer ago than this was dropped (the container stopped): it may be taken again
RETRY_EVERY_MINUTES = 4  # cron runs every 5 minutes; a try a moment ago by the web app is not repeated at once
NEEDS_YOU = "needs you: "  # last_error of a message the logger read but would not save: no more automatic tries
_LOG = logging.getLogger(__name__)


def keep(cur, text: str, channel: str, key: Optional[str], now: datetime) -> int:
    cur.execute("INSERT INTO private.incoming (received_at, channel, content, idempotency_key) VALUES (%s, %s, %s, %s) RETURNING id",
                (now, channel, text, key))
    return cur.fetchone()["id"]


def find(cur, key: Optional[str]) -> Optional[int]:
    """The kept message sent with this idempotency key (the chat or the browser sending the same message again)."""
    if not key:
        return None
    cur.execute("SELECT id FROM private.incoming WHERE idempotency_key = %s AND deleted_at IS NULL ORDER BY id LIMIT 1", (key,))
    r = cur.fetchone()
    return r["id"] if r else None


def waiting_same(cur, text: str, now: datetime) -> Optional[datetime]:
    """When the same words are already waiting to be read (sent in the last 30 minutes): the repeat check asks first."""
    cur.execute("""SELECT received_at FROM private.incoming WHERE deleted_at IS NULL AND lower(content) = lower(%s)
                   AND received_at > %s - interval '30 minutes' ORDER BY received_at DESC LIMIT 1""", (text, now))
    r = cur.fetchone()
    return r["received_at"] if r else None


def claim(hid: int):
    """Take a kept message for reading, in its own short transaction. -> the row; "busy" while another reader has it;
    None when it is gone (saved or deleted meanwhile)."""
    with connect() as c:
        r = c.execute(f"""UPDATE private.incoming SET reading_since = now(), tries = tries + 1, last_try_at = now()
                          WHERE id = %s AND deleted_at IS NULL
                            AND (reading_since IS NULL OR reading_since < now() - interval '{LEASE_MINUTES} minutes')
                          RETURNING *""", (hid,)).fetchone()
        if r:
            return r
        gone = not c.execute("SELECT 1 FROM private.incoming WHERE id = %s AND deleted_at IS NULL", (hid,)).fetchone()
    return None if gone else "busy"


def owner(cur, hid: int, tries: int) -> Optional[str]:
    """At the start of the transaction that saves a claimed message (core item 34, 21.11.2026): does this reader still have it?
    A read can outlast the lease (cron: several AI calls of up to 3 tries of 60 s), and then another reader may claim it
    again. `tries` is what this reader's claim returned; each claim adds one. -> None: it is still this reader's, and the
    row stays locked until this transaction ends, so a claim made meanwhile waits and then finds it saved (deleted) or
    freed; "busy": another reader claimed it since; "gone": saved or deleted meanwhile. Either way: save nothing."""
    cur.execute("SELECT tries FROM private.incoming WHERE id = %s AND deleted_at IS NULL FOR UPDATE", (hid,))
    r = cur.fetchone()
    return "gone" if r is None else None if r["tries"] == tries else "busy"


def failed(cur, hid: int, error: str, tries: int) -> None:
    """The read or the save failed: free the message for the next try and note the kind of error (a class name only).
    Only while it is still this reader's (`tries` of its claim): one that lost it never frees the other reader's lease."""
    cur.execute("UPDATE private.incoming SET reading_since = NULL, last_error = %s WHERE id = %s AND tries = %s",
                (error[:80], hid, tries))


def needs_you(cur, hid: int, why: str, tries: int) -> None:
    """Read by the cron job, but the logger refused it or would not log it: it waits for the owner (no more automatic tries).
    Only while it is still this reader's, like failed()."""
    cur.execute("UPDATE private.incoming SET reading_since = NULL, last_error = %s WHERE id = %s AND tries = %s",
                (f"{NEEDS_YOU}{why}"[:300], hid, tries))


def done(cur, hid: int) -> None:
    """Read and saved: the words now live where the message put them (raw_inbox or the private store). Same transaction as the save."""
    cur.execute("DELETE FROM private.incoming WHERE id = %s", (hid,))


def rows() -> list[dict]:
    """Every message still waiting, oldest first (Today and Recent)."""
    with connect() as c:
        return c.execute("""SELECT id, received_at, channel, content, tries, last_error, reading_since FROM private.incoming
                            WHERE deleted_at IS NULL ORDER BY received_at, id""").fetchall()


def delete(hid: int) -> bool:
    with connect() as c:
        return bool(c.execute("UPDATE private.incoming SET deleted_at = now() WHERE id = %s AND deleted_at IS NULL RETURNING id",
                              (hid,)).fetchone())


def restore(hid: int) -> bool:
    """Undo of a delete."""
    with connect() as c:
        return bool(c.execute("UPDATE private.incoming SET deleted_at = NULL WHERE id = %s AND deleted_at IS NOT NULL RETURNING id",
                              (hid,)).fetchone())


def purge(cur) -> int:
    """The daily clean-up: deleted messages go for good after a day (until then Undo can bring one back)."""
    cur.execute("DELETE FROM private.incoming WHERE deleted_at < now() - interval '1 day'")
    return cur.rowcount


def send_waiting_todos(now: datetime) -> int:
    """To-dos that waited because Todoist was down, sent again (todos.retry); with Todoist still down they keep waiting.
    -> how many went out. Its own transaction: a message being saved meanwhile never waits for Todoist (core item 43)."""
    from . import logbook, todos
    with connect() as c, c.cursor() as cur:
        sent = todos.retry(cur, logbook.provider(), now)
        if sent["sent"]:
            logbook._audit(cur, "held", "todos_sent", {"sent": sent["sent"], "ai": logbook._ai(sent["usages"])}, "held")
    return sent["sent"]


def run(now=None) -> dict:
    """The cron job: send the to-dos that wait for Todoist, read again what is waiting (for AUTO_HOURS after it came in),
    then tell the phone once about what is still not read after that."""
    from . import logbook, nudges  # here: both import this module's neighbours, and cron needs them only now
    now = now or datetime.now(timezone.utc)
    try:
        send_waiting_todos(now)
    except Exception as e:  # noqa: BLE001 - the kept messages are read all the same; the to-dos wait for the next run
        _LOG.warning("waiting to-dos not sent: %s", faults.where(e))
    with connect() as c:
        due = [r["id"] for r in c.execute(f"""SELECT id FROM private.incoming WHERE deleted_at IS NULL
                   AND received_at > %s - interval '{AUTO_HOURS} hours' AND coalesce(last_error, '') NOT LIKE %s
                   AND (reading_since IS NULL OR reading_since < %s - interval '{LEASE_MINUTES} minutes')
                   AND (last_try_at IS NULL OR last_try_at < %s - interval '{RETRY_EVERY_MINUTES} minutes')
                   ORDER BY received_at, id""", (now, NEEDS_YOU + "%", now, now)).fetchall()]
    saved = 0
    for hid in due:
        out = logbook.read_held(hid, background=True)
        saved += not out.get("held_id") and out.get("outcome") != "rejected"
    with connect() as c:
        late = c.execute(f"""SELECT count(*) AS n FROM private.incoming WHERE deleted_at IS NULL AND notified_at IS NULL
                             AND received_at <= %s - interval '{AUTO_HOURS} hours'""", (now,)).fetchone()["n"]
        devices = c.execute("SELECT count(*) AS n FROM push_subscriptions").fetchone()["n"]
    told = 0
    if late:
        many = "messages" if late > 1 else "message"
        if devices:  # never the words: only that something waits
            told = nudges.deliver({"title": "Not read yet", "url": "/web/", "tag": "held",
                                   "body": f"{late} {many} could not be read for {AUTO_HOURS} hours. Open Logger to try again."})
        with connect() as c, c.cursor() as cur:  # marked even when no device took it: no repeats every 5 minutes
            cur.execute(f"""UPDATE private.incoming SET notified_at = now() WHERE deleted_at IS NULL AND notified_at IS NULL
                            AND received_at <= %s - interval '{AUTO_HOURS} hours'""", (now,))
            logbook._audit(cur, "held", "notified", {"messages": late, "devices": told}, "held")
    return {"tried": len(due), "saved": saved, "late": late, "told": told}


if __name__ == "__main__":
    print(json.dumps(run()))
