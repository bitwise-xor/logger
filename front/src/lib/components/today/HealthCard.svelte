<script lang="ts">
  import { clockStart, healthLines, type ClockStart, type Day, type HealthItem } from '#lib/day.js';
  import { hm, plain } from '#lib/format.js';
  import { getToday } from '#lib/today.svelte.js';
  import { healthDone, healthFirst, healthSummary, lastHint, morningCount, morningRows, morningTapRows, upperDone } from '#lib/todaylayout.js';
  import type { FieldValues } from '#lib/saver.js';

  let { day }: { day: Day } = $props();
  const today = getToday();

  const lines = $derived(healthLines(day));
  const items = $derived(new Map(day.health.map((h) => [h.row, h])));
  /** The row being typed in (one at a time). */
  let open = $state<HealthItem['row'] | null>(null);
  /** Woke up's or Bed's time as the row opened (web 77): the logged time, the watch's wake-up or the time now; Bed's "Now" sets it. */
  let start = $state<ClockStart>({ time: '', from: null });
  let timeEl = $state<HTMLInputElement | null>(null);

  // The phone layout of 04.12.2026 (src/lib/todaylayout.ts). In the morning the card stands first and the morning's empty values are
  // fields at once, saved together (the Health page's /health/day); once they are in, the card is one line, which opens the whole card.
  const first = $derived(healthFirst(day));
  let whole = $state(false);
  const small = $derived(!first && !whole && healthDone(day));
  /** The morning card: Bed, Woke up and the values with one, as rows to tap; the empty values as fields. */
  const morning = $derived(morningRows(day));
  const empty = $derived(morning.filter((h) => !h.ref && h.row !== 'wake'));
  const tapRows = $derived(morningTapRows(day));
  const shownRows = $derived(first ? lines.filter((l) => tapRows.includes(l.row)) : lines);

  function toggle(h: HealthItem) {
    if (open === h.row) {
      open = null;
      return;
    }
    start = clockStart(day, h, new Date());
    open = h.row;
  }

  function now() {
    start = { time: hm(new Date().toISOString()), from: 'now' };
    if (timeEl) {
      timeEl.value = start.time;
      timeEl.focus();
    }
  }

  const clock = (h: HealthItem) => h.row === 'bed' || h.row === 'wake';
  const pair = (h: HealthItem) => h.row === 'bp_morning' || h.row === 'bp_evening';

  /** Web 78: the upper blood pressure complete, the cursor moves to the next field (the lower one) by itself. */
  function advance(event: Event) {
    const t = event.currentTarget as HTMLInputElement;
    if (!upperDone(t.value) || !t.form) return;
    const fields = [...t.form.querySelectorAll<HTMLInputElement>('input:not([type=hidden])')];
    fields[fields.indexOf(t) + 1]?.focus();
  }

  // A value logged is corrected (its ref); with none, the row logs a new one (docs/API.md, /health). An odd value is read back
  // first: the answer bar asks, and its Yes sends the same again with confirmed.
  async function save(event: SubmitEvent, h: HealthItem) {
    event.preventDefault();
    const fields: FieldValues = {};
    new FormData(event.currentTarget as HTMLFormElement).forEach((v, k) => {
      if (typeof v === 'string' && v.trim() !== '') fields[k] = v.trim();
    });
    const a = await today.tap('health', `health:${h.row}`, fields);
    if (a && a.outcome !== 'rejected') open = null;
  }

  // The morning's fields together: the Health page's save of a day (/health/day), only the fields typed in; one blood pressure
  // number alone is refused by the core ("give both numbers"). The answer brings the fresh Today.
  async function saveMorning(event: SubmitEvent) {
    event.preventDefault();
    const fields: FieldValues = { day: day.day };
    new FormData(event.currentTarget as HTMLFormElement).forEach((v, k) => {
      if (typeof v === 'string' && v.trim() !== '') fields[k] = v.trim();
    });
    if (Object.keys(fields).length === 1) return;
    const a = await today.tap('health_day', 'health:morning', fields);
    if (a && a.outcome !== 'rejected' && a.tone === 'ok') (event.target as HTMLFormElement | null)?.reset();
  }

  const field =
    'h-11 w-full min-w-0 rounded-lg border border-line bg-panel px-3 text-base text-text placeholder:text-muted/80 desktop:h-9 desktop:text-sm num';
  // the morning card's fields: a fixed width beside their label (not `field`'s w-full, which would squeeze the label on a phone)
  const cell = 'h-11 shrink-0 rounded-lg border border-line bg-panel px-3 text-base text-text placeholder:text-muted/80 desktop:h-9 desktop:text-sm num';
  const btn = 'min-h-11 cursor-pointer rounded-lg px-4 font-medium disabled:opacity-60 desktop:min-h-9';
