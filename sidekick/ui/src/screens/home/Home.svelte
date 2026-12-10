<script lang="ts">
  // Home: featured co-op conversion, recently added co-op, supported systems, and real release notes.
  import { onMount } from 'svelte';
  import { app } from '../../shell/state';
  import { command, navigate } from '../../shell/ui';
  import Cover from '../../kit/Cover.svelte';
  import Tabs from '../../kit/Tabs.svelte';
  import Badge from '../../kit/Badge.svelte';
  import SlotBar from '../../kit/SlotBar.svelte';
  import Skeleton from '../../kit/Skeleton.svelte';
  import type { Game } from '../../bridge/types';

  let tab = $state('Featured');
  let notes = $state<string[] | null>(null);

  const games = $derived($app?.games ?? []);
  const featured = $derived(games.find((g) => g.installed && g.mode === 'coop') ?? games[0]);
  const recent = $derived(games.filter((g) => g.newlyAdded || g.status === 'testing'));
  const systems = $derived([...new Set(games.map((g) => g.system))]);
  const statusLabel = (g: Game) => (g.installed ? (g.status === 'testing' ? 'In testing' : 'Playable') : 'Needs setup');
  const statusTone = (g: Game) => (g.installed ? (g.status === 'testing' ? 'amber' : 'mint') : 'muted');

  onMount(async () => {
    const result = await command('whats-new', [], true);
    notes = result.ok ? (result.lines ?? []) : [];
  });
</script>

<section class="home">
  <header class="top">
    <Tabs tabs={['Featured', 'New co-op', 'Coming soon']} active={tab} onSelect={(t) => (tab = t)} />
  </header>

  {#if tab === 'Coming soon'}
    <p class="muted">Planned conversions show here with the feature they wait on. Nothing is downloaded until you add your own copy.</p>
  {:else if featured}
    <div class="hero">
      <Cover title={featured.title} ratio="16:9" seed={featured.id} fill />
      <div class="fade" aria-hidden="true"></div>
      <div class="copy">
        <Badge tone="mint">New co-op conversion</Badge>
        <h1>{featured.title}</h1>
        <p>Originally one player. Now the whole campaign is two-player, online or on one couch.</p>
        <div class="actions">
          {#if featured.installed}
            <SlotBar slot="game.primary" ctx={featured} />
          {:else}
            <SlotBar slot="home.hero" ctx={featured} />
          {/if}
        </div>
      </div>
    </div>
  {:else}
    <p class="muted">No games yet. Add your own copy in My Games.</p>
  {/if}

  {#if tab !== 'Coming soon'}
    <section class="row-block">
      <div class="head"><h2>{tab === 'New co-op' ? 'New co-op' : 'Recently added co-op'}</h2><button class="all" onclick={() => navigate('games')}>All games</button></div>
      <div class="cards">
        {#each (tab === 'New co-op' ? games.filter((g) => g.mode === 'coop') : recent) as g (g.id)}
          <button class="card" onclick={() => navigate('game', { gameId: g.id })}>
            <Cover title={g.title} seed={g.id} />
            <b>{g.title}</b>
            <span class="st" data-tone={statusTone(g)}>● {statusLabel(g)}</span>
          </button>
        {:else}
          <p class="muted">Nothing new yet.</p>
        {/each}
      </div>
    </section>

    <section class="row-block">
      <div class="head"><h2>Supported systems</h2><span class="muted">{systems.length} so far</span></div>
      <div class="systems">
        {#each systems as sys}
          <div class="sys"><b>{sys}</b><small>{games.filter((g) => g.system === sys).length} games</small></div>
        {/each}
      </div>
    </section>

    <section class="row-block">
      <div class="head"><h2>What's new</h2></div>
      {#if notes === null}
        <Skeleton h="14px" w="80%" /><Skeleton h="14px" w="60%" />
      {:else}
        <ul class="notes">
          {#each notes as line}<li>{line}</li>{:else}<li class="muted">No release notes yet.</li>{/each}
        </ul>
      {/if}
    </section>
  {/if}
</section>

<style>
  .home { display: flex; flex-direction: column; gap: var(--space-8); }
  .top { display: flex; justify-content: space-between; align-items: center; }
  .hero { position: relative; height: 380px; border-radius: var(--radius-lg); overflow: hidden; display: flex; align-items: flex-end; }
  .fade { position: absolute; inset: 0; background: linear-gradient(0deg, rgba(10,14,22,.92) 0%, rgba(10,14,22,.35) 45%, transparent 70%), linear-gradient(90deg, rgba(10,14,22,.55), transparent 60%); }
  .copy { position: relative; display: flex; flex-direction: column; align-items: flex-start; gap: var(--space-3); padding: var(--space-8); max-width: 620px; }
  h1 { margin: 0; font-size: 48px; font-weight: 800; letter-spacing: -0.02em; line-height: 1.05; }
  .copy p { margin: 0; color: var(--muted); font-size: 15px; max-width: 46ch; }
  .actions { display: flex; gap: var(--space-2); margin-top: var(--space-2); }
  .row-block { display: flex; flex-direction: column; gap: var(--space-4); }
  .head { display: flex; justify-content: space-between; align-items: baseline; }
  h2 { margin: 0; font-size: var(--fs-title); font-weight: 700; }
  .all { background: none; border: 0; color: var(--muted); font: inherit; cursor: pointer; }
  .cards { display: grid; grid-template-columns: repeat(auto-fill, minmax(170px, 1fr)); gap: var(--space-5); }
  .card { display: flex; flex-direction: column; gap: 6px; text-align: left; background: none; border: 0; color: var(--text); font: inherit; cursor: pointer; padding: 0; }
  .card b { font-weight: 700; margin-top: 4px; }
  .st { font-size: var(--fs-caption); font-weight: 600; color: var(--muted); }
  .st[data-tone='mint'] { color: var(--mint); }
  .st[data-tone='amber'] { color: var(--amber); }
  .systems { display: flex; gap: var(--space-3); flex-wrap: wrap; }
  .sys { display: flex; flex-direction: column; min-width: 120px; padding: var(--space-3) var(--space-4); border-radius: var(--radius-md); background: var(--glass-raised); }
  .sys small, .muted { color: var(--muted); }
  .notes { margin: 0; padding-left: 18px; color: var(--muted); display: flex; flex-direction: column; gap: 6px; }
  .muted { margin: 0; color: var(--muted); }
</style>
