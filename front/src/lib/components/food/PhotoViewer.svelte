<script lang="ts">
  import { fileName, metaLine, photoHref, takenLine, type MealPhoto } from '#lib/photos.js';
  import { invalidateAll } from '$app/navigation';

  // Meal photos (07.12.2026, the mockup's second screen): one photo of a meal full screen, with the meal's name and when it was taken,
  // which of how many, its size and how long it is kept, and Share (the phone's share sheet with the file: Web Share API), Save (a
  // download) and Delete (asked first: a deleted photo cannot be brought back). A swipe, the arrows or the arrow keys go to the
  // meal's other photos. A photo whose full file was removed after 90 days shows its small preview and Delete only.
  let {
    photos,
    index = $bindable(null),
    label,
    day,
    foods,
  }: { photos: MealPhoto[]; index?: number | null; label: string; day: string; foods: string } = $props();

  let dialog = $state<HTMLDialogElement>();
  let asking = $state(false);
  let busy = $state(false);
  let problem = $state<string | null>(null);
  let loaded = $state<number | null>(null); // the id whose full photo is on screen: its preview underneath is hidden
  // the full photo as a file, fetched as soon as it is shown, so Share can hand it over within the tap (Safari asks for that)
  const files = new Map<number, File>();

  const at = $derived(index === null ? null : Math.min(index, photos.length - 1));
  const p = $derived(at === null || at < 0 ? null : (photos[at] ?? null));

  $effect(() => {
    if (p && dialog && !dialog.open) dialog.showModal();
    if (!p && dialog?.open) dialog.close();
  });
  $effect(() => {
    if (p?.full) void fileOf(p).catch(() => null);
  });

  async function fileOf(x: MealPhoto): Promise<File> {
    const had = files.get(x.id);
    if (had) return had;
    const r = await fetch(photoHref(x.id), { credentials: 'same-origin' });
    if (!r.ok) throw new Error('The photo could not be loaded.');
    const f = new File([await r.blob()], fileName(day, x.id), { type: 'image/jpeg' });
    files.set(x.id, f);
    return f;
  }

  function go(step: number) {
    if (at === null || photos.length < 2) return;
    index = (at + step + photos.length) % photos.length;
    asking = false;
    problem = null;
  }

  function closed() {
    index = null;
    asking = false;
    problem = null;
  }

  async function share() {
    if (!p) return;
    problem = null;
    try {
      const f = files.get(p.id) ?? (await fileOf(p));
      if (!navigator.canShare?.({ files: [f] })) {
        problem = 'This browser cannot share a photo: use Save.';
        return;
      }
      await navigator.share({ files: [f], title: label });
    } catch (e) {
      const name = (e as { name?: string })?.name;
      if (name === 'AbortError') return; // the share sheet was closed
      problem = name === 'NotAllowedError' ? 'Tap Share once more.' : 'The photo could not be shared. Try Save.';
    }
  }

  async function remove() {
    if (!p) return;
    busy = true;
    problem = null;
    try {
      const r = await fetch(`/food/photo?id=${p.id}`, { method: 'DELETE', credentials: 'same-origin', cache: 'no-store' });
      const j = (await r.json().catch(() => null)) as { outcome?: string; reason?: string; message?: string } | null;
      if (!r.ok || !j || (j.outcome !== 'changed' && j.outcome !== 'rejected')) {
        problem = j?.message ?? 'The photo was not deleted. Try again.';
        return;
      }
      files.delete(p.id);
      asking = false;
      const left = photos.length - 1;
      if (left <= 0) dialog?.close();
      else if (at !== null && at >= left) index = left - 1;
      await invalidateAll();
    } catch {
      problem = 'The photo was not deleted: no connection. Try again.';
    } finally {
      busy = false;
    }
  }

  let startX = 0;
  const touchStart = (e: TouchEvent) => (startX = e.touches[0]?.clientX ?? 0);
  function touchEnd(e: TouchEvent) {
    const dx = (e.changedTouches[0]?.clientX ?? startX) - startX;
    if (Math.abs(dx) > 50) go(dx < 0 ? 1 : -1);
  }
  function key(e: KeyboardEvent) {
    if (e.key === 'ArrowRight') go(1);
    if (e.key === 'ArrowLeft') go(-1);
  }

  const btn =
    'inline-flex min-h-12 cursor-pointer items-center justify-center gap-2 rounded-[10px] px-4 text-[15px] font-medium no-underline disabled:opacity-60';
  const dark = 'border border-white/15 bg-[#1b1d21] text-white';
  const round = 'flex size-11 shrink-0 cursor-pointer items-center justify-center rounded-full border-0 bg-[#1b1d21] text-white';
</script>

