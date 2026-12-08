/**
 * Meal photos' server parts (07.12.2026, src/routes/(app)/food/photo/+server.ts): what the browser may ask for, the headers a photo
 * goes back with, and the photo's form checked as the door checks it, so a wrong one is said at once and nothing goes on.
 * Plain TypeScript with no SvelteKit import, so the tests can call it.
 */
import { MAX_PHOTO_BYTES } from '../photos.js';

/** The preview is about 30 KB; the door takes up to 256 KB. */
export const MAX_PREVIEW_BYTES = 256 * 1024;

export interface PhotoQuery {
  id: string;
  size: 'full' | 'preview';
  save: boolean;
}

/** ?id=12&size=preview&save=1 -> what to ask the door for; null for anything else. */
export function photoQuery(q: URLSearchParams): PhotoQuery | null {
  const id = q.get('id') ?? '';
  const size = q.get('size') || 'full';
  if (!/^\d{1,12}$/.test(id) || (size !== 'full' && size !== 'preview')) return null;
  return { id, size, save: q.get('save') === '1' };
}

const NAME = /filename="(meal-\d{4}-\d{2}-\d{2}-\d{1,12}(?:-small)?\.jpg)"/;

/**
 * The headers of a photo handed to the browser: a JPEG only (anything else: null), shown in the page (inline) or saved (save), with
 * the door's file name when it is one of its own. Kept by the browser for a week, for this owner only (private): a photo's address
 * never shows another photo, and a deleted one is not linked any more.
 */
export function photoHeaders(contentType: string | null, disposition: string | null, save: boolean): Record<string, string> | null {
  if (!contentType || contentType.split(';')[0]!.trim().toLowerCase() !== 'image/jpeg') return null;
  const name = NAME.exec(disposition ?? '')?.[1] ?? 'meal.jpg';
  return {
    'content-type': 'image/jpeg',
    'content-disposition': `${save ? 'attachment' : 'inline'}; filename="${name}"`,
    'cache-control': 'private, max-age=604800',
    'x-content-type-options': 'nosniff',
  };
}

/** The browser's form for a meal photo (day, meal, taken_at, photo, preview) as a form for the door, or the words why not. */
export function mealPhotoForm(got: FormData): { form: FormData } | { status: number; message: string } {
  const day = got.get('day');
  const meal = got.get('meal');
  const taken = got.get('taken_at') ?? '';
  if (typeof day !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(day)) return { status: 400, message: 'Which day is the photo for?' };
  if (typeof meal !== 'string' || !/^\d{1,2}$/.test(meal) || meal === '0') return { status: 400, message: 'Which meal is the photo for?' };
  if (typeof taken !== 'string' || taken.length > 40) return { status: 400, message: 'The time the photo was taken is not right.' };
  const form = new FormData();
  form.append('day', day);
  form.append('meal', meal);
  form.append('taken_at', taken);
  for (const [name, most] of [
    ['photo', MAX_PHOTO_BYTES],
    ['preview', MAX_PREVIEW_BYTES],
  ] as const) {
    const files = got.getAll(name).filter((p): p is File => typeof p !== 'string');
    if (files.length !== 1) return { status: 400, message: name === 'photo' ? 'No photo came with the request.' : 'No preview came with the photo.' };
    const f = files[0]!;
    if (f.type !== 'image/jpeg') return { status: 400, message: 'A meal photo must be a JPEG.' };
    if (f.size === 0) return { status: 400, message: 'The photo is empty.' };
    if (f.size > most) return { status: 413, message: name === 'photo' ? 'The photo is too large: at most 8 MB.' : 'The preview is too large.' };
    form.append(name, f, name === 'photo' ? 'meal.jpg' : 'meal-small.jpg');
  }
  return { form };
}
