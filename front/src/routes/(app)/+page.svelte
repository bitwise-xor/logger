<script lang="ts">
  import CoachDayCard from '#lib/components/coach/CoachDayCard.svelte';
  import ThemeButton from '#lib/components/ThemeButton.svelte';
  import Chips from '#lib/components/today/Chips.svelte';
  import DayTimeline from '#lib/components/today/DayTimeline.svelte';
  import EnergyCard from '#lib/components/today/EnergyCard.svelte';
  import GratitudeLink from '#lib/components/today/GratitudeLink.svelte';
  import GymCard from '#lib/components/today/GymCard.svelte';
  import HabitsCard from '#lib/components/today/HabitsCard.svelte';
  import HealthCard from '#lib/components/today/HealthCard.svelte';
  import HomeCard from '#lib/components/today/HomeCard.svelte';
  import NeedsCard from '#lib/components/today/NeedsCard.svelte';
  import ProblemCard from '#lib/components/ProblemCard.svelte';
  import LogBox from '#lib/components/today/LogBox.svelte';
  import TodayTiles from '#lib/components/today/TodayTiles.svelte';
  import { healthFirst } from '#lib/todaylayout.js';
  import { todayFields } from '#lib/coach.js';
  import { pollWhileWorking } from '#lib/coachpoll.svelte.js';
  import DaySwitch from '#lib/components/food/DaySwitch.svelte';
  import { daysAgo, gratitudeShown, headerLine, todayDayLinks, todayHref } from '#lib/day.js';
  import { foodDayHref } from '#lib/food.js';
  import { dayLine } from '#lib/format.js';
  import { setToday, Today } from '#lib/today.svelte.js';
  import { invalidateAll } from '$app/navigation';
  import { onMount, untrack } from 'svelte';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();

  // Step C: the taps save in place; a save's answer brings the fresh day, which replaces the loaded one (src/lib/today.svelte.ts).
  // Step D: the logging box (LogBox.svelte), above the tab bar on phones, at the top on the PC; the answer bar is drawn in it.
  // The first load is drawn on the server too; later loads (after a sign-in) come through the effect.
  const today = setToday(untrack(() => new Today(data.day, data.undo)));
  $effect.pre(() => today.load(data.day, data.undo));
  // A tap kept for after the sign-in is today's: sent again from Today, not from an earlier day (Web 69).
  onMount(() => void (today.day?.past ? null : today.resend()));

  const day = $derived(today.day);
  const coach = $derived(day?.coach ?? null);

  // Today's Coach card (deploy 109): while the day is read, ask every 5 seconds (through this app's /coach/status) and read Today again
  // in place when it is ready; after 5 minutes it says it takes longer, with Look again.
  let again = $state(0);
  pollWhileWorking({
    id: () => (coach?.state === 'working' ? coach.id : null),
    again: () => again,
    over: () => void invalidateAll(),
    slow: (on) => (today.coach.slow = on),
  });
  const lookAgain = () => {
    today.coach.slow = false;
    again++;
    void invalidateAll();
  };
  // The Food day (step E, deploy 84): its own page under Today; the same day's (Web 69).
  const foodHref = $derived(day ? foodDayHref(day.day, day.today) : '/food');
  // Web 69: Today for an earlier day (?day=): the day switch under the heading (the Food space's, DaySwitch), and on an earlier day
  // a line that says what is left out and "Back to today" (src/lib/day.ts says what an earlier day shows).
  const links = $derived(day ? todayDayLinks(day) : null);
  // The phone layout of 04.12.2026 (src/lib/todaylayout.ts): the Health card under Needs you in the morning (idea 1); on phones and
  // tablets Gym, Home, Coach and Gratitude as tiles (idea 4), the Coach tile opening its card in place (one with a coaching
  // working, done or failed is shown as a card anyway).
  const first = $derived(day ? healthFirst(day) : false);
  let coachOpen = $state(false);
  const coachTile = $derived(!!coach && coach.state === 'none' && !coachOpen);
</script>

<svelte:head><title>{day?.past ? `${daysAgo(day)} · Logger` : 'Today · Logger'}</title></svelte:head>

