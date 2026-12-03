<script lang="ts">
  import type { Answers } from '#lib/answers.svelte.js';

  // The page's saves: Today's (drawn in LogBox.svelte) or the Food day's (step E).
  let { answers: today }: { answers: Answers } = $props();
  const bar = $derived(today.bar);
  const btn = 'min-h-11 desktop:min-h-10 shrink-0 cursor-pointer rounded-md px-3.5 font-medium whitespace-nowrap disabled:opacity-60';
</script>

<!-- A save's answer (the mockup's Undo bar): its head, drawn as a warning when the tone says so; a read-back to confirm; Undo for
     15 minutes, after 10 seconds (and on another page, after a reload) as a small "Undo" at the right with its × (web 81,
     src/lib/undobar.ts). On phones just above the logging box (it is drawn inside LogBox.svelte) or, on the Food day, above the tab
     bar; at the bottom right on the PC. -->
<div
  role="status"
  aria-live="polite"
  class="pointer-events-none flex {bar?.small ? 'justify-end' : 'justify-center'} empty:hidden desktop:fixed desktop:right-6 desktop:bottom-6 desktop:z-20 desktop:w-[440px]"
>
  {#if bar?.small && bar.undo}
    <div class="pointer-events-auto flex items-center rounded-full bg-text pl-1 text-bg shadow-lg" data-bar={bar.tone} data-bar-small>
      <span class="sr-only" data-bar-head>{bar.head}</span>
      <button
        type="button"
        class="min-h-11 cursor-pointer rounded-full border-0 bg-transparent px-3.5 font-medium whitespace-nowrap text-bg disabled:opacity-60 desktop:min-h-10"
        title="Undo: {bar.head}"
        disabled={today.busy.undo}
        onclick={() => today.undo()}
        data-bar-undo>Undo</button
      >
      <button
        type="button"
        aria-label="Close"
        class="flex size-11 shrink-0 cursor-pointer items-center justify-center rounded-full border-0 bg-transparent text-bg/70 desktop:size-10"
        onclick={() => today.closeBar()}
      >
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"
          ><path d="M6 6l12 12M18 6L6 18"></path></svg
        >
      </button>
    </div>
  {:else if bar}
    {#key bar.id}
      <div
        class="pointer-events-auto flex w-full flex-col gap-1 rounded-lg py-1 pr-1 pl-3 shadow-lg {bar.tone === 'warning'
          ? 'border border-amber bg-amber-bg text-text'
          : 'bg-text text-bg'}"
        data-bar={bar.tone}
        data-holds-reload={bar.confirm ? '' : undefined}
      >
        <div class="flex min-h-11 items-center gap-2.5 desktop:min-h-10">
          <span class="line-clamp-2 min-w-0 flex-1 py-1 font-medium break-words {bar.tone === 'warning' ? 'text-amber' : ''}" data-bar-head>{bar.head}</span>
          {#if bar.undo}
            <button
              type="button"
              class="{btn} border border-muted bg-transparent text-bg"
              disabled={today.busy.undo}
              onclick={() => today.undo()}
              data-bar-undo>Undo</button
            >
          {/if}
          <button
            type="button"
            aria-label="Close"
            class="flex size-11 desktop:size-10 shrink-0 cursor-pointer items-center justify-center rounded-md border-0 bg-transparent {bar.tone === 'warning'
              ? 'text-muted'
              : 'text-bg/70'}"
            onclick={() => today.closeBar()}
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"
              ><path d="M6 6l12 12M18 6L6 18"></path></svg
            >
          </button>
        </div>
        {#each bar.lines as line, i (i)}
          <p class="m-0 max-h-40 overflow-y-auto pr-2 pb-1 text-[13px] whitespace-pre-line">{line}</p>
        {/each}
        {#if bar.link}
          <a href={bar.link} class="inline-flex min-h-11 items-center self-start pb-1 text-[13px] font-medium desktop:min-h-0 desktop:pb-2" data-bar-link>Open the full app</a>
        {/if}
        {#if bar.confirm}
          {#if bar.confirm.readBack}<p class="m-0 pr-2 text-[13px] whitespace-pre-line">{bar.confirm.readBack}</p>{/if}
          <div class="flex gap-2 pt-1 pb-2">
            <button
              type="button"
              class="{btn} border-0 bg-amber text-on-amber"
              disabled={today.busy[`confirm:${bar.confirm.action}`]}
              onclick={() => today.confirm()} data-bar-yes>{bar.confirm.label}</button
            >
            <button type="button" class="{btn} border border-amber bg-transparent text-text" onclick={() => today.no()} data-bar-no
              >{bar.confirm.noLabel}</button
            >
          </div>
        {/if}
      </div>
    {/key}
  {/if}
</div>