<!-- Always dark, as a photo viewer is (the mockup): the photo stands out whatever the app's theme. -->
<dialog
  bind:this={dialog}
  onclose={closed}
  onkeydown={key}
  aria-label="{label}, photo {(at ?? 0) + 1} of {photos.length}"
  class="m-0 h-dvh max-h-none w-full max-w-none border-0 bg-black p-0 text-white backdrop:bg-black"
  data-photo-viewer
>
  {#if p}
    <div class="mx-auto flex h-full max-w-[900px] flex-col">
      <div class="flex items-center gap-2 px-3 pt-[calc(12px+env(safe-area-inset-top))] pb-2">
        <button type="button" class={round} aria-label="Close" onclick={() => dialog?.close()} data-photo-close>
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M6 6l12 12M18 6L6 18"></path></svg>
        </button>
        <div class="flex min-w-0 flex-1 flex-col items-center">
          <strong class="font-semibold">{label}</strong>
          <span class="num text-xs text-white/65">{takenLine(p, day)}</span>
        </div>
        <span class="num w-11 text-center text-[13px] text-white/65">{(at ?? 0) + 1} / {photos.length}</span>
      </div>

      <div class="relative flex min-h-0 flex-1 items-center justify-center" ontouchstart={touchStart} ontouchend={touchEnd} role="presentation">
        <!-- the preview first (it is there at once), the full photo over it as it comes -->
        {#if !p.full || loaded !== p.id}
          <img src={photoHref(p.id, 'preview')} alt="" class="absolute inset-0 m-auto size-full object-contain {p.full ? 'blur-[2px]' : ''}" />
        {/if}
        {#if p.full}
          {#key p.id}
            <img src={photoHref(p.id)} alt="{label}, photo {(at ?? 0) + 1}" class="relative max-h-full max-w-full object-contain" onload={() => (loaded = p.id)} data-photo-full />
          {/key}
        {/if}
        {#if photos.length > 1}
          <button type="button" class="{round} absolute top-1/2 left-2 -translate-y-1/2 max-tablet:hidden" aria-label="Photo before" onclick={() => go(-1)}>‹</button>
          <button type="button" class="{round} absolute top-1/2 right-2 -translate-y-1/2 max-tablet:hidden" aria-label="Next photo" onclick={() => go(1)}>›</button>
        {/if}
      </div>

      {#if photos.length > 1}
        <div class="flex justify-center gap-1.5 py-2.5" aria-hidden="true">
          {#each photos as x, i (x.id)}<span class="size-2 rounded-full {i === at ? 'bg-white' : 'bg-white/30'}"></span>{/each}
        </div>
      {/if}

      <div class="flex flex-col gap-1 px-4 pt-1 pb-2">
        {#if foods}<span class="text-[13px] break-words">{foods}</span>{/if}
        <span class="text-xs text-white/65" data-photo-meta>{metaLine(p)}</span>
        {#if problem}<p role="alert" class="m-0 rounded-lg bg-amber-bg px-2.5 py-2 text-[13px] text-amber" data-photo-problem>{problem}</p>{/if}
      </div>

      <div class="px-4 pt-2 pb-[calc(20px+env(safe-area-inset-bottom))]">
        {#if asking}
          <div class="flex flex-col gap-2" role="group" aria-label="Delete this photo?">
            <span class="text-[15px]">Delete this photo? It cannot be brought back.</span>
            <div class="grid grid-cols-2 gap-2">
              <button type="button" class="{btn} border-0 bg-[#f39a8a] text-black" disabled={busy} onclick={remove} data-photo-delete-yes>{busy ? 'Deleting…' : 'Yes, delete'}</button>
              <button type="button" class="{btn} {dark}" disabled={busy} onclick={() => (asking = false)}>Cancel</button>
            </div>
          </div>
        {:else}
          <div class="grid gap-2 {p.full ? 'grid-cols-3' : 'grid-cols-1'}">
            {#if p.full}
              <button type="button" class="{btn} border-0 bg-white text-black" onclick={share} data-photo-share>
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M12 3v12M7 8l5-5 5 5M5 13v7h14v-7"></path></svg>Share
              </button>
              <a class="{btn} {dark}" href={photoHref(p.id, 'full', true)} download={fileName(day, p.id)} data-photo-save>
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M12 4v11M7 10l5 5 5-5M5 20h14"></path></svg>Save
              </a>
            {/if}
            <button type="button" class="{btn} border border-white/15 bg-[#1b1d21] text-[#f39a8a]" onclick={() => (asking = true)} data-photo-delete>
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M5 7h14M10 7V4h4v3M7 7l1 13h8l1-13"></path></svg>Delete
            </button>
          </div>
        {/if}
      </div>
    </div>
  {/if}
</dialog>
