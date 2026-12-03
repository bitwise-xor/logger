// The logging box's food list (web 75): read once, kept for the session, read again after a food save or past its age.
import { describe, expect, it } from 'vitest';
import { FoodList, MAX_AGE_MS } from './foodlist.js';
import type { SuggestFood } from './suggest.js';

const food = (name: string): SuggestFood => ({ food_id: name.length, name, unit: 'g', words: [], last_amount: null, eaten: 0, last_at: null });

function list(answers: (SuggestFood[] | Error)[]) {
  let t = 0;
  const calls = { n: 0 };
  const fl = new FoodList(
    () => {
      const a = answers[Math.min(calls.n++, answers.length - 1)]!;
      return a instanceof Error ? Promise.reject(a) : Promise.resolve(a);
    },
    () => t,
  );
  return { fl, calls, later: (ms: number) => (t += ms) };
}

describe('the food list', () => {
  it('is read once and kept', async () => {
    const { fl, calls } = list([[food('Oats')]]);
    expect(fl.foods).toBeNull();
    expect((await fl.load())?.map((f) => f.name)).toEqual(['Oats']);
    await fl.load();
    await fl.load();
    expect(calls.n).toBe(1);
    expect(fl.foods?.[0]?.name).toBe('Oats');
  });

  it('asks once while a read is on its way, and says when the list is in', async () => {
    const { fl, calls } = list([[food('Oats')]]);
    const [a, b] = await Promise.all([fl.load(), fl.load()]);
    expect(calls.n).toBe(1);
    expect(a).toBe(b);
  });

  it('is read again after a save that can change the foods, not after others', async () => {
    const { fl, calls } = list([[food('Oats')], [food('Oats'), food('Skyr')]]);
    await fl.load();
    fl.saved('habit');
    fl.saved('water');
    await fl.load();
    expect(calls.n).toBe(1);
    fl.saved('log');
    expect(fl.foods?.length).toBe(1); // the old list serves until the new one is in
    await fl.load();
    expect(calls.n).toBe(2);
    expect(fl.foods?.length).toBe(2);
  });

  it('is read again past its age', async () => {
    const { fl, calls, later } = list([[food('Oats')]]);
    await fl.load();
    later(MAX_AGE_MS - 1);
    await fl.load();
    expect(calls.n).toBe(1);
    later(1);
    await fl.load();
    expect(calls.n).toBe(2);
  });

  it('keeps what it had when a read fails, and tries again next time', async () => {
    const { fl, calls } = list([new Error('down'), [food('Oats')]]);
    expect(await fl.load()).toBeNull();
    expect(fl.foods).toBeNull();
    expect((await fl.load())?.length).toBe(1);
    expect(calls.n).toBe(2);
  });
});
