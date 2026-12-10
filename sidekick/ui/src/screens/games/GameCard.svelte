<script lang="ts">
  // One cover card. Hover/focus slides up Host and Solo from the game.card.hover slot (docs/gui.md §4).
  import Cover from '../../kit/Cover.svelte';
  import Badge from '../../kit/Badge.svelte';
  import SlotBar from '../../kit/SlotBar.svelte';
  import { navigate } from '../../shell/ui';
  import type { Game } from '../../bridge/types';

  let { game }: { game: Game } = $props();

  const badge = $derived(
    game.status === 'testing' ? { text: 'Co-op in testing', tone: 'amber' as const }
    : game.newlyAdded ? { text: 'New', tone: 'mint' as const } : null,
  );
  const next = $derived(!game.installed ? 'Pick the game file' : game.lastPlayed || 'Never played');
</script>

<div class="card" class:setup={!game.installed}>
  <button class="open" onclick={() => navigate('game', { gameId: game.id })} aria-label="Open {game.title}">
    <Cover title={game.title} seed={game.id}>
      {#if badge}<span class="corner"><Badge tone={badge.tone}>{badge.text}</Badge></span>{/if}
    </Cover>
  </button>
  {#if game.installed}
    <div class="hover"><SlotBar slot="game.card.hover" ctx={game} size="sm" /></div>
  {/if}
  <div class="meta">
    <div class="title">{game.title}</div>
    <div class="sub">
      <span>{next}</span>
      <span class="mode" data-mode={game.mode}>● {game.mode === 'coop' ? 'Co-op' : 'Solo'}</span>
    </div>
    {#if !game.installed}
      <SlotBar slot="game.card.needs_setup" ctx={game} size="sm" />
    {/if}
  </div>
</div>

<style>
  .card { position: relative; display: flex; flex-direction: column; gap: 8px; min-width: 0; }
  .open { all: unset; cursor: pointer; display: block; border-radius: var(--radius-md); transition: transform var(--dur-ui) var(--ease-out); }
  .open:hover { transform: translateY(-4px); }
  .open:focus-visible { box-shadow: var(--focus-ring); }
  .corner { position: absolute; left: 10px; top: 10px; }
  .hover { position: absolute; left: 10px; right: 10px; top: 0; bottom: 0; display: flex; align-items: flex-end; justify-content: center;
    padding-bottom: 60px; opacity: 0; transform: translateY(8px); transition: opacity var(--dur-ui), transform var(--dur-ui) var(--ease-out); pointer-events: none; }
  .card:hover .hover, .card:focus-within .hover { opacity: 1; transform: none; pointer-events: auto; }
  .meta { display: flex; flex-direction: column; gap: 2px; }
  .title { font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .sub { display: flex; justify-content: space-between; gap: 8px; color: var(--muted); font-size: var(--fs-caption); }
  .mode { font-weight: 700; color: var(--muted); white-space: nowrap; }
  .mode[data-mode='coop'] { color: var(--mint); }
  .card.setup .title { color: var(--muted); }
</style>
