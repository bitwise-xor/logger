"""Where an unexpected error happened, for the log (core item 58, 03.12.2026). The doors, app.'s actions, the MCP tools and a
kept message's read catch every error so the owner gets an answer; until now they logged its class name only ("KeyError"), so a
fault in the code could not be found. `where` adds the frames it went through. It never writes the error's own text: str(e) can
hold what the owner typed, a value, a food's name or a database row (a unique violation repeats the key), and a variable's
value is never read either. Only code positions (file, line, function) and class names reach the log."""
import os
import traceback

import psycopg

from .ai.provider import kind

FRAMES = 12  # the innermost frames of each error: where it happened, and the calls that led there
CHAIN = 3  # an error raised while handling another (or `from` it): the earlier ones too, at most this many in all


def _place(f: traceback.FrameSummary) -> str:
    parts = os.path.normpath(f.filename).split(os.sep)
    return f"{'/'.join(parts[-2:])}:{f.lineno} {f.name}"  # e.g. app/logbook.py:512 _confirmed, psycopg/cursor.py:97 execute


def where(e: BaseException) -> str:
    """One log line: the error's kind and its frames, outermost first ("KeyError at app/api.py:150 handler > ... >
    app/record.py:88 save"), then any error it was raised from or while handling ("; from OperationalError at ...")."""
    out, seen, cur = [], set(), e
    while cur is not None and id(cur) not in seen and len(out) < CHAIN:
        seen.add(id(cur))
        frames = traceback.extract_tb(cur.__traceback__)[-FRAMES:]
        out.append(kind(cur) + (" at " + " > ".join(_place(f) for f in frames) if frames else ""))
        cur = cur.__cause__ or (None if cur.__suppress_context__ else cur.__context__)
    return "; from ".join(out)


def reason(e: BaseException) -> str:
    """The reply's words for an unexpected error (outcome "rejected": nothing was saved). A fault in the code no longer reads
    as if the database or a service did not answer: the owner can tell a moment's trouble from something to report."""
    if isinstance(e, psycopg.OperationalError):  # no connection, the pool's wait, a cancelled query
        return "Something went wrong: the database did not answer. Nothing was saved; try again in a moment."
    if isinstance(e, OSError):  # a network call (Todoist, a food database) that failed outside its own handling
        return "Something went wrong: a service did not answer. Nothing was saved; try again in a moment."
    return ("Something went wrong in the logger itself (a fault in its code; where is in its log). Nothing was saved; "
            "trying again may not help.")
