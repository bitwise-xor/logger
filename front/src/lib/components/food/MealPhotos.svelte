<script lang="ts">
  import PhotoAdd from '#lib/components/food/PhotoAdd.svelte';
  import PhotoViewer from '#lib/components/food/PhotoViewer.svelte';
  import { canAdd, countText, photoHref, removedLine, type MealPhoto } from '#lib/photos.js';

  // Meal photos (07.12.2026, the mockup's first and third screens): a meal's photos as a strip of small previews under its foods, a
  // tap opening one full screen (PhotoViewer), the dashed Add square while the meal has fewer than four (and its day is younger than
  // 90 days), and "2 of 4". A photo whose full file was removed after 90 days shows a larger preview with a line that says so.
  // meal 0: photos on the day whose meals are gone (they can be looked at and deleted, nothing added).
  let {
    photos,
    day,
    today,
    meal,
    label,
    foods = '',
    problem = $bindable(),
  }: { photos: MealPhoto[]; day: string; today: string; meal: number; label: string; foods?: string; problem?: string | null | undefined } = $props();

  let open = $state<number | null>(null);
  const adding = $derived(meal > 0 && canAdd(photos, day, today));
  const old = $derived(photos.filter((p) => !p.full));
</script>

<div class="flex flex-col gap-2" data-meal-photos={meal}>
  <div class="flex flex-wrap items-center gap-2">
    {#each photos as p, i (p.id)}
      <button
        type="button"
        class="block shrink-0 cursor-pointer overflow-hidden rounded-lg border-0 bg-panel2 p-0 {p.full ? 'size-[72px]' : 'size-24'}"
        aria-label="Open photo {i + 1} of {label}"
        onclick={() => (open = i)}
        data-photo={p.id}
      >
        <img src={photoHref(p.id, 'preview')} alt="" loading="lazy" class="size-full object-cover" />
      </button>
    {/each}
    {#if adding}<PhotoAdd {day} {meal} {label} kind="tile" bind:problem />{/if}
    {#if adding || photos.length > 1}<span class="text-xs text-muted" data-photo-count>{countText(photos.length)}</span>{/if}
    {#if old.length && old.length === photos.length}
      <span class="min-w-40 flex-1 text-xs text-muted" data-photo-removed>{removedLine(old[0]!)}</span>
    {/if}
  </div>
  {#if old.length && old.length < photos.length}<span class="text-xs text-muted" data-photo-removed>{removedLine(old[0]!)}</span>{/if}
  {#if problem}<p role="alert" class="m-0 rounded-lg bg-amber-bg px-2.5 py-2 text-[13px] text-amber" data-photo-problem>{problem}</p>{/if}
</div>

<PhotoViewer {photos} bind:index={open} {label} {day} {foods} />
