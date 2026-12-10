<script lang="ts">
  // Game page (mockup 3-game.png): the art fills the page and fades into the glass, the title sits bottom-left
  // with three facts and Host / Solo / Join, rare links bottom-right.
  import { app, route as routeStore } from '../../shell/state';
  import { navigate } from '../../shell/ui';
  import SlotBar from '../../kit/SlotBar.svelte';
  import { artFor, ISLAND } from '../../demo/art';
  import { artParallax } from '../../motion/actions';

  const game = $derived(($app?.games ?? []).find((g) => g.id === $routeStore.gameId));
  const art = $derived(game ? artFor(game.id) : null);
</script>

{#if game && art}
  <section class="page">
    <div class="gh" aria-hidden="true">
      <img src={ISLAND} alt="" style="filter:{art.filter}" use:artParallax />
    </div>
    <button class="back" onclick={() => navigate('games')}>← My Games</button>
    <div class="gi">
      <span class="eyebrow {game.mode === 'coop' ? '' : 'muted'}">{game.mode === 'coop' ? 'Co-op ready · 2 players' : 'Solo only'}{game.status === 'testing' ? ' · in testing' : ''}</span>
      <h1 class="title">{game.title}</h1>
      <div class="facts">
        <span><b>{game.save ?? 'No save yet'}</b>{game.save ? 'Your save' : 'Starts a new save'}</span>
        <span><b>{game.installed ? 'Installed' : 'Not set up'}</b>{game.installed ? 'Up to date' : 'Pick the game file'}</span>
        <span><b>{game.controller ?? 'Keyboard'}</b>{game.controller ? 'Connected' : 'Plug in a controller any time'}</span>
      </div>
      {#if game.installed}
        <div class="acts"><SlotBar slot="game.primary" ctx={game} size="lg" /></div>
        <div class="sub">Solo plays your own save, with no sync and no room.</div>
      {:else}
        <div class="acts"><SlotBar slot="game.card.needs_setup" ctx={game} size="lg" limit={0} /></div>
        <div class="sub">SplitSync never downloads games. Point it at your own copy once.</div>
      {/if}
    </div>
    <div class="more"><SlotBar slot="game.links" ctx={game} size="sm" align="end" /></div>
  </section>
{:else}
  <p class="muted">That game is not in your library.</p>
{/if}

<style>
  .page { position: relative; flex: 1; min-height: 640px; margin: calc(var(--page-top) * -1) calc(var(--page-x) * -1) -40px; overflow: hidden; }
  .gh { position: absolute; left: 0; top: 0; right: 0; height: 78%; overflow: hidden;
    -webkit-mask-image: linear-gradient(180deg, #000 35%, transparent 100%), linear-gradient(90deg, transparent 0%, #000 45%);
    -webkit-mask-composite: source-in;
    mask-image: linear-gradient(180deg, #000 35%, transparent 100%), linear-gradient(90deg, transparent 0%, #000 45%); mask-composite: intersect; animation: reveal 1.1s var(--ease-emph) both; }
  .gh img { width: 104%; height: 104%; margin: -2%; object-fit: cover; object-position: 70% 40%; }
  @keyframes reveal { from { opacity: 0; transform: scale(1.06); } }
  .back { position: absolute; left: 44px; top: 32px; z-index: 2; background: none; border: 0; padding: 0; font: inherit; font-size: 13.5px;
    color: var(--muted); font-weight: 600; cursor: pointer; transition: color var(--dur-ui), transform var(--dur-ui) var(--ease-out); }
  .back:hover { color: var(--text); transform: translateX(-3px); }
  .gi { position: absolute; left: 56px; bottom: 56px; width: min(720px, calc(100% - 340px)); z-index: 2; }
  .gi > * { animation: rise var(--dur-slow) var(--ease-emph) both; }
  .gi > :nth-child(2) { animation-delay: 80ms; } .gi > :nth-child(3) { animation-delay: 160ms; }
  .gi > :nth-child(4) { animation-delay: 240ms; } .gi > :nth-child(5) { animation-delay: 300ms; }
  @keyframes rise { from { opacity: 0; transform: translateY(16px); } }
  .title { margin: 12px 0 0; font-size: var(--fs-hero); font-weight: 900; letter-spacing: var(--track-display); line-height: 1; }
  .facts { display: flex; gap: 26px; margin: 18px 0 30px; font-size: 13.5px; color: var(--muted); flex-wrap: wrap; }
  .facts b { display: block; color: var(--text); font-size: 15px; margin-bottom: 2px; }
  .acts { display: flex; gap: 12px; align-items: center; }
  .sub { margin-top: 16px; font-size: 13px; color: var(--faint); }
  .more { position: absolute; right: 52px; bottom: 50px; z-index: 2; }
  .more :global(.btn:not(.primary)) { background: transparent; backdrop-filter: none; color: var(--muted); padding: 0 10px; }
  .more :global(.btn:not(.primary):hover) { color: var(--text); }
  .muted { color: var(--muted); }
  @media (max-width: 1100px) { .title { font-size: 44px; } .gi { width: calc(100% - 100px); bottom: 110px; } }
</style>
