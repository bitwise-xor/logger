/**
 * Meal photos, step 1 (07.12.2026, web 44; the mockup "Meal photos" the owner approved that day): a photo on a meal as a memory aid,
 * up to four per meal. The plain rules, so the tests need no browser: the sizes the phone makes, the time the photo was taken (read
 * from the original's EXIF before the canvas drops it), and the words the strip and the full-screen view show. The browser part
 * (the canvas) is in camera.ts (mealPhoto); the strip and the view are components/food/MealPhotos.svelte and PhotoViewer.svelte; the
 * browser asks this app's /food/photo (src/routes/(app)/food/photo/+server.ts), which asks the door (docs/API.md).
 *
 * The phone re-encodes every photo through a canvas before it is sent: the longest side at most 3000 px, JPEG 0.88, and a preview of
 * 400 px. A canvas keeps no EXIF, so the photo's location never leaves the phone.
 */
import { dayOf, hm } from './format.js';

/** A meal photo as the door sends it on a meal (GET /day's energy.meals, GET /food/day's meals and day_photos). */
export interface MealPhoto {
  id: number;
  /** When it was taken (the phone's clock, ISO with offset); null when the phone did not say. */
  taken_at: string | null;
  width: number;
  height: number;
  /** The full photo's size in bytes; null once it was removed. */
  bytes: number | null;
  /** Whether the full photo is still kept (false: the small preview only). */
  full: boolean;
  /** The day the full photo is deleted (yyyy-mm-dd); the preview stays. */
  kept_until: string;
  /** The day it was deleted, or null. */
  removed_on: string | null;
}

export const MAX_PER_MEAL = 4;
export const KEEP_DAYS = 90;
/** The full photo's longest side and JPEG quality (the owner, 07.12.2026: sharp enough to share). */
export const FULL_SIDE = 3000;
export const FULL_QUALITY = 0.88;
/** The preview's longest side and quality (about 30 KB). */
export const PREVIEW_SIDE = 400;
export const PREVIEW_QUALITY = 0.8;
/** The door takes at most 8 MB for the full photo. */
export const MAX_PHOTO_BYTES = 8 * 1024 * 1024;

/** The size a photo is drawn at: at most `most` px on its longest side, never larger than it was (as scan.ts shrunkSize). */
export function fitted(width: number, height: number, most: number): { width: number; height: number } {
  const s = Math.min(1, most / Math.max(width, height, 1));
  return { width: Math.max(1, Math.round(width * s)), height: Math.max(1, Math.round(height * s)) };
}

/** This app's address of a photo: the full one or its preview; `save` asks for it as a download. */
export function photoHref(id: number, size: 'full' | 'preview' = 'full', save = false): string {
  return `/food/photo?id=${id}${size === 'preview' ? '&size=preview' : ''}${save ? '&save=1' : ''}`;
}

