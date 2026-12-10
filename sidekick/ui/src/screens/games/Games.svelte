<script lang="ts">
  // My Games (mockup 2-games.png): title, search, Add game; filter chips and sort; the found-on-this-PC strip;
  // the cover grid with a dashed Add game tile at the end.
  import { app, search } from '../../shell/state';
  import Chip from '../../kit/Chip.svelte';
  import SlotBar from '../../kit/SlotBar.svelte';
  import SearchPill from '../../kit/SearchPill.svelte';
  import GameCard from './GameCard.svelte';
  import { getAction } from '../../registry';

  type Filter = 'All' | 'Co-op ready' | 'Solo only' | 'Needs setup';
  type Sort = 'Recently played' | 'Title' | 'Ready first';
  let filter = $state<Filter>('All');
  let sort = $state<Sort>('Recently played');
  let sortOpen = $state(false);

  const filters: Filter[] = ['All', 'Co-op ready', 'Solo only', 'Needs setup'];
  const sorts: Sort[] = ['Recently played', 'Title', 'Ready first'];
  const all = $derived($app?.games ?? []);
  const found = $derived($app?.found ?? []);
  const count = (f: Filter) => all.filter((g) => matches(g, f)).length;
  function matches(g: (typeof all)[number], f: Filter) {
    if (f === 'Co-op ready') return g.mode === 'coop' && g.installed;
    if (f === 'Solo only') return g.mode === 'solo';
    if (f === 'Needs setup') return !g.installed;
    return true;
  }
  const order = (g: (typeof all)[number]) => (g.lastPlayed ? 0 : g.installed ? 1 : 2);
  const shown = $derived(
    all
      .filter((g) => matches(g, filter))
      .filter((g) => g.title.toLowerCase().includes($search.trim().toLowerCase()))
      .sort((a, b) =>
        sort === 'Title' ? a.title.localeCompare(b.title)
        : sort === 'Ready first' ? Number(b.installed) - Number(a.installed) || a.title.localeCompare(b.title)
        : order(a) - order(b)),
  );
</script>

<section class="games">
  <header class="bar">
    <h1 class="page-title">My Games</h1>
    <SearchPill bind:value={$search} placeholder="Search your games" />
    <SlotBar slot="games.primary" limit={0} />
  </header>

  <div class="filters">
    <div class="chips" role="group" aria-label="Filter">
      {#each filters as f}
        <Chip label="{f} · {count(f)}" active={filter === f} onClick={() => (filter = f)} />
      {/each}
    </div>
    <div class="sort">
      <button onclick={() => (sortOpen = !sortOpen)} aria-expanded={sortOpen}>Sort: {sort} <span class="caret">▾</span></button>
      {#if sortOpen}
        <ul class="menu" role="menu">
          {#each sorts as s}<li><button role="menuitem" class:on={s === sort} onclick={() => { sort = s; sortOpen = false; }}>{s}</button></li>{/each}
        </ul>
      {/if}
    </div>
  </div>

  <div class="found" aria-label="Found on this PC">
    {#if $app?.scanning}
      <span class="eyebrow">Scanning</span>
      <span class="where">Checking file fingerprints on this PC. Nothing is uploaded.</span>
    {:else if found.length}
      <span class="eyebrow">Found {found.length} new game{found.length === 1 ? '' : 's'}</span>
      <span class="where">in {found[0].folder} · checked on this PC, nothing uploaded</span>
    {:else}
      <span class="eyebrow muted">Find your games</span>
      <span class="where">Scan a folder: SplitSync checks file fingerprints on this PC and uploads nothing.</span>
    {/if}
    <span class="grow"></span>
    <SlotBar slot={found.length ? 'games.found.primary' : 'games.secondary'} ctx={$app} size="sm" />
  </div>

  <div class="grid">
    {#each shown as g, i (g.id)}
      <GameCard game={g} index={i} />
    {:else}
      <p class="empty">No games match. Clear the search or pick another filter.</p>
    {/each}
    <button class="add" style="--i:{shown.length}" onclick={() => getAction('add-game')?.run()}>
      <span class="plus">+</span> Add game
    </button>
  </div>
</section>

<style>
  .games { display: flex; flex-direction: column; }
  .bar { display: flex; align-items: center; gap: 16px; margin-bottom: 26px; padding-right: 60px; }
  .bar h1 { margin-right: auto; }
  .filters { display: flex; gap: 8px; align-items: center; margin-bottom: 14px; }
  .chips { display: flex; gap: 8px; flex-wrap: wrap; }
  .sort { margin-left: auto; position: relative; }
  .sort > button { background: none; border: 0; color: var(--muted); font: inherit; font-size: 13px; cursor: pointer; }
  .sort > button:hover { color: var(--text); }
  .caret { font-size: 10px; }
  .menu { position: absolute; right: 0; top: calc(100% + 8px); z-index: 30; margin: 0; padding: 6px; list-style: none; min-width: 180px;
    background: var(--glass-sheet); border: 1px solid var(--line-strong); border-radius: var(--radius-card); backdrop-filter: blur(30px);
    box-shadow: 0 16px 40px rgba(0, 0, 0, .45); animation: pop var(--dur-ui) var(--ease-emph); transform-origin: top right; }
  @keyframes pop { from { opacity: 0; transform: scale(.96) translateY(-4px); } }
  .menu button { width: 100%; text-align: left; padding: 8px 12px; border: 0; border-radius: 8px; background: none; color: var(--text); font: inherit; font-size: 13px; cursor: pointer; }
  .menu button:hover { background: var(--glass-hover); }
  .menu button.on { color: var(--mint); }
  .found { display: flex; align-items: center; gap: 14px; padding: 14px 0 22px; border-bottom: 1px solid var(--line); font-size: 14px; }
  .found .eyebrow { font-size: 13px; flex: none; white-space: nowrap; }
  .found :global(.bar) { flex: none; flex-wrap: nowrap; }
  .where { color: var(--muted); min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .grow { flex: 1; }
  .grid { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 26px 22px; margin-top: 22px; }
  .empty { color: var(--muted); grid-column: 1 / -1; margin: 0; }
  .add { aspect-ratio: 3 / 4; border-radius: var(--radius-card); background: rgba(255, 255, 255, .03); border: 1.5px dashed rgba(255, 255, 255, .18);
    display: grid; place-items: center; align-content: center; gap: 4px; color: var(--muted); font: inherit; font-weight: 700; cursor: pointer;
    transition: background var(--dur-ui), border-color var(--dur-ui), color var(--dur-ui), transform var(--dur-ui) var(--ease-out);
    animation: rise var(--dur-slow) var(--ease-emph) both; animation-delay: calc(min(var(--i), 8) * 40ms + 80ms); }
  .add:hover { background: rgba(123, 224, 160, .06); border-color: var(--mint); color: var(--mint); transform: translateY(-4px); }
  .plus { font-size: 28px; font-weight: 300; line-height: 1; }
  @keyframes rise { from { opacity: 0; transform: translateY(14px); } }
  @media (max-width: 1250px) { .grid { grid-template-columns: repeat(4, minmax(0, 1fr)); } }
</style>
