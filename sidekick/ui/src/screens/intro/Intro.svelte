<script lang="ts">
  // New intro (docs/gui.md §0): the mark draws itself (mint, then coral), they meet, the wordmark slides in,
  // a thin line shows real startup work. Under 1.6 s, skippable, reduce-motion version is a short fade.
  import { onMount } from 'svelte';
  import { app } from '../../shell/state';
  import { navigate } from '../../shell/ui';
  import { reduced } from '../../motion/timing';
  import { titleReveal } from '../../motion/actions';

  let ready = $state(false);
  let started = $state(false);
  let plain = $state(false);
  let done = false;
  const reduce = () => reduced();

  function finish() {
    if (done) return;
    done = true;
    navigate($app?.account?.signedIn ? 'home' : 'auth');
  }

  onMount(() => {
    plain = reduce();
    requestAnimationFrame(() => (started = true));
    const minimum = reduce() ? 300 : 1100;
    setTimeout(() => (ready = true), minimum);
    const key = (e: KeyboardEvent) => { if (e.key === 'Enter' || e.key === ' ' || e.key === 'Escape') skip(); };
    window.addEventListener('keydown', key);
    return () => window.removeEventListener('keydown', key);
  });

  // Advance once startup work is done (the account state has arrived) and the minimum time has passed.
  $effect(() => {
    if (ready && $app) setTimeout(finish, reduce() ? 0 : 280);
  });

  function skip() { if (ready || $app) finish(); }
</script>

<section class="intro" class:go={started} class:plain onclick={skip} role="presentation">
  <svg class="mark" viewBox="0 0 24 24" aria-hidden="true">
    <path class="stroke mint" d="M16.5 7.2C15.6 5.9 14 5.2 12.2 5.2 9.7 5.2 8 6.5 8 8.4c0 4.4 8.6 2.3 8.6 6.9 0 2.2-1.9 3.6-4.6 3.6-2.2 0-4-.9-4.8-2.4" />
    <path class="stroke coral" d="M16.5 7.2C15.6 5.9 14 5.2 12.2 5.2" />
  </svg>
  <h1 class="word" use:titleReveal={{ delay: 500 }}>SplitSync</h1>
  <div class="line" aria-hidden="true"><span class:full={ready && !!$app}></span></div>
  <p class="hint">{ready && $app ? 'Ready' : 'Starting…'}</p>
  <button class="skip" onclick={(e) => { e.stopPropagation(); finish(); }}>Skip</button>
</section>

<style>
  .intro { height: 100%; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: var(--space-4); cursor: pointer; }
  .mark { width: 96px; height: 96px; fill: none; stroke-width: 1.4; stroke-linecap: round; }
  .stroke { stroke-dasharray: 60; stroke-dashoffset: 60; transition: stroke-dashoffset var(--dur-intro) var(--ease-out); }
  .mint { stroke: var(--mint); }
  .coral { stroke: var(--coral); transition-delay: 200ms; }
  .go .stroke { stroke-dashoffset: 0; }
  .word { margin: 0; font-size: 34px; font-weight: 800; letter-spacing: -0.02em; white-space: pre; }
  .line { width: 200px; height: 2px; background: var(--line); border-radius: 2px; overflow: hidden; margin-top: var(--space-2); }
  .line span { display: block; height: 100%; width: 0; background: var(--mint); transition: width 1s var(--ease-out); }
  .line span.full, .go .line span { width: 100%; }
  .hint { margin: 0; color: var(--faint); font-size: var(--fs-caption); }
  .skip { position: absolute; right: 16px; bottom: 16px; background: none; border: 0; color: var(--faint); font: inherit; cursor: pointer; }
  .plain .stroke, .plain .line span { transition: none; }
  .plain .stroke { stroke-dashoffset: 0; }
  @media (prefers-reduced-motion: reduce) { .stroke, .line span { transition: none; } .stroke { stroke-dashoffset: 0; } }
</style>