</script>

{#snippet row(l: (typeof lines)[number])}
  {@const h = items.get(l.row)!}
  {@const hint = h.ref ? null : lastHint(h)}
  <button
    type="button"
    class="flex min-h-11 w-full cursor-pointer items-center gap-3 border-0 border-t border-line bg-transparent px-0 py-1 text-left text-text disabled:cursor-default"
    data-health={l.row}
    aria-expanded={open === l.row}
    disabled={day.past}
    onclick={() => toggle(h)}
  >
    <span class="flex min-w-0 flex-1 flex-col">
      <span>{l.label}</span>
      {#if l.sub}<span class="text-xs text-muted">{l.sub}</span>{/if}
    </span>
    {#if l.time}<span class="num text-xs text-muted">{l.time}</span>{/if}
    <span class="num text-[13px] whitespace-nowrap {l.value === '–' ? 'text-muted' : ''}">{l.value}</span>
  </button>
  {#if open === l.row && !day.past}
    <form method="POST" action="?/health" class="m-0 flex flex-col gap-1.5 pb-2.5" onsubmit={(e) => save(e, h)} data-health-form={l.row}>
      <input type="hidden" name="row" value={h.row} />
      {#if h.ref}<input type="hidden" name="ref" value={h.ref} />{/if}
      <div class="flex flex-wrap items-center gap-2">
        {#if clock(h)}
          <!-- svelte-ignore a11y_autofocus -->
          <input name="time" type="time" required autofocus aria-label="{h.label}, time" value={start.time} bind:this={timeEl} class="{field} max-w-36" data-clock />
          {#if h.row === 'bed' && !h.ref}
            <button type="button" class="{btn} border border-line bg-panel text-text" onclick={now} data-clock-now>Now</button>
          {:else if start.from === 'watch'}
            <span class="text-[13px] text-muted" data-clock-from>from the watch</span>
          {/if}
        {:else if pair(h)}
          <!-- svelte-ignore a11y_autofocus -->
          <input name="v1" inputmode="numeric" required autofocus aria-label="{h.label}, upper" placeholder={hint?.v1 || 'upper'} value={h.ref && h.v1 !== null ? plain(h.v1) : ''} class="{field} max-w-24" oninput={advance} data-bp-upper />
          <span class="text-muted">/</span>
          <input name="v2" inputmode="numeric" required aria-label="{h.label}, lower" placeholder={hint?.v2 || 'lower'} value={h.ref && h.v2 !== null ? plain(h.v2) : ''} class="{field} max-w-24" />
          {#if h.unit}<span class="text-[13px] text-muted">{h.unit}</span>{/if}
        {:else}
          <!-- svelte-ignore a11y_autofocus -->
          <input name="v1" inputmode="decimal" required autofocus aria-label={h.label} placeholder={hint?.v1 ?? ''} value={h.ref && h.v1 !== null ? plain(h.v1) : ''} class="{field} max-w-28" />
          {#if h.unit}<span class="text-[13px] text-muted">{h.unit}</span>{/if}
        {/if}
        <span class="flex flex-1 justify-end gap-2">
          <button type="button" class="{btn} border-0 bg-transparent text-text" onclick={() => (open = null)}>Cancel</button>
          <button type="submit" class="{btn} border-0 bg-text text-bg" disabled={today.busy[`health:${h.row}`]}>{h.ref ? 'Change' : 'Save'}</button>
        </span>
      </div>
      {#if hint}<span class="text-xs text-muted" data-health-last>{hint.line}</span>{/if}
    </form>
  {/if}
{/snippet}

{#if lines.length && small}
  <!-- Done for the morning (idea 2): one line with the day's values; a tap opens the whole card (Bed, the evening's blood pressure). -->
  <button
    type="button"
    class="flex min-h-[52px] w-full cursor-pointer items-center gap-3 rounded-card border border-line bg-panel px-3 text-left text-text hover:bg-panel2 desktop:px-3.5"
    aria-expanded="false"
    onclick={() => (whole = true)}
    data-card="health"
    data-health-small
  >
    <span class="text-[15px] font-semibold">Health</span>
    <span class="num min-w-0 flex-1 truncate text-right text-[13px]" data-health-summary>{healthSummary(day)}</span>
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-label="done"
      ><path d="M5 12.5l4.5 4.5L19 7.5"></path></svg
    >
  </button>
{:else if lines.length}
  <section
    aria-labelledby="health-h"
    class="flex flex-col rounded-card border bg-panel px-3 pt-3 pb-1.5 desktop:px-3.5 {first ? 'border-amber' : 'border-line'}"
    data-card="health"
    data-health-first={first ? '' : undefined}
  >
    <!-- The Health page (deploy 92): charts, every day's values and the body measurements. -->
    <div class="flex items-center justify-between gap-2 pb-1">
      <h2 id="health-h" class="m-0 text-[15px] font-semibold">
        <a href="/health" class="inline-flex min-h-11 items-center gap-1 text-text no-underline desktop:min-h-0" data-health-link
          >{first ? 'Good morning · Health' : 'Health'} <span class="text-muted" aria-hidden="true">›</span></a
        >
      </h2>
      {#if first}<span class="num text-[13px] text-muted" data-health-count>{morningCount(day)}</span>{/if}
    </div>
    {#each shownRows as l (l.row)}
      {@render row(l)}
    {/each}
    {#if first && empty.length}
      <!-- The morning's empty values as fields at once (idea 1), each with the last value faded (idea 5), saved together. -->
      <form method="POST" action="?/health_day" class="m-0 flex flex-col" onsubmit={saveMorning} data-health-morning>
        {#each empty as h (h.row)}
          {@const hint = lastHint(h)}
          <div class="flex min-h-[52px] items-center gap-2 border-t border-line py-1.5">
            <label for="hm-{h.row}" class="flex min-w-0 flex-1 flex-col">
              <span>{h.label}</span>
              {#if hint}<span class="text-xs text-muted" data-health-last>{hint.line}</span>{:else if h.sub}<span class="text-xs text-muted">{h.sub}</span>{/if}
            </label>
            {#if pair(h)}
              <input id="hm-{h.row}" name="{h.row}_1" inputmode="numeric" aria-label="{h.label}, upper" placeholder={hint?.v1 || 'upper'} class="{cell} w-[4.5rem]" oninput={advance} data-bp-upper />
              <span class="text-muted">/</span>
              <input name="{h.row}_2" inputmode="numeric" aria-label="{h.label}, lower" placeholder={hint?.v2 || 'lower'} class="{cell} w-[4.5rem]" />
            {:else}
              <input id="hm-{h.row}" name={h.row} inputmode="decimal" placeholder={hint?.v1 ?? ''} class="{cell} w-24" />
              <span class="w-11 text-[13px] text-muted">{h.unit ?? ''}</span>
            {/if}
          </div>
        {/each}
        <div class="border-t border-line py-2">
          <button type="submit" class="{btn} w-full border-0 bg-text text-bg" disabled={today.busy['health:morning']} data-health-save>Save</button>
        </div>
      </form>
    {/if}
    {#if whole && healthDone(day)}
      <button type="button" class="min-h-11 cursor-pointer border-0 border-t border-line bg-transparent text-left text-[13px] text-muted" onclick={() => (whole = false)}>Show less</button>
    {/if}
  </section>
{/if}
