<script lang="ts">
  import HabitGrid from '#lib/components/today/HabitGrid.svelte';
  import { habitsDone, type Day } from '#lib/day.js';
  import { getToday } from '#lib/today.svelte.js';
  import { habitsLeft } from '#lib/todaylayout.js';

  let { day }: { day: Day } = $props();
  const today = getToday();

  // The phone layout of 04.12.2026 (idea 2, src/lib/todaylayout.ts): with at most two habits left the card shows only those (none:
  // one line with the count); "All" opens every habit again, to take a tick off. An earlier day shows them all.
  let all = $state(false);
  const left = $derived(day.past || all ? null : habitsLeft(day.habits));
  const shown = $derived(left === null ? day.habits : day.habits.filter((h) => !h.complete));
</script>

{#if day.habits.length}
  <section
    aria-labelledby="habits-h"
    class="flex flex-col rounded-card border border-line bg-panel px-3 desktop:px-3.5 {left === 0 ? 'py-1' : 'pt-3 pb-1.5'}"
    data-card="habits"
    data-habits-small={left === null ? undefined : String(left)}
  >
    <div class="flex items-center justify-between gap-2 {left === 0 ? '' : 'pb-1'}">
      <!-- The Habits page (deploy 94): today's ticks, the last 30 days as a calendar, and your habits. -->
      <h2 id="habits-h" class="m-0 text-[15px] font-semibold">
        <a href="/habits" class="inline-flex min-h-11 items-center gap-1 text-text no-underline desktop:min-h-0" data-habits-link>Habits <span class="text-muted" aria-hidden="true">›</span></a>
      </h2>
      <span class="num flex-1 text-right text-[13px] text-muted" data-habits-done>{habitsDone(day.habits)}{left === 0 ? ' ✓' : ''}</span>
      {#if left !== null}
        <button type="button" class="min-h-11 cursor-pointer border-0 bg-transparent px-1 text-[13px] font-medium text-text desktop:min-h-0" onclick={() => (all = true)} data-habits-all
          >All</button
        >
      {/if}
    </div>
    {#if shown.length}<HabitGrid habits={shown} answers={today} disabled={day.past} />{/if}
  </section>
{/if}