<header class="flex items-center gap-2.5">
  <div class="flex min-w-0 flex-1 flex-col gap-0.5 desktop:flex-row desktop:items-baseline desktop:gap-3">
    <h1 class="m-0 text-[26px] leading-[1.1] font-semibold tracking-tight desktop:text-[30px]" data-today-title>{day?.past ? daysAgo(day) : 'Today'}</h1>
    <span class="text-[13px] text-muted" data-header>{day ? headerLine(day) : dayLine(new Date())}</span>
  </div>
  <!-- hidden in the compact view (the hub's frame, static/theme.js). Sign out is on More only (web 82, 03.12.2026): beside the theme
       button on the most used page one stray tap meant the password and the authenticator code again. -->
  <div class="contents" data-chrome>
    <ThemeButton />
  </div>
</header>

{#if day && links}
  <div class="flex flex-wrap items-center gap-2" data-chrome>
    <div class="min-w-0 flex-1 desktop:flex-none">
      <DaySwitch day={day.day} today={day.today} past={day.past} before={links.before} after={links.after} hrefFor={(d) => todayHref(d, day.today)} />
    </div>
    {#if day.past}
      <a href="/" class="inline-flex min-h-11 items-center rounded-full bg-text px-4 font-medium text-bg no-underline desktop:min-h-9" data-back-today>Back to today</a>
    {/if}
  </div>
  {#if day.past}
    <p class="m-0 text-[13px] text-muted" data-earlier>
      An earlier day: habits and health values are only shown here. A food opens on <a href={foodHref}>this day's Food day</a>, where it can be changed.
    </p>
  {/if}
{/if}

<!-- Without the day (the door off, the core down) there is nothing to log into: the box waits for the page to load again. An earlier
     day has the box since 04.12.2026 (web 79): it says "for Thu 03.12." and the line goes to that day. -->
{#if day}<LogBox />{/if}

{#if !day}
  <ProblemCard kind={data.problem ?? 'trouble'} appHref="{data.appUrl}/web/" />
{:else}
  <!-- Phones: one column in the order below (order-*): Needs you, Energy, the chips, Your day, Habits, Health, Gym, Home, Coach,
       Gratitude (the owner, 17.11.2026); since 04.12.2026 Health under Needs you in the morning, and on phones and tablets Gym,
       Home, Coach and Gratitude as tiles after Health (the phone layout, src/lib/todaylayout.ts). The PC: the chips and the day on the left, taking all the room the right column leaves; on
       the right, top to bottom, Needs you, Energy, Habits, Health, Gym, Home, Coach and Gratitude. The two column boxes are
       display: contents on phones, so their cards join one list. -->
  <main class="flex flex-col gap-3 desktop:flex-row desktop:items-start desktop:gap-5">
    <div class="contents desktop:flex desktop:min-w-0 desktop:flex-1 desktop:flex-col desktop:gap-4">
      <div class="order-3 empty:hidden desktop:order-none"><Chips {day} /></div>
      <div class="order-4 empty:hidden desktop:order-none"><DayTimeline {day} /></div>
    </div>
    <div class="contents desktop:flex desktop:w-[340px] desktop:min-w-0 desktop:flex-none desktop:flex-col desktop:gap-4">
      <div class="order-1 empty:hidden desktop:order-none"><NeedsCard {day} appUrl={data.appUrl} /></div>
      <div class="order-2 empty:hidden desktop:order-none"><EnergyCard {day} {foodHref} /></div>
      <div class="order-5 empty:hidden desktop:order-none"><HabitsCard {day} /></div>
      <div class="{first ? 'order-1' : 'order-6'} empty:hidden desktop:order-none"><HealthCard {day} /></div>
      <div class="order-7 empty:hidden desktop:hidden"><TodayTiles {day} gratitudeHref="{data.appUrl}/web/gratitude" coach={coachTile} openCoach={() => (coachOpen = true)} /></div>
      <!-- the Gym card (deploy 96) and the Home card (deploy 99) -->
      <div class="order-7 empty:hidden max-desktop:hidden desktop:order-none"><GymCard {day} /></div>
      <div class="order-8 empty:hidden max-desktop:hidden desktop:order-none"><HomeCard {day} /></div>
      <!-- the Coach card (deploy 109); none when Settings hides it (day.coach null) -->
      <div class="order-9 empty:hidden desktop:order-none {coachTile ? 'max-desktop:hidden' : ''}">{#if coach}<CoachDayCard card={coach} run={today.coach} fields={todayFields(coach)} start={(f) => void today.startCoach(f)} {lookAgain} appUrl={data.appUrl} title={coach.title} links />{/if}</div>
      <!-- the Gratitude card (at app.); none when Settings > Today page hides it (deploy 111: day.shown.gratitude false) -->
      <div class="order-10 empty:hidden max-desktop:hidden desktop:order-none">{#if gratitudeShown(day)}<GratitudeLink {day} href="{data.appUrl}/web/gratitude" />{/if}</div>
    </div>
  </main>
{/if}
