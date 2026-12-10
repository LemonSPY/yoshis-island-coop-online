<script lang="ts">
  // Startup splash (docs/gui.md §0): the island art drifts in behind the glass, the mark draws itself (mint, then
  // coral), the strokes meet and "sync" with a pulse, the wordmark rises letter by letter, and a thin line tracks
  // real startup work (the backend state arriving). About 1.8 s, skippable, a plain fade under reduce motion.
  import { onMount } from 'svelte';
  import { app } from '../../shell/state';
  import { navigate } from '../../shell/ui';
  import { reduced } from '../../motion/timing';
  import { ISLAND } from '../../demo/art';
  import mark from '../../assets/mark.svg';

  let started = $state(false);
  let ready = $state(false);
  let leaving = $state(false);
  let plain = $state(false);
  let done = false;
  const word = 'SplitSync'.split('');

  function finish() {
    if (done) return;
    done = true;
    leaving = true;
    setTimeout(() => navigate($app?.account?.signedIn ? 'home' : 'auth'), plain ? 0 : 520);
  }

  onMount(() => {
    plain = reduced();
    requestAnimationFrame(() => requestAnimationFrame(() => (started = true)));
    setTimeout(() => (ready = true), plain ? 300 : 1800);
    const key = (e: KeyboardEvent) => { if (['Enter', ' ', 'Escape'].includes(e.key)) skip(); };
    window.addEventListener('keydown', key);
    return () => window.removeEventListener('keydown', key);
  });

  // Leave once startup work is done (state has arrived) and the minimum time has passed.
  $effect(() => { if (ready && $app) setTimeout(finish, plain ? 0 : 200); });
  function skip() { if ($app) finish(); }
  const status = $derived(!$app ? 'Starting…' : ready ? 'Ready' : $app.account?.signedIn ? 'Signing you in…' : 'Loading your library…');
</script>

