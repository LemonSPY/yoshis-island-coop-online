<script lang="ts">
  // My Games: search, filter chips, sort, the found-games strip (planned: rom-scan), and the cover grid.
  import { app } from '../../shell/state';
  import Chip from '../../kit/Chip.svelte';
  import SlotBar from '../../kit/SlotBar.svelte';
  import Field from '../../kit/Field.svelte';
  import GameCard from './GameCard.svelte';

  type Filter = 'All' | 'Co-op ready' | 'Solo only' | 'Needs setup';
  let filter = $state<Filter>('All');
  let query = $state('');
  let sort = $state<'Title' | 'Ready first'>('Title');

  const filters: Filter[] = ['All', 'Co-op ready', 'Solo only', 'Needs setup'];
  const all = $derived($app?.games ?? []);
  const count = (f: Filter) => all.filter((g) => matches(g, f)).length;
  function matches(g: (typeof all)[number], f: Filter) {
    if (f === 'Co-op ready') return g.mode === 'coop' && g.installed;
    if (f === 'Solo only') return g.mode === 'solo';
    if (f === 'Needs setup') return !g.installed;
    return true;
  }
  const shown = $derived(
    all
      .filter((g) => matches(g, filter))
      .filter((g) => g.title.toLowerCase().includes(query.trim().toLowerCase()))
      .sort((a, b) => (sort === 'Ready first' ? Number(b.installed) - Number(a.installed) : 0) || a.title.localeCompare(b.title)),
  );
</script>

<section class="games">
  <header class="top">
    <h1>My Games</h1>
    <div class="tools">
      <div class="search"><Field label="Search" bind:value={query} placeholder="Search your games" /></div>
      <SlotBar slot="games.primary" />
    </div>
  </header>

  <div class="bar">
    <div class="chips" role="group" aria-label="Filter">
      {#each filters as f}
        <Chip label="{f} · {count(f)}" active={filter === f} onClick={() => (filter = f)} />
      {/each}
    </div>
    <label class="sort">Sort
      <select bind:value={sort}><option>Title</option><option>Ready first</option></select>
    </label>
  </div>

  <div class="found" aria-label="Found on this PC">
    <span class="dot"></span>
    <span class="text"><b>Found games</b> on this PC appear here. Scanning checks file fingerprints locally and uploads nothing.</span>
    <SlotBar slot="games.found.primary" />
    <SlotBar slot="games.secondary" />
  </div>

  <div class="grid">
    {#each shown as g (g.id)}
      <GameCard game={g} />
    {:else}
      <p class="empty">No games match. Clear the search or pick another filter.</p>
    {/each}
  </div>
</section>

<style>
  .games { display: flex; flex-direction: column; gap: var(--space-5); }
  .top { display: flex; justify-content: space-between; align-items: flex-end; gap: var(--space-6); flex-wrap: wrap; }
  h1 { margin: 0; font-size: var(--fs-display); font-weight: 800; letter-spacing: -0.02em; }
  .tools { display: flex; align-items: flex-end; gap: var(--space-3); }
  .search { width: 280px; }
  .search :global(input) { height: 40px; }
  .bar { display: flex; justify-content: space-between; align-items: center; gap: var(--space-4); flex-wrap: wrap; }
  .chips { display: flex; gap: 4px; flex-wrap: wrap; }
  .sort { color: var(--muted); font-size: var(--fs-caption); display: flex; gap: 8px; align-items: center; }
  select { background: var(--glass-raised); color: var(--text); border: 0; border-radius: var(--radius-sm); padding: 6px 10px; font: inherit; }
  .found { display: flex; align-items: center; gap: var(--space-3); padding-bottom: var(--space-4); border-bottom: 1px solid var(--line); }
  .found .dot { width: 8px; height: 8px; border-radius: 50%; background: var(--mint); flex: none; }
  .found .text { flex: 1; color: var(--muted); font-size: var(--fs-caption); }
  .found b { color: var(--text); }
  .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(180px, 1fr)); gap: var(--space-6) var(--space-5); }
  .empty { color: var(--muted); grid-column: 1 / -1; }
</style>
