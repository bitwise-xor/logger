<script lang="ts">
  import FoodEditor from '#lib/components/food/FoodEditor.svelte';
  import MealPhotos from '#lib/components/food/MealPhotos.svelte';
  import PhotoAdd from '#lib/components/food/PhotoAdd.svelte';
  import { canAdd, photoHref, withPhotos } from '#lib/photos.js';
  import { timeline, type Cols, type Day, type Line } from '#lib/day.js';
  import { getToday } from '#lib/today.svelte.js';
  import { itemsText, mealOpen } from '#lib/todaylayout.js';

  let { day }: { day: Day } = $props();

  const today = getToday();
  const blocks = $derived(timeline(day));
  // The phone layout of 04.12.2026 (idea 3): on phones and tablets each meal is one line (its name, how many foods, its kcal) that
  // opens its rows; a meal with a row just added or open opens by itself (src/lib/todaylayout.ts). The PC shows every row.
  let chosen = $state<Record<string, boolean>>({});
  // Meal photos (07.12.2026, the mockup "Meal photos"): an open meal shows its photos as a strip under its foods; a folded meal's line
  // shows its first photo small, or a camera button when it has none. What went wrong with a photo, per meal.
  let problems = $state<Record<string, string | null>>({});
  /** "Oats 60 g · Milk 200 ml": the meal's foods, under its photo full screen. */
  const foodsOf = (b: (typeof blocks)[number]) => b.lines.map((l) => `${l.name} ${l.amount}`.trim()).join(' · ');

  // Deploy 117: a meal's totals and its foods' numbers in the same four columns (protein, fat, carbs, kcal), right-aligned. The
  // widths are set once on the section (--cn a gram column, --ck the kcal one, --cg the gap between them, --ct the time) and the
  // meal's line leaves on its right what a row's border and padding take (1 + 8 px on phones, 1 + 12 px on the PC), so the columns
  // stand under each other. Phones (375 px): the name keeps about 120 px and wraps; "C 136" and "1,234 kcal" fit their columns.
  const cols = 'grid shrink-0 grid-cols-[var(--cn)_var(--cn)_var(--cn)_var(--ck)] gap-x-[var(--cg)] text-right *:justify-self-end *:whitespace-nowrap';
  const line = 'grid w-full grid-cols-[var(--ct)_minmax(0,1fr)_auto] items-baseline content-center gap-x-1.5 desktop:gap-x-3';
</script>

