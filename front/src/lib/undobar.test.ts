// The answer bar's timing and its Undo (web 81): a full bar shrinks after 10 s, a load shows the small one, a closed Undo stays closed.
import { describe, expect, it } from 'vitest';
import { barNext, CLOSED_ITEM, ClosedUndo, QUIET_MS, SHRINK_MS, undoOnLoad, type BarTiming } from './undobar.js';

const NOW = Date.parse('2026-12-03T08:00:00Z');
const undo = (token: string, minutes = 15) => ({ token, head: 'Logged oats 60 g.', expires_at: new Date(NOW + minutes * 60_000).toISOString() });
const bar = (b: Partial<BarTiming> = {}): BarTiming => ({ tone: 'ok', lines: [], undo: null, confirm: null, ...b });

describe('when the bar shrinks or goes', () => {
  it('lets a plain "saved" line go after 6 seconds', () => {
    expect(barNext(bar(), NOW)).toEqual({ ms: QUIET_MS, then: 'close' });
  });
  it('keeps a warning, a question and a bar with lines until closed', () => {
    expect(barNext(bar({ tone: 'warning' }), NOW)).toBeNull();
    expect(barNext(bar({ confirm: { label: 'Yes' } }), NOW)).toBeNull();
    expect(barNext(bar({ lines: ['The question is under Needs you.'] }), NOW)).toBeNull();
  });
  it('shrinks a bar with Undo after 10 seconds, also one with lines', () => {
    expect(barNext(bar({ undo: undo('a') }), NOW)).toEqual({ ms: SHRINK_MS, then: 'shrink' });
    expect(barNext(bar({ undo: undo('a'), lines: ['Oats 60 g'] }), NOW)).toEqual({ ms: SHRINK_MS, then: 'shrink' });
  });
  it('lets the small "Undo" last as long as the Undo', () => {
    expect(barNext(bar({ undo: undo('a'), small: true }), NOW)).toEqual({ ms: 15 * 60_000, then: 'close' });
  });
  it('does not shrink a warning with Undo: it goes with the Undo', () => {
    expect(barNext(bar({ tone: 'warning', undo: undo('a') }), NOW)).toEqual({ ms: 15 * 60_000, then: 'close' });
  });
  it('closes at once an Undo that is over, and goes with an Undo shorter than 10 seconds', () => {
    expect(barNext(bar({ undo: undo('a', -1) }), NOW)).toEqual({ ms: 0, then: 'close' });
    expect(barNext(bar({ undo: undo('a', 0.1) }), NOW)).toEqual({ ms: 6000, then: 'close' });
  });
});

describe("the session's Undo as a page loads", () => {
  it('shows it as the small "Undo" on another page or after a reload', () => {
    expect(undoOnLoad(undo('a'), null, null, NOW)).toBe('small');
  });
  it('leaves the bar as it is when it shows that Undo already (a read of the same page)', () => {
    expect(undoOnLoad(undo('a'), 'a', null, NOW)).toBe('keep');
  });
  it('shows nothing for no Undo, one that is over, or one closed in this tab', () => {
    expect(undoOnLoad(null, null, null, NOW)).toBe('none');
    expect(undoOnLoad(undo('a', -1), null, null, NOW)).toBe('none');
    expect(undoOnLoad(undo('a'), 'a', 'a', NOW)).toBe('none');
  });
  it("shows the next save's Undo although an older one was closed", () => {
    expect(undoOnLoad(undo('b'), null, 'a', NOW)).toBe('small');
  });
});

describe('the Undo closed', () => {
  const store = () => {
    const m = new Map<string, string>();
    return { getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => void m.set(k, v), m };
  };
  it('is kept in the tab, so a reload (a new page) knows it', () => {
    const s = store();
    new ClosedUndo(() => s).close('a');
    expect(s.m.get(CLOSED_ITEM)).toBe('a');
    expect(new ClosedUndo(() => s).token).toBe('a');
  });
  it('works without a storage, and with one that throws', () => {
    const none = new ClosedUndo(() => null);
    none.close('a');
    expect(none.token).toBe('a');
    const bad = new ClosedUndo(() => ({
      getItem: () => {
        throw new Error('blocked');
      },
      setItem: () => {
        throw new Error('blocked');
      },
    }));
    expect(bad.token).toBeNull();
    bad.close('b');
    expect(bad.token).toBe('b');
  });
});
