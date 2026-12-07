-- Meal photos, step 1: a photo on a meal as a memory aid (07.12.2026, web 44; core/app/mealphotos.py). Up to 4 photos per meal.
-- As a meal's note (migration 033), a photo is not stored against a meal number (assign_meals renumbers them): it is anchored to
-- a time, `at` (the time of the meal's first entry when it was added), and belongs to the meal of the day's food entry nearest to
-- `at` (drinks left out; ties: the earlier entry). A day with no such entry left shows it as a photo on the day.
-- The photos themselves are files in a folder mounted into the core (PHOTOS_DIR, random names), not bytes in Postgres, so the
-- dumps before a deploy stay small: `file` the full photo (longest side 3000 px, made on the phone, no location), `preview` a small
-- copy of about 400 px. The nightly clean-up (maintenance.py) deletes the full photo once the day is 90 days old (`file` becomes
-- null, `full_removed_at` says when) and keeps the preview for ever. Not visible to the Google Sheet's reader, the MCP connector
-- or the AI.
CREATE TABLE meal_photos (
  id               bigserial PRIMARY KEY,
  day              date NOT NULL,
  at               timestamptz NOT NULL,
  file             text CHECK (file ~ '^[A-Za-z0-9_-]{20,64}\.jpg$'),
  preview          text NOT NULL CHECK (preview ~ '^[A-Za-z0-9_-]{20,64}\.jpg$'),
  bytes            integer NOT NULL CHECK (bytes > 0),
  preview_bytes    integer NOT NULL CHECK (preview_bytes > 0),
  width            integer NOT NULL CHECK (width > 0),
  height           integer NOT NULL CHECK (height > 0),
  taken_at         timestamptz,
  created_at       timestamptz NOT NULL DEFAULT now(),
  full_removed_at  timestamptz,
  CHECK ((file IS NULL) = (full_removed_at IS NOT NULL))
);
CREATE INDEX meal_photos_day ON meal_photos (day);
-- the clean-up's read: the full photos still kept, by day
CREATE INDEX meal_photos_full ON meal_photos (day) WHERE file IS NOT NULL;

CREATE TRIGGER log_change_trg AFTER INSERT OR UPDATE OR DELETE ON meal_photos FOR EACH ROW EXECUTE FUNCTION log_change();

GRANT SELECT, INSERT, UPDATE, DELETE ON meal_photos TO core_rw;
GRANT USAGE, SELECT ON SEQUENCE meal_photos_id_seq TO core_rw;
