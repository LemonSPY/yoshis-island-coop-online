<script lang="ts">
  // One cover card (mockup 2-games.png). Hover lifts it with a mint ring and slides up Host and Solo.
  import Cover from '../../kit/Cover.svelte';
  import SlotBar from '../../kit/SlotBar.svelte';
  import { navigate } from '../../shell/ui';
  import type { Game } from '../../bridge/types';

  let { game, index = 0 }: { game: Game; index?: number } = $props();

  const badge = $derived(game.status === 'testing' ? 'Co-op in testing' : game.newlyAdded ? 'New' : '');
  const next = $derived(!game.installed ? 'Pick the game file' : game.lastPlayed || 'Never played');
  const tag = $derived(!game.installed ? { t: 'Needs setup', c: 'amber' } : game.mode === 'coop' ? { t: 'Co-op', c: '' } : { t: 'Solo', c: 'muted' });
</script>

<div class="card" class:setup={!game.installed} style="--i:{index}">
  <div class="wrap">
  <button class="open" onclick={() => navigate('game', { gameId: game.id })} aria-label="Open {game.title}">
    <Cover title={game.title} seed={game.id} src={game.art?.cover?.startsWith('http') || game.art?.cover?.startsWith('data:image') ? game.art.cover : ''}>
      {#if badge}<span class="badge">{badge}</span>{/if}
    </Cover>
  </button>
  {#if game.installed}
    <div class="play"><SlotBar slot="game.card.hover" ctx={game} size="sm" limit={1} /></div>
  {/if}
  </div>
  <div class="cap">
    <b>{game.title}</b>
    <div class="meta"><small>{next}</small><span class="eyebrow {tag.c}">{tag.t}</span></div>
    {#if !game.installed}<div class="fix"><SlotBar slot="game.card.needs_setup" ctx={game} size="sm" limit={0} /></div>{/if}
  </div>
</div>

<style>
  .card { position: relative; display: flex; flex-direction: column; min-width: 0;
    animation: rise var(--dur-slow) var(--ease-emph) both; animation-delay: calc(min(var(--i), 8) * 40ms + 60ms); }
  @keyframes rise { from { opacity: 0; transform: translateY(14px); } }
  .open { all: unset; cursor: pointer; display: block; border-radius: var(--radius-card); }
  .open :global(.cover) { transition: box-shadow var(--dur-ui) var(--ease-out); }
  .card:hover .wrap, .card:focus-within .wrap { transform: translateY(-4px); }
  .wrap { transition: transform var(--dur-ui) var(--ease-out); }
  .card:hover .open :global(.cover), .card:focus-within .open :global(.cover) { box-shadow: var(--shadow-lift), 0 0 0 2px var(--mint); }
  .card:hover .open :global(img) { transform: scale(1.06); }
  .open:focus-visible { box-shadow: none; }
  .badge { position: absolute; left: 10px; top: 10px; z-index: 1; font-size: 10.5px; font-weight: 800; letter-spacing: .06em; text-transform: uppercase;
    padding: 4px 8px; border-radius: 7px; background: rgba(0, 0, 0, .6); backdrop-filter: blur(6px); }
  /* Host / Solo slide up inside the cover on hover. Glass, with mint for the primary. */
  .wrap { position: relative; }
  .play { position: absolute; left: 10px; right: 10px; bottom: 6px; z-index: 2; display: flex; opacity: 0; transform: translateY(8px);
    pointer-events: none; transition: opacity var(--dur-ui), transform var(--dur-ui) var(--ease-out); }
  .play :global(.bar) { width: 100%; flex-wrap: nowrap; gap: 6px; }
  .play :global(.btn) { flex: 1; backdrop-filter: blur(10px); }
  .play :global(.btn:not(.primary)) { background: rgba(255, 255, 255, .18); }
  .card:hover .play, .card:focus-within .play { opacity: 1; transform: none; pointer-events: auto; }
  .cap { margin-top: 10px; }
  .cap b { display: block; font-size: 14.5px; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .meta { display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-top: 3px; }
  .meta small { font-size: 12.5px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .meta .eyebrow { text-transform: none; letter-spacing: .02em; font-size: 12px; white-space: nowrap; }
  .meta .eyebrow::before { box-shadow: none; }
  .fix { margin-top: 8px; }
  .card.setup .open :global(img) { filter: saturate(.25) brightness(.7) !important; }
</style>
