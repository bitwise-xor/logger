// Meal photos (07.12.2026, web 44): the sizes the phone makes, the time read from the original's EXIF (and nothing else of it), and
// the words of the strip and the full-screen view. Every photo here is a made-up handful of bytes.
import { describe, expect, it } from 'vitest';
import {
  canAdd,
  countText,
  exifTaken,
  fitted,
  isoWithOffset,
  localIso,
  metaLine,
  photoHref,
  removedLine,
  sizeText,
  takenLine,
  withPhotos,
  type MealPhoto,
} from './photos.js';
import { timeline, type Day } from './day.js';
import { foodBlocks, type FoodDay } from './food.js';

const CET = () => 60;

/** A made-up JPEG with an EXIF block: the tags given in IFD0, and DateTimeOriginal in an EXIF IFD when `original` is given. */
function jpegWithExif(opts: { original?: string; dateTime?: string; little?: boolean; gps?: boolean }): ArrayBuffer {
  const le = !!opts.little;
  const bytes: number[] = [];
  const u16 = (v: number) => (le ? [v & 255, v >> 8] : [v >> 8, v & 255]);
  const u32 = (v: number) => (le ? [v & 255, (v >> 8) & 255, (v >> 16) & 255, v >>> 24] : [v >>> 24, (v >> 16) & 255, (v >> 8) & 255, v & 255]);
  const ascii = (s: string) => [...s].map((c) => c.charCodeAt(0)).concat(0);
  // IFD0 at 8: its entries, then the EXIF IFD, then the texts
  const ifd0: [number, number, number, number][] = [];
  if (opts.gps) ifd0.push([0x8825, 4, 1, 0]); // a GPS IFD pointer (never followed)
  if (opts.dateTime) ifd0.push([0x0132, 2, 20, -1]);
  if (opts.original) ifd0.push([0x8769, 4, 1, -2]);
  const ifd0Size = 2 + ifd0.length * 12 + 4;
  const exifAt = 8 + ifd0Size;
  const exifSize = opts.original ? 2 + 12 + 4 : 0;
  let textAt = exifAt + exifSize;
  const texts: number[] = [];
  const dateTimeAt = textAt;
  if (opts.dateTime) {
    texts.push(...ascii(opts.dateTime));
    textAt += 20;
  }
  const originalAt = textAt;
  if (opts.original) texts.push(...ascii(opts.original));
  const tiff = [...(le ? [0x49, 0x49] : [0x4d, 0x4d]), ...u16(42), ...u32(8), ...u16(ifd0.length)];
  for (const [tag, type, count, v] of ifd0) tiff.push(...u16(tag), ...u16(type), ...u32(count), ...u32(v === -1 ? dateTimeAt : v === -2 ? exifAt : v));
  tiff.push(...u32(0));
  if (opts.original) tiff.push(...u16(1), ...u16(0x9003), ...u16(2), ...u32(20), ...u32(originalAt), ...u32(0));
  tiff.push(...texts);
  const app1 = [0x45, 0x78, 0x69, 0x66, 0, 0, ...tiff];
  bytes.push(0xff, 0xd8, 0xff, 0xe0, 0, 4, 0, 0, 0xff, 0xe1, (app1.length + 2) >> 8, (app1.length + 2) & 255, ...app1, 0xff, 0xda, 0, 2, 1, 2, 0xff, 0xd9);
  return new Uint8Array(bytes).buffer;
}

const photo = (over: Partial<MealPhoto> = {}): MealPhoto => ({
  id: 7,
  taken_at: '2026-12-07T07:32:00+01:00',
  width: 3000,
  height: 2250,
  bytes: 1_468_006,
  full: true,
  kept_until: '2027-03-07',
  removed_on: null,
  ...over,
});

describe('the sizes the phone makes', () => {
  it('fits the longest side and never makes a photo larger', () => {
    expect(fitted(4032, 3024, 3000)).toEqual({ width: 3000, height: 2250 });
    expect(fitted(3024, 4032, 3000)).toEqual({ width: 2250, height: 3000 });
    expect(fitted(4032, 3024, 400)).toEqual({ width: 400, height: 300 });
    expect(fitted(1200, 900, 3000)).toEqual({ width: 1200, height: 900 });
    expect(fitted(0, 0, 400)).toEqual({ width: 1, height: 1 });
  });
});

