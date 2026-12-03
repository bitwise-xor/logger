/**
 * The logging box's food list for the suggestions (web 75): read on the box's first focus and kept for the session (the tab),
 * so Today opened again needs no new read. A save that can change the foods or their last amounts (a typed line, an Again chip,
 * an answer, a food row's change, Undo...) marks it old: the next focus reads it again, and the old list serves until the new
 * one is in. After MAX_AGE_MS it is read again anyway (a food added or changed on another page). A read that fails keeps what
 * was there (none at first: no suggestions, nothing said) and is tried again on the next focus.
 * Plain TypeScript, so the unit tests need no browser. Only the browser uses it (the box's focus): the server never fills it.
 */
import type { SuggestFood } from './suggest.js';

export const MAX_AGE_MS = 15 * 60_000;

/** The saves after which the list is read again: they can add a food or change a food's last amount. */
export const FOOD_ACTIONS: ReadonlySet<string> = new Set([
  'log',
  'again',
  'usual',
  'answer',
  'review',
  'held_retry',
  'undo',
  'food_entry',
  'labeladd',
  'lookup',
]);

export class FoodList {
  #foods: SuggestFood[] | null = null;
  #at = 0;
  #old = false;
  #reading: Promise<SuggestFood[] | null> | null = null;

  constructor(
    private read: () => Promise<SuggestFood[]>,
    private now: () => number = Date.now,
  ) {}

  /** The foods as last read, or null before the first read is in. */
  get foods(): SuggestFood[] | null {
    return this.#foods;
  }

  /** The list, read when there is none yet, it is old or past its age; one read at a time. Resolves when that read is in. */
  load(): Promise<SuggestFood[] | null> {
    if (this.#foods && !this.#old && this.now() - this.#at < MAX_AGE_MS) return Promise.resolve(this.#foods);
    if (this.#reading) return this.#reading;
    this.#old = false;
    const reading = this.read().then(
      (foods) => {
        this.#foods = foods;
        this.#at = this.now();
        return foods;
      },
      () => {
        this.#old = true; // tried again on the next focus
        return this.#foods;
      },
    );
    this.#reading = reading.finally(() => (this.#reading = null));
    return this.#reading;
  }

  /** A save went through: when it can change the foods, the next load reads the list again. */
  saved(action: string) {
    if (FOOD_ACTIONS.has(action)) this.#old = true;
  }
}

/** GET /foods/suggest (the door's every active food); anything but a list is an error. */
export async function readSuggestFoods(): Promise<SuggestFood[]> {
  const r = await fetch('/foods/suggest', { headers: { accept: 'application/json' }, cache: 'no-store' });
  if (!r.ok) throw new Error(`foods/suggest: ${r.status}`);
  const j = (await r.json()) as { foods?: unknown } | null;
  if (!Array.isArray(j?.foods)) throw new Error('foods/suggest: no list');
  return j.foods as SuggestFood[];
}

/** The tab's one list. */
export const foodList = new FoodList(readSuggestFoods);
