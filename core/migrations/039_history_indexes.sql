-- Indexes for reads that grow with the history (core item 55, the index part; 03.12.2026). Until now raw_inbox and audit_log had
-- no index but their key, so each of these read the whole table, and every month adds to it:
--   raw_inbox (received_at): the parser's previous messages of 6 hours and the repeat guard on every typed line (logbook.py), the
--     nudges' "nothing logged for N hours" every 5 minutes (nudges.py), the Recent page and the change commands' last 24 hours;
--   audit_log (at): the Usage page (usagepage.py, which now also bounds its reads by time so the index can be used) and the
--     export's "last export";
--   measurements (day): the day's values on Today and at the door (reads.day) and the nudges' "no weight today"; the index on
--     (type_id, day) only serves a read that names the type;
--   the four "needs review" lists of Today (todaypage.py): partial indexes, so they hold only the few flagged rows, ordered by
--     the time the list is sorted by.
-- home_done by chore and zone already has one (025). The tables are small, so a plain CREATE INDEX takes a moment; the core runs
-- the migrations at its start, before it serves anything.
CREATE INDEX IF NOT EXISTS raw_inbox_received ON raw_inbox (received_at);
CREATE INDEX IF NOT EXISTS audit_log_at ON audit_log (at);
CREATE INDEX IF NOT EXISTS measurements_day ON measurements (day);
CREATE INDEX IF NOT EXISTS thoughts_review ON thoughts (logged_at) WHERE needs_review;
CREATE INDEX IF NOT EXISTS food_entries_review ON food_entries (logged_at) WHERE needs_review;
CREATE INDEX IF NOT EXISTS measurements_review ON measurements (logged_at) WHERE needs_review;
CREATE INDEX IF NOT EXISTS events_review ON events (logged_at) WHERE needs_review;