{#snippet cells(r: Line & { cols: Cols }, open: boolean)}
<span class="num text-[11px] text-muted desktop:text-xs">{r.time}</span>
<span class="min-w-0 break-words {open ? 'font-medium' : ''}"
  >{r.name} <span class="num text-xs font-normal whitespace-nowrap text-muted" data-row-amount>{r.amount}</span></span
>
<span class="num {cols} text-xs text-muted desktop:text-[13px]" data-row-cols
  ><span>{r.cols.protein}<span class="sr-only"> g protein,</span></span><span>{r.cols.fat}<span class="sr-only"> g fat,</span></span
  ><span>{r.cols.carbs}<span class="sr-only"> g carbs,</span></span><span class="text-[13px] desktop:text-sm {r.review ? 'text-amber' : 'text-text'}" data-kcal
    >{r.cols.kcal}<span class="sr-only"> kcal</span></span
  ></span
>
{/snippet}

<section
  aria-labelledby="day-h"
  class="flex flex-col gap-1.5 [--cg:2px] [--ck:62px] [--cn:32px] [--ct:33px] desktop:[--cg:8px] desktop:[--ck:84px] desktop:[--cn:52px] desktop:[--ct:44px]"
  data-card="timeline"
>
  <h2 id="day-h" class="m-0 text-[15px] font-semibold">Your day</h2>
  {#if blocks.length === 0}
    <p class="m-0 text-muted">Nothing logged {day.past ? 'on this day' : 'yet today'}.</p>
  {/if}
  {#each blocks as b (b.key)}
    {@const shown = mealOpen(b, chosen, today.fresh, today.open)}
    {@const meal = b.meal ?? 0}
    {@const camera = meal > 0 && canAdd(b.photos, day.day, day.today)}
    <!-- Phones and tablets: the meal as one line that opens its rows (idea 3). An open meal stays open through a read of the page, so
         it does not hold the read back on coming back to the app (src/lib/comeback.ts); a row open in it still does. Its first photo
         small at the left; a meal without one has the camera button at the right (outside the line's button). -->
    <div class="flex items-center rounded-lg border border-line bg-panel desktop:hidden" data-meal-line={b.key}>
      <button
        type="button"
        class="flex min-h-[52px] min-w-0 flex-1 cursor-pointer items-center gap-2.5 rounded-lg border-0 bg-transparent px-3 text-left text-text hover:bg-panel2 {b.photos.length ? 'pl-2' : ''}"
        aria-expanded={shown}
        onclick={() => (chosen = { ...chosen, [b.key]: !shown })}
        data-meal-fold={b.key}
        data-survives-reload
      >
        {#if b.photos.length}<img src={photoHref(b.photos[0]!.id, 'preview')} alt="" class="size-11 shrink-0 rounded-md object-cover" data-meal-thumb />{/if}
        <span class="min-w-0 flex-1 font-medium">{b.label}</span>
        <span class="text-xs text-muted">{withPhotos(itemsText(b), b.photos)}</span>
        {#if b.cols}<span class="num text-[13px]">{b.cols.kcal}</span>{/if}
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"
          class="shrink-0 text-muted transition-transform {shown ? 'rotate-90' : ''}"><path d="M9 6l6 6-6 6"></path></svg
        >
      </button>
      {#if camera && !b.photos.length && !shown}
        <span class="pr-1.5"><PhotoAdd day={day.day} {meal} label={b.label} bind:problem={problems[b.key]} /></span>
      {/if}
    </div>
    {#if problems[b.key] && !shown}
      <p role="alert" class="m-0 rounded-lg bg-amber-bg px-2.5 py-2 text-[13px] text-amber desktop:hidden" data-photo-problem>{problems[b.key]}</p>
    {/if}
    <!-- The meal's line: its label, and on the right its totals (the owner, 17.11.2026); on phones only while the meal is open. -->
    <div class="flex items-baseline justify-between gap-2 pt-2 pr-[9px] pl-0.5 text-xs font-medium text-muted desktop:pr-[13px] {shown ? 'max-desktop:pt-0' : 'max-desktop:hidden'}" data-meal-label>
      <span class="tracking-[0.06em] uppercase">{b.label}</span>
      {#if b.cols}
        <span class="num {cols} text-[10.5px] desktop:text-xs" data-meal-cols
          ><span>{b.cols.protein}</span><span>{b.cols.fat}</span><span>{b.cols.carbs}</span><span>{b.cols.kcal}</span></span
        >
      {/if}
    </div>
    <div class="flex flex-col gap-1.5 {shown ? '' : 'max-desktop:hidden'}" data-meal-rows={b.key}>
    {#each b.lines as r (r.ref)}
      {@const fresh = today.fresh.has(r.ref)}
      {#if r.row && r.cols}
        <!-- A food: one line; a tap opens it in place to change or delete it, with the Food day's editor (deploy 117). -->
        {@const open = today.open === r.ref}
        <div
          class="overflow-hidden rounded-lg border bg-panel transition-colors duration-[600ms] {open || fresh ? 'border-blue' : 'border-line'}"
          data-row={r.ref}
          data-fresh={fresh ? '' : undefined}
        >
          {#if day.past}
            <!-- Web 69: an earlier day's food is changed on that day's Food day (as app.'s Today for an earlier day) -->
            <a
              href="/food?day={encodeURIComponent(day.day)}&open={encodeURIComponent(r.ref)}"
              class="{line} min-h-11 px-2 py-2 text-left no-underline desktop:px-3 text-text hover:bg-panel2"
              data-row-line
              data-row-link
            >
              {@render cells({ ...r, cols: r.cols }, open)}
            </a>
          {:else}
            <button
              type="button"
              class="{line} min-h-11 cursor-pointer border-0 bg-transparent px-2 py-2 text-left desktop:px-3 text-text hover:bg-panel2 {open ? 'bg-panel2' : ''}"
              aria-expanded={open}
              onclick={() => today.toggle(r.ref)}
              data-row-line
            >
              {@render cells({ ...r, cols: r.cols }, open)}
            </button>
          {/if}
          {#if open}
            <FoodEditor row={r.row} host={today} />
          {/if}
        </div>
      {:else}
        <!-- Not food (mood, a nap, a tape measure): as before (its time where the foods' is). -->
        <div
          class="grid min-h-11 grid-cols-[var(--ct)_minmax(0,1fr)_auto] items-center gap-1.5 rounded-lg border bg-panel px-2 py-2 text-text transition-colors duration-[600ms] desktop:gap-3 desktop:px-3 {fresh
            ? 'border-blue'
            : 'border-line'}"
          data-row={r.ref}
          data-fresh={fresh ? '' : undefined}
        >
          <span class="num text-[11px] text-muted desktop:text-xs">{r.time}</span>
          <span class="flex min-w-0 flex-col">
            <span class="break-words">{r.name}</span>
            {#if r.sub}<span class="text-xs text-muted">{r.sub}</span>{/if}
          </span>
          <span class="num text-[13px] whitespace-nowrap {r.review ? 'text-amber' : ''}">{r.value}</span>
        </div>
      {/if}
    {/each}
    </div>
    {#if meal > 0 && (b.photos.length || camera)}
      <!-- The meal's photos under its foods (an open meal on phones, every meal on the PC); none yet: a quiet "Add photo". -->
      <div class={shown ? '' : 'max-desktop:hidden'}>
        {#if b.photos.length}
          <MealPhotos photos={b.photos} day={day.day} today={day.today} {meal} label={b.label} foods={foodsOf(b)} bind:problem={problems[b.key]} />
        {:else}
          <PhotoAdd day={day.day} {meal} label={b.label} kind="line" bind:problem={problems[b.key]} />
          {#if problems[b.key]}<p role="alert" class="m-0 rounded-lg bg-amber-bg px-2.5 py-2 text-[13px] text-amber" data-photo-problem>{problems[b.key]}</p>{/if}
        {/if}
      </div>
    {/if}
  {/each}
</section>
