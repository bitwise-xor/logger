// Meal photos' server parts (07.12.2026): what the browser may ask for, the headers a photo goes back with, and the photo's form
// checked before it goes to the door. The files are a few made-up bytes.
import { describe, expect, it } from 'vitest';
import { mealPhotoForm, photoHeaders, photoQuery } from './photos.js';

const jpeg = (size: number) => new File([new Uint8Array(size).fill(1)], 'x.jpg', { type: 'image/jpeg' });

function form(over: Record<string, string | File | null> = {}): FormData {
  const f = new FormData();
  const fields: Record<string, string | File | null> = { day: '2026-12-07', meal: '2', taken_at: '2026-12-07T07:32:10+01:00', photo: jpeg(2000), preview: jpeg(300), ...over };
  for (const [k, v] of Object.entries(fields)) if (v !== null) f.append(k, v);
  return f;
}

describe('what the browser may ask for', () => {
  it('takes an id and a size, and save', () => {
    expect(photoQuery(new URLSearchParams('id=12'))).toEqual({ id: '12', size: 'full', save: false });
    expect(photoQuery(new URLSearchParams('id=12&size=preview'))).toEqual({ id: '12', size: 'preview', save: false });
    expect(photoQuery(new URLSearchParams('id=12&save=1'))).toEqual({ id: '12', size: 'full', save: true });
  });

  it('refuses anything else', () => {
    for (const q of ['', 'id=', 'id=-1', 'id=1.5', 'id=../x', 'id=1&size=huge', 'id=1234567890123']) expect(photoQuery(new URLSearchParams(q))).toBeNull();
  });
});

describe('the headers a photo goes back with', () => {
  it("is a JPEG shown in the page, with the door's file name, kept by this browser only", () => {
    expect(photoHeaders('image/jpeg', 'inline; filename="meal-2026-12-07-12.jpg"', false)).toEqual({
      'content-type': 'image/jpeg',
      'content-disposition': 'inline; filename="meal-2026-12-07-12.jpg"',
      'cache-control': 'private, max-age=604800',
      'x-content-type-options': 'nosniff',
    });
  });

  it('is a download with save, and a plain name when the door sent another', () => {
    expect(photoHeaders('image/jpeg', 'inline; filename="meal-2026-12-07-12-small.jpg"', true)?.['content-disposition']).toBe(
      'attachment; filename="meal-2026-12-07-12-small.jpg"',
    );
    expect(photoHeaders('image/jpeg', 'inline; filename="../../etc/passwd"', true)?.['content-disposition']).toBe('attachment; filename="meal.jpg"');
    expect(photoHeaders('image/jpeg', null, false)?.['content-disposition']).toBe('inline; filename="meal.jpg"');
  });

  it('is nothing for an answer that is not a JPEG', () => {
    expect(photoHeaders('text/html', null, false)).toBeNull();
    expect(photoHeaders('application/json', null, false)).toBeNull();
    expect(photoHeaders(null, null, false)).toBeNull();
  });
});

describe("the photo's form", () => {
  it('goes on with the fields and the two files', () => {
    const got = mealPhotoForm(form());
    expect('form' in got).toBe(true);
    if (!('form' in got)) return;
    expect([...got.form.keys()]).toEqual(['day', 'meal', 'taken_at', 'photo', 'preview']);
    expect((got.form.get('photo') as File).name).toBe('meal.jpg');
    expect(got.form.get('taken_at')).toBe('2026-12-07T07:32:10+01:00');
  });

  it('says why not', () => {
    const why = (f: FormData) => {
      const got = mealPhotoForm(f);
      return 'message' in got ? [got.status, got.message] : null;
    };
    expect(why(form({ day: 'today' }))).toEqual([400, 'Which day is the photo for?']);
    expect(why(form({ meal: '0' }))).toEqual([400, 'Which meal is the photo for?']);
    expect(why(form({ meal: 'two' }))).toEqual([400, 'Which meal is the photo for?']);
    expect(why(form({ photo: null }))).toEqual([400, 'No photo came with the request.']);
    expect(why(form({ preview: null }))).toEqual([400, 'No preview came with the photo.']);
    expect(why(form({ photo: new File(['x'], 'x.png', { type: 'image/png' }) }))).toEqual([400, 'A meal photo must be a JPEG.']);
    expect(why(form({ photo: jpeg(0) }))).toEqual([400, 'The photo is empty.']);
    expect(why(form({ photo: jpeg(8 * 1024 * 1024 + 1) }))).toEqual([413, 'The photo is too large: at most 8 MB.']);
    expect(why(form({ preview: jpeg(256 * 1024 + 1) }))).toEqual([413, 'The preview is too large.']);
    expect(why(form({ taken_at: 'x'.repeat(41) }))).toEqual([400, 'The time the photo was taken is not right.']);
  });
});