describe('the time the photo was taken', () => {
  it('reads DateTimeOriginal from the EXIF block, in either byte order, with the offset of that time', () => {
    expect(exifTaken(jpegWithExif({ original: '2026:12:07 07:32:10' }), CET)).toBe('2026-12-07T07:32:10+01:00');
    expect(exifTaken(jpegWithExif({ original: '2026:07:01 19:05:00', little: true, gps: true }), () => 120)).toBe('2026-07-01T19:05:00+02:00');
  });

  it('takes DateTime when there is no DateTimeOriginal, and prefers DateTimeOriginal when there are both', () => {
    expect(exifTaken(jpegWithExif({ dateTime: '2026:12:06 13:07:00' }), CET)).toBe('2026-12-06T13:07:00+01:00');
    expect(exifTaken(jpegWithExif({ dateTime: '2026:12:06 13:07:00', original: '2026:12:06 12:58:00' }), CET)).toBe('2026-12-06T12:58:00+01:00');
  });

  it('is null for a photo without one, or one that is not a JPEG or is cut short', () => {
    expect(exifTaken(jpegWithExif({}), CET)).toBeNull();
    expect(exifTaken(new Uint8Array([0x89, 0x50, 0x4e, 0x47]).buffer, CET)).toBeNull();
    expect(exifTaken(new Uint8Array([0xff, 0xd8, 0xff, 0xe0, 0, 4, 0, 0, 0xff, 0xda, 0, 2]).buffer, CET)).toBeNull();
    expect(exifTaken(jpegWithExif({ original: '2026:12:07 07:32:10' }).slice(0, 30), CET)).toBeNull();
    expect(exifTaken(new ArrayBuffer(0), CET)).toBeNull();
  });

  it('turns the EXIF text into local ISO with an offset, and refuses a broken one', () => {
    expect(localIso('2026:12:07 07:32:10', () => -300)).toBe('2026-12-07T07:32:10-05:00');
    expect(localIso('0000:00:00 00:00:00', CET)).toBeNull();
    expect(localIso('yesterday', CET)).toBeNull();
    expect(isoWithOffset(new Date(2026, 11, 7, 7, 5, 9), CET)).toBe('2026-12-07T07:05:09+01:00');
  });
});

describe('the words of the strip and the full-screen view', () => {
  it('says the size and how long the full photo is kept', () => {
    expect(metaLine(photo())).toBe('3000 × 2250 · 1.4 MB · kept until 07.03.2027, then a small preview stays');
    expect(sizeText(840_000)).toBe('820 KB');
    expect(sizeText(10)).toBe('1 KB');
  });

  it('says when an older photo was removed', () => {
    const old = photo({ full: false, bytes: null, kept_until: '2026-12-02', removed_on: '2026-12-02' });
    expect(removedLine(old)).toBe('Small preview only. The full photo was removed on 02.12., 90 days after it was taken.');
    expect(metaLine(old)).toBe(removedLine(old));
  });

  it('counts photos on a folded meal and in the strip', () => {
    expect(withPhotos('3 items', [])).toBe('3 items');
    expect(withPhotos('3 items', [photo()])).toBe('3 items · 1 photo');
    expect(withPhotos('4 items', [photo({ full: false })])).toBe('4 items · 1 preview');
    expect(withPhotos('2 items', [photo(), photo({ full: false })])).toBe('2 items · 2 photos');
    expect(countText(2)).toBe('2 of 4');
    expect(countText(4)).toBe('4 of 4');
    expect(countText(6)).toBe('6 photos');
  });

  it('takes a photo up to four per meal, for a day not 90 days old, never a day ahead', () => {
    expect(canAdd([], '2026-12-07', '2026-12-07')).toBe(true);
    expect(canAdd([1, 2, 3], '2026-12-07', '2026-12-07')).toBe(true);
    expect(canAdd([1, 2, 3, 4], '2026-12-07', '2026-12-07')).toBe(false);
    expect(canAdd([], '2026-09-09', '2026-12-07')).toBe(true); // 89 days
    expect(canAdd([], '2026-09-08', '2026-12-07')).toBe(false); // 90 days: deleted that night
    expect(canAdd([], '2026-12-08', '2026-12-07')).toBe(false);
  });

  it("heads the full-screen view with the day and time it was taken, else the meal's day", () => {
    expect(takenLine(photo(), '2026-12-07')).toBe('Mon 07.12. · 07:32');
    expect(takenLine(photo({ taken_at: null }), '2026-12-06')).toBe('Sun 06.12.');
  });

  it("asks this app for a photo, never the door", () => {
    expect(photoHref(7)).toBe('/food/photo?id=7');
    expect(photoHref(7, 'preview')).toBe('/food/photo?id=7&size=preview');
    expect(photoHref(7, 'full', true)).toBe('/food/photo?id=7&save=1');
  });
});

describe("the meals carry their photos", () => {
  const n = { kcal: 100, protein: 1, fat: 1, carbs: 1 };
  const row = (ref: string, meal: number, at: string) => ({ ref, kind: 'food', meal, at, time_known: true, food: 'Test oats', food_id: 1, amount: 60, unit: 'g', portion_text: null, nutrients: n, note: null });

  it("on Today: a meal's photos on its block, none on the drinks or a door that sends none", () => {
    const d = {
      habits: [],
      rows: [row('f1', 1, '2026-12-07T07:30:00+01:00'), row('f2', 2, '2026-12-07T12:30:00+01:00'), row('f3', 0, '2026-12-07T13:00:00+01:00')],
      energy: { meals: [{ meal: 1, label: 'Meal 1', nutrients: n, photos: [photo()] }, { meal: 2, label: 'Meal 2', nutrients: n }, { meal: 0, label: 'Drinks', nutrients: n, photos: [photo()] }] },
    } as unknown as Day;
    const blocks = timeline(d);
    expect(blocks.map((b) => [b.meal, b.photos.length])).toEqual([[2, 0], [1, 1], [0, 0]]);
  });

  it('on the Food day as well', () => {
    const fd = {
      rows: [row('f1', 1, '2026-12-07T07:30:00+01:00')],
      meals: [{ meal: 1, label: 'Meal 1', nutrients: n, note: null, photos: [photo()], values: null, unknown: null }],
    } as unknown as FoodDay;
    expect(foodBlocks(fd).map((b) => b.photos.map((p) => p.id))).toEqual([[7]]);
  });
});
