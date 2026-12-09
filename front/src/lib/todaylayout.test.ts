import { describe, expect, it } from 'vitest';
import type { Day, HealthItem } from './day.js';
import {
  afterTap,
  forDay,
  habitsLeft,
  healthDone,
  healthFirst,
  healthSummary,
  itemsText,
  lastHint,
  lineForDay,
  mealOpen,
  morningCount,
  morningTapRows,
  upperDone,
} from './todaylayout.js';

const item = (row: HealthItem['row'], ref: string | null, v1: number | null = null, v2: number | null = null, unit: string | null = null): HealthItem => ({
  row,
  label: row,
  sub: null,
  type: row,
  period: null,
  unit,
  ref,
  v1,
  v2,
  at: null,
  last_at: null,
  last_value: null,
});

type DayParts = Pick<Day, 'past' | 'health' | 'header'>;
const header = (awake: number | null): Day['header'] => ({
  wake_at: null,
  slept_minutes: null,
  awake_minutes: awake,
  naps: [],
  next_sleep: false,
  watch_wake_at: null,
});
const day = (health: HealthItem[], awake: number | null = 60, past = false): DayParts => ({ past, health, header: header(awake) });

const morning = () => [item('bed', 'e1'), item('wake', 'e2'), item('weight', null, null, null, 'kg'), item('sugar', null), item('bp_morning', null), item('bp_evening', null)];
const done = () => [
  item('bed', null),
  item('wake', 'e2'),
  item('weight', 'm1', 82.4, null, 'kg'),
  item('sugar', 'm2', 96, null, 'mg/dL'),
  item('bp_morning', 'm3', 128, 82, 'mmHg'),
  item('bp_evening', null),
];

describe('1. the Health card first in the morning', () => {
  it('stands first while a morning value is missing, in the first 6 hours after waking', () => {
    expect(healthFirst(day(morning(), 60))).toBe(true);
    expect(healthFirst(day(morning(), 359))).toBe(true);
    expect(healthFirst(day(morning(), 360))).toBe(false);
    expect(morningCount(day(morning()))).toBe('1 of 4');
  });
  it('with no wake-up logged too, but never on an earlier day or once the morning is in', () => {
    expect(healthFirst(day(morning(), null))).toBe(true);
    expect(healthFirst(day(morning(), 60, true))).toBe(false);
    expect(healthFirst(day(done(), 60))).toBe(false);
  });
  it('looks only at the rows the card shows (Settings > Today page)', () => {
    const shown = done().filter((h) => h.row !== 'sugar');
    shown[2] = item('weight', 'm1', 82.4);
    expect(healthFirst(day(shown))).toBe(false);
    expect(healthFirst(day([item('bed', null), item('bp_evening', null)]))).toBe(false);
  });
  it('shows Bed (the night before) and Woke up as rows to tap, logged or not, and the morning values once typed (09.12.2026)', () => {
    expect(morningTapRows(day(morning()))).toEqual(['bed', 'wake']);
    const some = morning();
    some[0] = item('bed', null);
    some[2] = item('weight', 'm1', 82.4, null, 'kg');
    expect(morningTapRows(day(some))).toEqual(['bed', 'wake', 'weight']);
    expect(morningTapRows(day(morning().filter((h) => h.row !== 'bed')))).toEqual(['wake']);
    expect(morningCount(day(some))).toBe('2 of 4');
  });
});

describe('2. done cards shrink', () => {
  it('Health: one line once the morning rows have values, Bed and the evening left out of the count', () => {
    expect(healthDone(day(done()))).toBe(true);
    expect(healthDone(day(morning()))).toBe(false);
    expect(healthDone(day(done(), 60, true))).toBe(false);
    expect(healthDone(day([item('bed', null)]))).toBe(false);
    expect(healthSummary(day(done()))).toBe('82.4 kg · 96 · 128/82');
  });
  it('Habits: the ones left when at most two are, null with more left or two habits or fewer', () => {
    const hs = (n: number, left: number) => Array.from({ length: n }, (_, i) => ({ complete: i >= left }));
    expect(habitsLeft(hs(6, 3))).toBe(null);
    expect(habitsLeft(hs(6, 2))).toBe(2);
    expect(habitsLeft(hs(6, 0))).toBe(0);
    expect(habitsLeft(hs(2, 0))).toBe(null);
  });
});

describe('3. the food list folded by meal', () => {
  const b = { key: 'm1', lines: [{ ref: 'f1' }, { ref: 'f2' }] } as Parameters<typeof mealOpen>[0];
  it('is folded, opens with a new or open row, and the button decides once tapped', () => {
    expect(itemsText(b)).toBe('2 items');
    expect(itemsText({ lines: b.lines.slice(0, 1) })).toBe('1 item');
    expect(mealOpen(b, {}, new Set(), null)).toBe(false);
    expect(mealOpen(b, {}, new Set(['f2']), null)).toBe(true);
    expect(mealOpen(b, {}, new Set(), 'f1')).toBe(true);
    expect(mealOpen(b, { m1: false }, new Set(['f2']), null)).toBe(false);
    expect(mealOpen(b, { m1: true }, new Set(), null)).toBe(true);
  });
});

describe('5. the last value and blood pressure', () => {
  it('shows the last value faded with its day', () => {
    expect(lastHint({ last_value: { v1: 82.6, v2: null, day: '2026-12-03' } })).toEqual({ v1: '82.6', v2: '', line: 'last: 82.6 on Thu 03.12.' });
    expect(lastHint({ last_value: { v1: 128, v2: 82, day: '2026-12-02' } })).toEqual({ v1: '128', v2: '82', line: 'last: 128/82 on Wed 02.12.' });
    expect(lastHint({ last_value: null })).toBe(null);
  });
  it('moves on after three digits, or two that cannot be the start of 100 to 299', () => {
    expect(upperDone('12')).toBe(false);
    expect(upperDone('128')).toBe(true);
    expect(upperDone('95')).toBe(true);
    expect(upperDone('9')).toBe(false);
    expect(upperDone('21')).toBe(false);
    expect(upperDone('1a')).toBe(false);
  });
});

describe('6. a tap shows at once', () => {
  it('a tick adds one, an untick takes one off', () => {
    expect(afterTap({ done: 0, target: 1, complete: false }, 'tick')).toEqual({ done: 1, target: 1, complete: true });
    expect(afterTap({ done: 1, target: 2, complete: false }, 'tick')).toEqual({ done: 2, target: 2, complete: true });
    expect(afterTap({ done: 1, target: 1, complete: true }, 'untick')).toEqual({ done: 0, target: 1, complete: false });
    expect(afterTap({ done: 0, target: 1, complete: true }, 'untick')).toEqual({ done: 0, target: 1, complete: false });
  });
});

describe('8. a line typed on an earlier day', () => {
  it('names the day in the box and puts the date in front of the line', () => {
    expect(forDay({ day: '2026-12-03', past: true })).toBe('for Thu 03.12.');
    expect(forDay({ day: '2026-12-04', past: false })).toBe(null);
    expect(lineForDay(' Apple 1 at 16:00 ', '2026-12-03')).toBe('03.12. Apple 1 at 16:00');
    expect(lineForDay('02.12. 09:00 oats 60 g', '2026-12-03')).toBe('02.12. 09:00 oats 60 g');
    expect(lineForDay('yesterday 20:00 tea', '2026-12-03')).toBe('yesterday 20:00 tea');
  });
});
