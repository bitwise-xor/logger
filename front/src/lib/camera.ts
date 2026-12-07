/**
 * The scan sheet's browser parts (deploy 90), as app.'s (core/app/static/app.js setupScan and shrink): the barcode reader, the
 * zxing library of app. (static/zxing.min.js, Apache 2.0, LICENSE-zxing.txt beside it) loaded on first use from this app, reading
 * EAN-13, EAN-8, UPC-A and UPC-E from the back camera; and a photo made smaller before it is sent. Since 07.12.2026 also a meal
 * photo made ready on the phone (mealPhoto). Browser only.
 */
import { exifTaken, fitted, FULL_QUALITY, FULL_SIDE, isoWithOffset, MAX_PHOTO_BYTES, PREVIEW_QUALITY, PREVIEW_SIDE } from './photos.js';
import { shrunkSize } from './scan.js';

interface ZXingReader {
  decodeFromConstraints(c: MediaStreamConstraints, video: HTMLVideoElement, cb: (res: { getText(): string } | null) => void): Promise<unknown>;
  reset(): void;
}
interface ZXingLib {
  BrowserMultiFormatReader: new (hints: Map<unknown, unknown>) => ZXingReader;
  DecodeHintType: { POSSIBLE_FORMATS: unknown };
  BarcodeFormat: Record<'EAN_13' | 'EAN_8' | 'UPC_A' | 'UPC_E', unknown>;
}
declare global {
  interface Window {
    ZXing?: ZXingLib;
  }
}

let loading: Promise<ZXingLib> | null = null;

/** The zxing library, loaded once (a script of this app: the CSP allows 'self'). */
function library(): Promise<ZXingLib> {
  if (window.ZXing) return Promise.resolve(window.ZXing);
  loading ??= new Promise<ZXingLib>((ok, bad) => {
    const s = document.createElement('script');
    s.src = '/zxing.min.js';
    s.onload = () => (window.ZXing ? ok(window.ZXing) : bad(new Error('the scanner did not load')));
    s.onerror = () => {
      loading = null;
      bad(new Error('the scanner did not load'));
    };
    document.head.append(s);
  });
  return loading;
}

/** Why the camera did not start, in plain words. */
export function cameraProblem(e: unknown): string {
  const name = (e as { name?: string })?.name;
  if (name === 'NotAllowedError' || name === 'SecurityError') return 'The camera is not allowed for this app: type the digits instead.';
  if (name === 'NotFoundError' || name === 'OverconstrainedError') return 'No camera here: type the digits.';
  return 'The camera did not start: type the digits instead.';
}

export const hasCamera = () => typeof navigator !== 'undefined' && !!navigator.mediaDevices?.getUserMedia;

/**
 * The back camera into the video, reading barcodes until stop() (or the first code: onCode gets it once, and the camera stops).
 * Rejects when the camera does not start (cameraProblem says why).
 */
export async function startScanner(video: HTMLVideoElement, onCode: (code: string) => void): Promise<() => void> {
  const Z = await library();
  const hints = new Map();
  hints.set(Z.DecodeHintType.POSSIBLE_FORMATS, [Z.BarcodeFormat.EAN_13, Z.BarcodeFormat.EAN_8, Z.BarcodeFormat.UPC_A, Z.BarcodeFormat.UPC_E]);
  const reader = new Z.BrowserMultiFormatReader(hints);
  let stopped = false;
  const stop = () => {
    if (stopped) return;
    stopped = true;
    try {
      reader.reset();
    } catch {
      /* already stopped */
    }
    const s = video.srcObject as MediaStream | null;
    s?.getTracks().forEach((t) => t.stop());
    video.srcObject = null;
  };
  try {
    await reader.decodeFromConstraints({ video: { facingMode: 'environment' } }, video, (res) => {
      if (res && !stopped) {
        const code = res.getText();
        stop();
        onCode(code);
      }
    });
  } catch (e) {
    stop();
    throw e;
  }
  return stop;
}

/**
 * A photo made smaller (at most 1600 px, JPEG 0.85), as app.'s shrink: faster on mobile data, and a format the reader takes (an
 * iPhone's HEIC comes out as JPEG). If the browser cannot open it, it is sent as it is.
 */
export async function shrink(file: Blob): Promise<Blob> {
  let img: ImageBitmap;
  try {
    img = await createImageBitmap(file);
  } catch {
    return file;
  }
  const { width, height } = shrunkSize(img.width, img.height);
  const c = document.createElement('canvas');
  c.width = width;
  c.height = height;
  c.getContext('2d')?.drawImage(img, 0, 0, width, height);
  img.close();
  return new Promise((ok) => c.toBlob((b) => ok(b ?? file), 'image/jpeg', 0.85));
}

/** A meal photo ready to send (07.12.2026, src/lib/photos.ts): the full JPEG, its preview, and when it was taken. */
export interface MealPhotoFiles {
  photo: Blob;
  preview: Blob;
  takenAt: string;
}

/** A canvas drawn from the picture at `size`, as a JPEG blob; null when the browser makes none. */
function encode(img: ImageBitmap, size: { width: number; height: number }, quality: number): Promise<Blob | null> {
  const c = document.createElement('canvas');
  c.width = size.width;
  c.height = size.height;
  const g = c.getContext('2d');
  if (!g) return Promise.resolve(null);
  g.imageSmoothingQuality = 'high';
  g.drawImage(img, 0, 0, size.width, size.height);
  return new Promise((ok) => c.toBlob((b) => ok(b), 'image/jpeg', quality));
}

/**
 * A meal photo made on the phone (07.12.2026): drawn through a canvas at most 3000 px on its longest side (JPEG 0.88) and as a
 * preview of 400 px, so the original's EXIF (its location among it) is never sent; an iPhone's HEIC comes out as JPEG. The time it
 * was taken is read from the original first (DateTimeOriginal), else the file's own time. Unlike `shrink`, a photo the browser
 * cannot open is never sent as it is (it would carry its location): it throws, and the strip says why.
 */
export async function mealPhoto(file: File): Promise<MealPhotoFiles> {
  let taken: string | null = null;
  try {
    // the EXIF block is at the start of the file: 256 KB is plenty
    taken = exifTaken(await file.slice(0, 256 * 1024).arrayBuffer());
  } catch {
    taken = null;
  }
  let img: ImageBitmap;
  try {
    img = await createImageBitmap(file, { imageOrientation: 'from-image' });
  } catch {
    throw new Error('This photo could not be opened here. Try another one, or take it again.');
  }
  try {
    const photo = await encode(img, fitted(img.width, img.height, FULL_SIDE), FULL_QUALITY);
    const preview = await encode(img, fitted(img.width, img.height, PREVIEW_SIDE), PREVIEW_QUALITY);
    if (!photo || !preview) throw new Error('This photo could not be made ready here. Try again.');
    if (photo.size > MAX_PHOTO_BYTES) throw new Error('The photo is too large even after making it smaller.');
    return { photo, preview, takenAt: taken ?? isoWithOffset(new Date(file.lastModified || Date.now())) };
  } finally {
    img.close();
  }
}