<section class="intro" class:go={started} class:leaving class:plain onclick={skip} role="presentation">
  <div class="bg" aria-hidden="true"><img src={ISLAND} alt="" /></div>
  <div class="vignette" aria-hidden="true"></div>

  <div class="center">
    <div class="logo">
      <span class="ring" aria-hidden="true"></span>
      <span class="ring r2" aria-hidden="true"></span>
      <svg class="draw" viewBox="0 0 24 24" aria-hidden="true">
        <path class="stroke mint" pathLength="100" d="M16.5 7.2C15.6 5.9 14 5.2 12.2 5.2 9.7 5.2 8 6.5 8 8.4c0 4.4 8.6 2.3 8.6 6.9 0 2.2-1.9 3.6-4.6 3.6-2.2 0-4-.9-4.8-2.4" />
        <path class="stroke coral" pathLength="100" d="M16.5 7.2C15.6 5.9 14 5.2 12.2 5.2" />
      </svg>
      <img class="final" src={mark} alt="" />
    </div>
    <h1 class="word" aria-label="SplitSync">
      {#each word as ch, i}<span style="--i:{i}" aria-hidden="true">{ch}</span>{/each}
    </h1>
    <p class="tag">Co-op, in sync.</p>
  </div>

  <div class="foot">
    <div class="line" aria-hidden="true"><span class:mid={!!$app} class:full={ready && !!$app}></span></div>
    <p class="hint">{status}</p>
  </div>
  <button class="skip" onclick={(e) => { e.stopPropagation(); skip(); }}>Skip</button>
</section>

<style>
  .intro { position: relative; height: 100%; overflow: hidden; display: flex; flex-direction: column; align-items: center; justify-content: center;
    cursor: pointer; isolation: isolate; transition: opacity .5s var(--ease-out), transform .6s var(--ease-emph), filter .5s; }
  .intro.leaving { opacity: 0; transform: scale(1.04); filter: blur(6px); }

  /* The art behind the glass: very dark, blurred, slowly pushing in. */
  .bg { position: absolute; inset: -40px; z-index: -2; opacity: 0; transition: opacity 1.6s ease-out; }
  .bg img { width: 100%; height: 100%; object-fit: cover; filter: blur(28px) saturate(140%) brightness(.45); transform: scale(1.15);
    transition: transform 6s var(--ease-out); }
  .go .bg { opacity: .9; }
  .go .bg img { transform: scale(1.02); }
  .vignette { position: absolute; inset: 0; z-index: -1;
    background: radial-gradient(60% 60% at 50% 45%, transparent 0%, rgba(6, 10, 12, .55) 70%, rgba(6, 10, 12, .85) 100%); }

  .center { display: flex; flex-direction: column; align-items: center; gap: 18px; transform: translateY(-14px); }
  .logo { position: relative; width: 120px; height: 120px; display: grid; place-items: center; }
  .draw, .final { position: absolute; inset: 0; width: 100%; height: 100%; }
  .draw { fill: none; stroke-width: 1.5; stroke-linecap: round; filter: drop-shadow(0 0 6px rgba(123, 224, 160, .55)); }
  .stroke { stroke-dasharray: 100; stroke-dashoffset: 100; }
  .mint { stroke: var(--mint); }
  .coral { stroke: var(--coral); filter: drop-shadow(0 0 6px rgba(255, 138, 122, .6)); }
  .go .mint { animation: draw 900ms var(--ease-emph) 150ms forwards; }
  .go .coral { animation: draw-back 600ms var(--ease-emph) 650ms forwards; }
  @keyframes draw { to { stroke-dashoffset: 0; } }
  @keyframes draw-back { from { stroke-dashoffset: -100; } to { stroke-dashoffset: 0; } }
  /* When the strokes meet: the real logo crossfades in and a ring pulses out ("sync"). */
  .final { opacity: 0; transform: scale(.92); padding: 8px; }
  .go .final { animation: settle 500ms var(--ease-emph) 1150ms forwards; }
  .go .draw { animation: fadeout 400ms ease 1200ms forwards; }
  @keyframes settle { to { opacity: 1; transform: scale(1); } }
  @keyframes fadeout { to { opacity: 0; } }
  .ring { position: absolute; inset: 10px; border-radius: 50%; border: 2px solid var(--mint); opacity: 0; }
  .r2 { border-color: var(--coral); }
  .go .ring { animation: pulse 1100ms var(--ease-out) 1150ms forwards; }
  .go .r2 { animation-delay: 1300ms; }
  @keyframes pulse { 0% { opacity: .8; transform: scale(.7); } 100% { opacity: 0; transform: scale(2.1); } }

  .word { margin: 0; font-size: 44px; font-weight: 900; letter-spacing: -.04em; display: flex; }
  .word span { display: inline-block; opacity: 0; transform: translateY(18px); filter: blur(8px); }
  .go .word span { animation: letter 650ms var(--ease-emph) forwards; animation-delay: calc(500ms + var(--i) * 45ms); }
  @keyframes letter { to { opacity: 1; transform: none; filter: blur(0); } }
  .tag { margin: -6px 0 0; color: var(--muted); font-size: 15px; letter-spacing: .01em; opacity: 0; }
  .go .tag { animation: fadein 700ms ease 1100ms forwards; }
  @keyframes fadein { to { opacity: 1; } }

  .foot { position: absolute; bottom: 64px; display: flex; flex-direction: column; align-items: center; gap: 12px; }
  .line { width: 220px; height: 2px; background: rgba(255, 255, 255, .1); border-radius: 2px; overflow: hidden; }
  .line span { display: block; height: 100%; width: 0; border-radius: 2px; background: linear-gradient(90deg, var(--mint), var(--coral));
    box-shadow: 0 0 12px var(--mint-glow); transition: width .9s var(--ease-emph); }
  .go .line span { width: 35%; }
  .line span.mid { width: 72%; }
  .line span.full { width: 100%; }
  .hint { margin: 0; color: var(--faint); font-size: 12px; letter-spacing: .04em; min-height: 18px; }
  .skip { position: absolute; right: 22px; bottom: 20px; background: none; border: 0; color: var(--faint); font: inherit; font-size: 12.5px; cursor: pointer; }
  .skip:hover { color: var(--text); }

  /* Reduce motion: no drawing, no letters, no zoom. Just the logo and a fade. */
  .plain .stroke, .plain .draw { display: none; }
  .plain .final, .plain .word span, .plain .tag { opacity: 1; transform: none; filter: none; animation: none !important; }
  .plain .bg img { transition: none; transform: none; }
  .plain.leaving { transform: none; filter: none; }
  @media (prefers-reduced-motion: reduce) {
    .draw { display: none; } .final, .word span, .tag { opacity: 1 !important; transform: none !important; filter: none !important; animation: none !important; }
  }
</style>
