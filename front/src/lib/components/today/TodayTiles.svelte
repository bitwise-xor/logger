<script lang="ts">
  import type { Day } from '#lib/day.js';
  import { gratitudeShown } from '#lib/day.js';
  import { lastLine } from '#lib/gym.js';
  import { cardLines } from '#lib/home.js';

  // The phone layout of 04.12.2026 (idea 4, src/lib/todaylayout.ts): on phones and tablets Gym, Home, Coach and Gratitude are small
  // tiles under the habits instead of four cards; the PC keeps the cards. Gym and Home open their pages, Gratitude app.'s list;
  // Coach opens its card in place (`coach`), since the coaching is read there. A tile whose card the door does not send is left out.
  let { day, gratitudeHref, coach, openCoach }: { day: Day; gratitudeHref: string; coach: boolean; openCoach: () => void } = $props();

  const gym = $derived(day.gym ?? null);
  const home = $derived(day.home ? cardLines(day.home) : null);
  const gratitude = $derived(!day.past && gratitudeShown(day));
  const tile =
    'flex min-h-14 min-w-0 flex-col justify-center rounded-card border border-line bg-panel px-3 py-2 text-left text-text no-underline hover:bg-panel2 hover:text-text';
</script>

{#if gym || home || coach || gratitude}
  <nav aria-label="More for today" class="grid grid-cols-2 gap-2 desktop:hidden" data-today-tiles>
    {#if gym}
      <a href="/gym" class={tile} data-tile="gym">
        <span class="font-medium">Gym</span>
        <span class="truncate text-xs text-muted">{gym.day_label ? `Today: ${gym.day_label}` : lastLine(gym)}</span>
      </a>
    {/if}
    {#if home}
      <a href="/home" class={tile} data-tile="home">
        <span class="font-medium">Home</span>
        <span class="truncate text-xs text-muted">{home.waiting ? home.waiting.label : home.week}</span>
      </a>
    {/if}
    {#if coach}
      <button type="button" class="{tile} cursor-pointer font-[inherit]" onclick={openCoach} data-tile="coach">
        <span class="font-medium">Coach me</span>
        <span class="truncate text-xs text-muted">How is the day going?</span>
      </button>
    {/if}
    {#if gratitude}
      <a href={gratitudeHref} class={tile} data-tile="gratitude">
        <span class="font-medium">Gratitude</span>
        <span class="num truncate text-xs text-muted">{day.gratitude.count}/{day.gratitude.goal} written</span>
      </a>
    {/if}
  </nav>
{/if}
