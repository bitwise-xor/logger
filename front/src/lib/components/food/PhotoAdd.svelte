<script lang="ts">
  import { mealPhoto } from '#lib/camera.js';
  import { invalidateAll } from '$app/navigation';

  // Meal photos (07.12.2026, src/lib/photos.ts): the camera button of a meal. A tap opens the phone's camera or its photo library
  // (no `capture`, so the phone offers both); the photo is made ready on the phone (camera.ts mealPhoto: 3000 px, a preview, no
  // location) and goes to the meal at once, then the page reads its day again. `tile`: the strip's dashed "Add" square (72 px);
  // `icon`: a 44 px button on a folded meal's line; `line`: a quiet "Add photo" under a meal's foods (as "Add note"). What went wrong
  // goes to `problem`, which the meal shows under its line.
  let {
    day,
    meal,
    label,
    kind = 'icon',
    problem = $bindable(),
  }: { day: string; meal: number; label: string; kind?: 'tile' | 'icon' | 'line'; problem?: string | null | undefined } = $props();

  const look = {
    tile: 'size-[72px] flex-col gap-0.5 rounded-lg border border-dashed border-line bg-panel2 text-xs text-text hover:bg-panel',
    icon: 'size-11 rounded-lg border border-line bg-panel2 text-text hover:bg-panel',
    line: 'min-h-11 gap-1 px-1 text-[13px] font-medium tracking-normal text-muted normal-case hover:text-text desktop:min-h-8',
  };

  let busy = $state(false);

  async function pick(e: Event & { currentTarget: HTMLInputElement }) {
    const input = e.currentTarget;
    const file = input.files?.[0];
    input.value = '';
    if (!file || busy) return;
    busy = true;
    problem = null;
    try {
      const made = await mealPhoto(file);
      const body = new FormData();
      body.append('day', day);
      body.append('meal', String(meal));
      body.append('taken_at', made.takenAt);
      body.append('photo', made.photo, 'meal.jpg');
      body.append('preview', made.preview, 'meal-small.jpg');
      let res: Response;
      try {
        res = await fetch('/food/photo', { method: 'POST', body, credentials: 'same-origin', cache: 'no-store' });
      } catch {
        problem = 'The photo did not go through: no connection. Try again.';
        return;
      }
      const j = (await res.json().catch(() => null)) as { outcome?: string; reason?: string; message?: string } | null;
      if (!res.ok || !j) problem = j?.message ?? 'The photo did not go through. Try again.';
      else if (j.outcome === 'rejected') problem = j.reason ?? 'The photo was not added.';
      else await invalidateAll();
    } catch (err) {
      problem = err instanceof Error ? err.message : 'The photo could not be made ready here.';
    } finally {
      busy = false;
    }
  }
</script>

<label
  class="relative inline-flex shrink-0 cursor-pointer items-center justify-center {look[kind]} {busy ? 'opacity-60' : ''}"
  title="Add a photo"
  data-photo-add={meal}
>
  {#if busy}
    <svg width={kind === 'line' ? 15 : 20} height={kind === 'line' ? 15 : 20} viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true" class="animate-spin"
      ><path d="M12 3a9 9 0 1 0 9 9"></path></svg
    >
  {:else}
    <svg width={kind === 'line' ? 15 : 20} height={kind === 'line' ? 15 : 20} viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" aria-hidden="true"
      ><path d="M4 8h3l2-3h6l2 3h3v11H4z"></path><circle cx="12" cy="13" r="3.5"></circle></svg
    >
  {/if}
  {#if kind === 'tile'}<span class="text-muted">{busy ? 'Adding' : 'Add'}</span>{/if}
  {#if kind === 'line'}<span>{busy ? 'Adding photo…' : 'Add photo'}</span>{/if}
  <input class="sr-only" type="file" accept="image/*" disabled={busy} onchange={pick} aria-label={busy ? `Adding a photo to ${label}…` : `Add a photo to ${label}`} />
</label>
