/**
 * The answer bar's timing and its Undo (web 81, 03.12.2026). Before, a bar with Undo stayed until the Undo ended (about 15 minutes),
 * came back on every page read, also after it was closed, and followed to every page over the content above the tab bar. Now:
 * - a plain "saved" line goes after 6 seconds; a warning, a question or a bar with more to read stays until it is closed;
 * - a bar with Undo shrinks after 10 seconds to a small "Undo" (with its ×), which lasts as long as the Undo;
 * - after a page read, another page or a reload, the session's Undo is shown as the small one only;
 * - an Undo that was closed stays closed in this tab (the next save's Undo shows again).
 */
import type { Undo } from './day.js';

/** How long a plain "saved" line stays. */
export const QUIET_MS = 6000;
/** How long a bar with Undo stays full before it shrinks to the small "Undo". */
export const SHRINK_MS = 10_000;
/** The tab's storage key of the last Undo closed (one Undo lasts per session, so the last token is enough). */
export const CLOSED_ITEM = 'logger-undo-closed';

type Store = Pick<Storage, 'getItem' | 'setItem'>;

/** The parts of a bar its timing depends on. */
export interface BarTiming {
  tone: 'ok' | 'warning';
  lines: string[];
  undo: Undo | null;
  confirm: unknown;
  small?: boolean;
}

/** What a bar does next: shrink to the small "Undo" or go, after `ms`; null: it stays until closed. */
export function barNext(b: BarTiming, now: number): null | { ms: number; then: 'shrink' | 'close' } {
  if (b.undo) {
    const left = Date.parse(b.undo.expires_at) - now;
    if (!(left > 0)) return { ms: 0, then: 'close' };
    return shrinks(b) && !b.small && left > SHRINK_MS ? { ms: SHRINK_MS, then: 'shrink' } : { ms: left, then: 'close' };
  }
  return b.tone === 'ok' && !b.confirm && !b.lines.length ? { ms: QUIET_MS, then: 'close' } : null;
}

/** Only a plain bar with Undo shrinks; a warning or a question keeps its words until closed. */
const shrinks = (b: BarTiming) => b.tone === 'ok' && !b.confirm;

/**
 * The session's Undo as a page loads (a reload, another page, a read of the same page): `none` (none, over, or closed in this tab),
 * `keep` (the bar shows it already: a read leaves it as it is), or `small` (shown as the small "Undo").
 */
export function undoOnLoad(undo: Undo | null, shown: string | null, closed: string | null, now: number): 'none' | 'keep' | 'small' {
  if (!undo || !(Date.parse(undo.expires_at) > now) || undo.token === closed) return 'none';
  return undo.token === shown ? 'keep' : 'small';
}

/** The Undo closed last in this tab: kept in the tab's storage (when the browser allows it), so it stays closed after a reload. */
export class ClosedUndo {
  #token: string | null = null;
  #read = false;

  constructor(private storage: () => Store | null) {}

  get token(): string | null {
    if (!this.#read) {
      this.#read = true;
      try {
        this.#token = this.storage()?.getItem(CLOSED_ITEM) ?? null;
      } catch {
        this.#token = null;
      }
    }
    return this.#token;
  }

  close(token: string) {
    this.#read = true;
    this.#token = token;
    try {
      this.storage()?.setItem(CLOSED_ITEM, token);
    } catch {
      // a blocked storage: closed for this page's life only
    }
  }
}

/** The tab's one ClosedUndo, shared by every page's answer bar. */
export const closedUndo = new ClosedUndo(() => {
  try {
    return typeof sessionStorage === 'undefined' ? null : sessionStorage;
  } catch {
    return null;
  }
});
