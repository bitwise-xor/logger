import { door } from '#lib/server/config.js';
import { DoorError } from '#lib/server/door.js';
import { mealPhotoForm, photoHeaders, photoQuery } from '#lib/server/photos.js';
import { answer, failure, signedOut } from '#lib/server/scan.js';
import { renewSession } from '#lib/server/session.js';
import { json } from '@sveltejs/kit';
import type { RequestHandler } from './$types';

/**
 * Meal photos (07.12.2026, src/lib/photos.ts; docs/API.md): the browser asks this app, this app asks the door with the owner's
 * session, so a photo is only ever seen signed in, at logger. (never through Cloudflare, the connector or the AI).
 * GET ?id=&size=full|preview[&save=1]: the JPEG (inline, or as a download with save=1).
 * POST (multipart: day, meal, taken_at, photo, preview; made on the phone, camera.ts mealPhoto): a photo on a meal.
 * DELETE ?id=: the photo deleted for good (the page asks first).
 * The photos pass through in memory and are not kept here.
 */
export const GET: RequestHandler = async ({ locals, cookies, url }) => {
  const session = locals.session;
  if (!session) return signedOut();
  const q = photoQuery(url.searchParams);
  if (!q) return json({ error: 'bad_request', message: 'Not a photo.' }, { status: 400 });
  try {
    const file = await door.getFile('/food/photo', session, { id: q.id, size: q.size }, 'image/jpeg, application/json');
    const headers = photoHeaders(file.contentType, file.disposition, q.save);
    if (!headers) return json({ error: 'unreadable', message: 'The logger answered in a way this page cannot read.' }, { status: 502 });
    renewSession(cookies, session, file.expiresAt);
    return new Response(file.bytes, { status: 200, headers });
  } catch (error) {
    // the door's own 404s for a photo (deleted, or its full file removed after 90 days): not "the door is off"
    if (error instanceof DoorError && (error.code === 'no_photo' || error.code === 'photo_removed')) {
      return json({ error: error.code, message: error.message }, { status: 404, headers: { 'cache-control': 'no-store' } });
    }
    return failure(error);
  }
};

const sameOrigin = (request: Request, url: URL) => {
  const origin = request.headers.get('origin');
  return origin === null || origin === url.origin;
};

export const POST: RequestHandler = async ({ locals, cookies, request, url }) => {
  const session = locals.session;
  if (!session) return signedOut();
  if (!sameOrigin(request, url)) return json({ error: 'forbidden', message: 'Not from this app.' }, { status: 403 });
  let got: FormData;
  try {
    got = await request.formData();
  } catch (error) {
    const e = error as { status?: number; message?: string; cause?: { status?: number } } | null;
    const big = e?.status === 413 || e?.cause?.status === 413 || /limit/i.test(e?.message ?? '');
    return json(
      big ? { error: 'too_large', message: 'The photo is too large.' } : { error: 'bad_request', message: 'Send the photo as a form.' },
      { status: big ? 413 : 400 },
    );
  }
  const checked = mealPhotoForm(got);
  if ('message' in checked) return json({ error: checked.status === 413 ? 'too_large' : 'bad_request', message: checked.message }, { status: checked.status });
  try {
    const { body, expiresAt } = await door.postForm<Record<string, unknown>>('/food/photo', session, checked.form, 30_000);
    renewSession(cookies, session, expiresAt);
    const { v: _v, ...rest } = body;
    return answer(rest);
  } catch (error) {
    return failure(error);
  }
};

export const DELETE: RequestHandler = async ({ locals, cookies, request, url }) => {
  const session = locals.session;
  if (!session) return signedOut();
  if (!sameOrigin(request, url)) return json({ error: 'forbidden', message: 'Not from this app.' }, { status: 403 });
  const id = url.searchParams.get('id') ?? '';
  if (!/^\d{1,12}$/.test(id)) return json({ error: 'bad_request', message: 'Not a photo.' }, { status: 400 });
  try {
    const { body, expiresAt } = await door.post<Record<string, unknown>>('/food/photo/delete', session, { id: Number(id) });
    renewSession(cookies, session, expiresAt);
    const { v: _v, ...rest } = body;
    return answer(rest);
  } catch (error) {
    return failure(error);
  }
};