/** "1.4 MB", "820 KB". */
export function sizeText(bytes: number): string {
  if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  return `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

/** "07.03.2027" from "2027-03-07". */
export const dateText = (iso: string) => {
  const [y, m, d] = iso.slice(0, 10).split('-');
  return `${d}.${m}.${y}`;
};

/** "02.12." from "2026-12-02". */
export const shortDate = (iso: string) => {
  const [, m, d] = iso.slice(0, 10).split('-');
  return `${d}.${m}.`;
};

/** The full-screen view's line under the photo: "3000 × 2250 · 1.4 MB · kept until 07.03.2027, then a small preview stays". */
export function metaLine(p: MealPhoto): string {
  if (!p.full) return removedLine(p);
  return `${p.width} × ${p.height}${p.bytes ? ` · ${sizeText(p.bytes)}` : ''} · kept until ${dateText(p.kept_until)}, then a small preview stays`;
}

/** An older photo's line: "Small preview only. The full photo was removed on 02.12., 90 days after it was taken." */
export function removedLine(p: Pick<MealPhoto, 'removed_on' | 'kept_until'>): string {
  return `Small preview only. The full photo was removed on ${shortDate(p.removed_on ?? p.kept_until)}, ${KEEP_DAYS} days after it was taken.`;
}

/** The strip's count: "2 of 4". */
/** "2 of 4"; two meals that merged can have more than four between them: "6 photos". */
export const countText = (n: number) => (n > MAX_PER_MEAL ? `${n} photos` : `${n} of ${MAX_PER_MEAL}`);

/** A folded meal's line: "3 items · 1 photo" (or "1 preview" when only previews are left). */
export function withPhotos(items: string, photos: Pick<MealPhoto, 'full'>[]): string {
  if (!photos.length) return items;
  const word = photos.every((p) => !p.full) ? 'preview' : 'photo';
  return `${items} · ${photos.length} ${word}${photos.length === 1 ? '' : 's'}`;
}

/** Whether a photo can still be added to a meal of this day: up to four, and only while a full photo of the day would be kept. */
export function canAdd(photos: unknown[], day: string, today: string): boolean {
  if (photos.length >= MAX_PER_MEAL || day > today) return false;
  return daysBetween(day, today) < KEEP_DAYS;
}

function daysBetween(a: string, b: string): number {
  return Math.round((Date.parse(`${b.slice(0, 10)}T12:00:00Z`) - Date.parse(`${a.slice(0, 10)}T12:00:00Z`)) / 86_400_000);
}

/** The full-screen view's heading under the meal's name: "Mon 07.12. · 07:32" (the time it was taken), or the day alone. */
export function takenLine(p: Pick<MealPhoto, 'taken_at'>, day: string): string {
  return p.taken_at ? `${dayOf(p.taken_at.slice(0, 10))} · ${hm(p.taken_at)}` : dayOf(day);
}

/** The file name a shared or saved photo gets: "meal-2026-12-07-1.jpg". */
export const fileName = (day: string, id: number) => `meal-${day.slice(0, 10)}-${id}.jpg`;

// ---- the time it was taken ----------------------------------------------------------------------------------------------------

/**
 * The time a JPEG was taken, from its EXIF (DateTimeOriginal, else DateTime), as the phone's local time with its offset
 * ("2026-12-07T07:32:10+01:00"); null when it has none or it cannot be read. Only this one field is read; the rest of the EXIF
 * (the location among it) is never looked at and is not sent: the canvas drops it.
 */
export function exifTaken(buf: ArrayBuffer, zoneOf: (local: Date) => number = (d) => -d.getTimezoneOffset()): string | null {
  const v = new DataView(buf);
  if (v.byteLength < 4 || v.getUint16(0) !== 0xffd8) return null;
  let i = 2;
  while (i + 4 <= v.byteLength) {
    if (v.getUint8(i) !== 0xff) return null;
    const marker = v.getUint8(i + 1);
    if (marker === 0xda || marker === 0xd9) return null; // the image data: no EXIF before it
    const len = v.getUint16(i + 2);
    if (len < 2) return null;
    if (marker === 0xe1 && i + 10 <= v.byteLength && v.getUint32(i + 4) === 0x45786966 && v.getUint16(i + 8) === 0) {
      return fromTiff(v, i + 10, Math.min(v.byteLength, i + 2 + len), zoneOf);
    }
    i += 2 + len;
  }
  return null;
}

function fromTiff(v: DataView, start: number, end: number, zoneOf: (local: Date) => number): string | null {
  if (start + 8 > end) return null;
  const order = v.getUint16(start);
  if (order !== 0x4949 && order !== 0x4d4d) return null;
  const le = order === 0x4949;
  const u16 = (o: number) => (o + 2 <= end ? v.getUint16(o, le) : NaN);
  const u32 = (o: number) => (o + 4 <= end ? v.getUint32(o, le) : NaN);
  const text = (o: number) => {
    let s = '';
    for (let k = 0; k < 19 && o + k < end; k++) s += String.fromCharCode(v.getUint8(o + k));
    return s;
  };
  /** The entries of the directory at offset `ifd` (from the TIFF start): tag -> the value's offset (from the TIFF start). */
  const entries = (ifd: number): Map<number, number> => {
    const out = new Map<number, number>();
    const at = start + ifd;
    const n = u16(at);
    if (!Number.isFinite(n)) return out;
    for (let k = 0; k < n && k < 200; k++) {
      const e = at + 2 + k * 12;
      const tag = u16(e);
      if (!Number.isFinite(tag)) break;
      out.set(tag, u32(e + 8));
    }
    return out;
  };
  const ifd0 = entries(u32(start + 4));
  let raw: string | null = null;
  const exifAt = ifd0.get(0x8769);
  if (exifAt !== undefined && Number.isFinite(exifAt)) {
    const off = entries(exifAt).get(0x9003);
    if (off !== undefined && Number.isFinite(off)) raw = text(start + off);
  }
  if (!raw) {
    const off = ifd0.get(0x0132);
    if (off !== undefined && Number.isFinite(off)) raw = text(start + off);
  }
  return raw ? localIso(raw, zoneOf) : null;
}

/** "2026:12:07 07:32:10" (EXIF, the phone's local time) -> "2026-12-07T07:32:10+01:00" with this browser's offset at that time. */
export function localIso(exif: string, zoneOf: (local: Date) => number = (d) => -d.getTimezoneOffset()): string | null {
  const m = /^(\d{4}):(\d{2}):(\d{2}) (\d{2}):(\d{2}):(\d{2})/.exec(exif);
  if (!m) return null;
  const [, y, mo, d, h, mi, s] = m;
  const local = new Date(+y!, +mo! - 1, +d!, +h!, +mi!, +s!);
  if (Number.isNaN(local.getTime()) || +y! < 2000) return null;
  return `${y}-${mo}-${d}T${h}:${mi}:${s}${offsetText(zoneOf(local))}`;
}

/** A moment as local ISO with the browser's offset ("2026-12-07T07:32:10+01:00"): the time sent when the photo has no EXIF time. */
export function isoWithOffset(t: Date, zoneOf: (local: Date) => number = (d) => -d.getTimezoneOffset()): string {
  const p = (x: number) => String(x).padStart(2, '0');
  return `${t.getFullYear()}-${p(t.getMonth() + 1)}-${p(t.getDate())}T${p(t.getHours())}:${p(t.getMinutes())}:${p(t.getSeconds())}${offsetText(zoneOf(t))}`;
}

function offsetText(minutes: number): string {
  const sign = minutes < 0 ? '-' : '+';
  const a = Math.abs(minutes);
  return `${sign}${String(Math.floor(a / 60)).padStart(2, '0')}:${String(a % 60).padStart(2, '0')}`;
}
