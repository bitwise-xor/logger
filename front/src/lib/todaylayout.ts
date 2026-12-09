/**
 * The Today page's phone layout of 04.12.2026 (the owner chose all eight ideas of the mockup "Logger Today page mockup"; web items 78,
 * 79, 80, 83, 87 and the new 93 to 95 in docs/IMPROVEMENTS.md). The plain rules, so they can be tested without a page:
 *
 * 1. Health first (web 87): the Health card stands under Needs you while a morning value is missing, in the first hours after waking.
 * 2. Done cards shrink (web 93): Health to one line once the morning values are in; Habits to the ones left when at most two are.
 * 3. The food list folded by meal on phones and tablets (web 94); a meal with a new or open row opens by itself.
 * 4. Gym, Home, Coach and Gratitude as small tiles on phones and tablets (web 95); the PC keeps the cards.
 * 5. The last value faded in an empty field, and blood pressure's cursor moving on by itself (web 78).
 * 6. A habit's tick and a glass of water show with the tap (web 80, in part): what the tap will make, while it is on its way.
 * 7. A tap on the lit tab reads the page again (web 83, in part): in the layout.
 * 8. A line typed on an earlier day goes to that day (web 79): the box says so, and the line is sent with the date in front.
 */
import type { Block, Day, Habit, HealthItem } from './day.js';
import { dayOf, plain } from './format.js';

// ---- 1. Health first -----------------------------------------------------------------------------------------------------------

/** The rows of the morning: Woke up and the values typed after it (the evening's blood pressure is for later). */
export const MORNING_ROWS: readonly HealthItem['row'][] = ['wake', 'weight', 'sugar', 'bp_morning'];
/** How long after the wake-up the Health card may stand first. */
export const MORNING_HOURS = 6;

/** The morning rows the card shows (Settings > Today page may hide some), in its order. */
export const morningRows = (d: Pick<Day, 'health'>) => d.health.filter((h) => MORNING_ROWS.includes(h.row));

/**
 * The rows the morning card shows as rows to tap, in the card's order (09.12.2026): Bed and Woke up always, logged or not, and the
 * morning values once they have one (the empty ones are its fields). Bed is "night before", the sleep that ended with this wake-up,
 * so it belongs to the morning; it is often typed then. It counts neither in "1 of 4" nor for done.
 */
export const morningTapRows = (d: Pick<Day, 'health'>) =>
  d.health.filter((h) => h.row === 'bed' || h.row === 'wake' || (MORNING_ROWS.includes(h.row) && h.ref)).map((h) => h.row);

/**
 * Whether the Health card stands first: today only, while a morning row has no value, until MORNING_HOURS after the wake-up (with
 * no wake-up logged, Woke up is one of the missing rows).
 */
export function healthFirst(d: Pick<Day, 'past' | 'health' | 'header'>): boolean {
  if (d.past || !morningRows(d).some((h) => !h.ref)) return false;
  const awake = d.header.awake_minutes;
  return awake === null || awake < MORNING_HOURS * 60;
}

/** The morning card's count: "1 of 4" (the morning rows with a value). */
export function morningCount(d: Pick<Day, 'health'>): string {
  const rows = morningRows(d);
  return `${rows.filter((h) => h.ref).length} of ${rows.length}`;
}

// ---- 2. Done cards shrink ------------------------------------------------------------------------------------------------------

/** The Health card is done for the day once every morning row it shows has a value (today only; an earlier day shows it all). */
export function healthDone(d: Pick<Day, 'past' | 'health'>): boolean {
  const rows = morningRows(d);
  return !d.past && rows.length > 0 && rows.every((h) => h.ref);
}

/** The one line of a done Health card: "82.4 kg · 96 · 128/82", the values in the card's order (no units but kg, to fit a phone). */
export function healthSummary(d: Pick<Day, 'health'>): string {
  return d.health
    .filter((h) => h.row !== 'bed' && h.row !== 'wake' && h.ref && h.v1 !== null)
    .map((h) => {
      const v = h.v2 === null ? plain(h.v1) : `${plain(h.v1)}/${plain(h.v2)}`;
      return h.unit === 'kg' ? `${v} kg` : v;
    })
    .join(' · ');
}

/** The habits left when at most two are (the card shrinks to them; none = all done); null when more are left (the whole card). */
export function habitsLeft(habits: Pick<Habit, 'complete'>[]): number | null {
  const left = habits.filter((h) => !h.complete).length;
  return habits.length > 2 && left <= 2 ? left : null;
}

// ---- 3. The food list folded by meal -------------------------------------------------------------------------------------------

/** "1 item", "4 items". */
export const itemsText = (b: Pick<Block, 'lines'>) => (b.lines.length === 1 ? '1 item' : `${b.lines.length} items`);

/**
 * Whether a meal shows its rows on a phone: as its button left it, else open when it has a row just added (blue edge) or the row
 * being changed, else folded.
 */
export function mealOpen(b: Pick<Block, 'key' | 'lines'>, chosen: Record<string, boolean>, fresh: Set<string>, open: string | null): boolean {
  const c = chosen[b.key];
  if (c !== undefined) return c;
  return b.lines.some((l) => fresh.has(l.ref) || l.ref === open);
}

// ---- 5. The last value, and blood pressure moving on ---------------------------------------------------------------------------

/** An empty field's faded value and the small line under its label ("last: 82.6 on Thu 03.12."); none without a last value. */
export function lastHint(h: Pick<HealthItem, 'last_value'>): { v1: string; v2: string; line: string } | null {
  const l = h.last_value;
  if (!l || l.v1 === null) return null;
  const v = l.v2 === null ? plain(l.v1) : `${plain(l.v1)}/${plain(l.v2)}`;
  return { v1: plain(l.v1), v2: l.v2 === null ? '' : plain(l.v2), line: `last: ${v} on ${dayOf(l.day)}` };
}

/**
 * Whether the upper blood pressure is complete, so the cursor moves to the lower one: three digits, or two that cannot start a
 * three-digit value of 100 to 299 (an upper value of 30 to 99).
 */
export function upperDone(text: string): boolean {
  const t = text.trim();
  if (!/^\d+$/.test(t)) return false;
  return t.length >= 3 || (t.length === 2 && !/^[12]/.test(t));
}

// ---- 6. Taps show at once ------------------------------------------------------------------------------------------------------

/** A habit as its tap will leave it (shown while the tap is on its way): a tick adds one, an untick takes one off. */
export function afterTap<H extends Pick<Habit, 'done' | 'target' | 'complete'>>(h: H, action: string): H {
  const done = Math.max(0, h.done + (action === 'untick' ? -1 : 1));
  return { ...h, done, complete: done >= h.target };
}

// ---- 8. An earlier day's line --------------------------------------------------------------------------------------------------

/** The box's tag on an earlier day: "for Thu 03.12."; none for today. */
export const forDay = (d: Pick<Day, 'day' | 'past'>) => (d.past ? `for ${dayOf(d.day)}` : null);

/**
 * The line sent from an earlier day: its date in front ("03.12. Apple 1 at 16:00"), as the reader understands it. A line that
 * already names a day (a date, "yesterday", "today") goes as it is.
 */
export function lineForDay(text: string, day: string): string {
  const words = text.trim();
  if (/^\d{1,2}\.\d{1,2}\./.test(words) || /^(yesterday|today|gestern|heute)\b/i.test(words)) return words;
  const [, m, dd] = day.split('-');
  return `${dd}.${m}. ${words}`;
}
