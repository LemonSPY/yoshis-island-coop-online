<script lang="ts">
  // Home (mockup 1-home.png): tabs + search, the featured co-op conversion as a big art hero (auto-advancing),
  // recently added co-op, supported systems, and real release notes.
  import { onMount } from 'svelte';
  import { fade } from 'svelte/transition';
  import { app, search } from '../../shell/state';
  import { command, navigate } from '../../shell/ui';
  import Cover from '../../kit/Cover.svelte';
  import Tabs from '../../kit/Tabs.svelte';
  import SlotBar from '../../kit/SlotBar.svelte';
  import SearchPill from '../../kit/SearchPill.svelte';
  import Skeleton from '../../kit/Skeleton.svelte';
  import { artFor, ISLAND } from '../../demo/art';
  import { reduced } from '../../motion/timing';
  import type { Game } from '../../bridge/types';

  let tab = $state('Featured');
  let notes = $state<string[] | null>(null);
  let slide = $state(0);

  const games = $derived($app?.games ?? []);
  const heroes = $derived(games.filter((g) => g.mode === 'coop').slice(0, 4));
  const featured = $derived(heroes[slide % Math.max(heroes.length, 1)] ?? games[0]);
  const recent = $derived(tab === 'New co-op' ? games.filter((g) => g.mode === 'coop')
    : games.filter((g) => g.newlyAdded || g.status === 'testing' || g.mode === 'coop'));
  const systems = $derived([...new Set(games.map((g) => g.system))]);
  const statusLabel = (g: Game) => (g.installed ? (g.status === 'testing' ? 'In testing' : 'Playable') : 'Needs setup');
  const statusTone = (g: Game) => (g.installed ? (g.status === 'testing' ? 'amber' : '') : 'muted');

  onMount(() => {
    void command('whats-new', [], true).then((r) => (notes = r.ok ? (r.lines ?? []) : []));
    const timer = setInterval(() => { if (heroes.length > 1 && !reduced()) slide = (slide + 1) % heroes.length; }, 8000);
    return () => clearInterval(timer);
  });
</script>

<section class="home">
  <header class="bar">
    <Tabs tabs={['Featured', 'New co-op', 'Coming soon']} active={tab} onSelect={(t) => (tab = t)} />
    <SearchPill bind:value={$search} placeholder="Search games" onEnter={() => navigate('games')} />
  </header>

  {#if tab === 'Coming soon'}
    <div class="soon">
      <span class="eyebrow muted">On the way</span>
      <h2 class="section-title">More co-op conversions are in the works</h2>
      <p>Each one shows here with its status first. Nothing downloads until you add your own copy of the game.</p>
    </div>
  {:else if featured}
    <div class="hero">
      {#key featured.id}
        <div class="art" in:fade={{ duration: 700 }} out:fade={{ duration: 500 }}>
          <img src={ISLAND} alt="" style="filter:{artFor(featured.id).filter}" />
        </div>
      {/key}
      <div class="shade" aria-hidden="true"></div>
      {#key featured.id}
        <div class="copy" in:fade={{ duration: 400, delay: 150 }}>
          <span class="eyebrow">{featured.status === 'testing' ? 'Co-op in testing' : 'New co-op conversion'}</span>
          <h1 class="display">{featured.title}</h1>
          <p>Originally one player. Now the whole campaign is two-player, online or on one couch.{featured.installed ? '' : ' Add your own copy to play.'}</p>
          <div class="actions">
            {#if featured.installed}
              <SlotBar slot="game.primary" ctx={featured} size="lg" limit={0} />
            {:else}
              <SlotBar slot="home.hero" ctx={featured} size="lg" limit={0} />
            {/if}
            <button class="ghost" onclick={() => navigate('game', { gameId: featured.id })}>What changed for co-op</button>
          </div>
        </div>
      {/key}
      {#if heroes.length > 1}
        <div class="dots">
          {#each heroes as h, i (h.id)}<button class:on={i === slide % heroes.length} aria-label="Show {h.title}" onclick={() => (slide = i)}></button>{/each}
        </div>
      {/if}
    </div>
  {:else}
    <p class="muted">No games yet. Add your own copy in My Games.</p>
  {/if}

  {#if tab !== 'Coming soon'}
    <div class="row-h"><h2 class="section-title">{tab === 'New co-op' ? 'New co-op' : 'Recently added co-op'}</h2><button class="link" onclick={() => navigate('games')}>See all</button></div>
    <div class="strip">
      {#each recent.slice(0, 5) as g, i (g.id)}
        <button class="card" style="--i:{i}" onclick={() => navigate('game', { gameId: g.id })}>
          <Cover title={g.title} seed={g.id} ratio="strip" />
          <b>{g.title}</b>
          <span class="eyebrow {statusTone(g)}">{statusLabel(g)}</span>
        </button>
      {:else}
        <p class="muted">Nothing new yet.</p>
      {/each}
    </div>

    <div class="row-h"><h2 class="section-title">Supported systems</h2><span class="link">{systems.length === 1 ? '1 so far' : `All ${systems.length}`}</span></div>
    <div class="strip">
      {#each systems as sys, i}
        <div class="sys" style="--i:{i}">
          <Cover title={sys} seed={'system-' + sys} ratio="strip" />
          <div class="sys-label"><b>{sys}</b><small>{games.filter((g) => g.system === sys).length} games</small></div>
        </div>
      {/each}
    </div>

    <div class="row-h"><h2 class="section-title">What's new</h2></div>
    {#if notes === null}
      <div class="notes"><Skeleton h="14px" w="70%" /><Skeleton h="14px" w="50%" /></div>
    {:else}
      <ul class="notes">
        {#each notes as line}<li>{line}</li>{:else}<li class="muted">You're on the latest version.</li>{/each}
      </ul>
    {/if}
  {/if}
</section>

<style>
  .home { display: flex; flex-direction: column; }
  .bar { display: flex; align-items: center; justify-content: space-between; gap: 16px; margin-bottom: 26px; padding-right: 60px; }
  .hero { position: relative; height: 440px; flex: none; border-radius: var(--radius-lg); overflow: hidden; display: flex; flex-direction: column;
    justify-content: flex-end; padding: 46px 50px; box-shadow: 0 24px 60px rgba(0, 0, 0, .35); isolation: isolate; }
  .art { position: absolute; inset: 0; z-index: -2; overflow: hidden; }
  .art img { width: 100%; height: 100%; object-fit: cover; object-position: center 40%; animation: drift 24s ease-in-out infinite alternate; }
  @keyframes drift { from { transform: scale(1.02) translate(0, 0); } to { transform: scale(1.1) translate(-1.5%, -1%); } }
  .shade { position: absolute; inset: 0; z-index: -1;
    background: linear-gradient(90deg, rgba(5, 10, 12, .9) 0%, rgba(5, 10, 12, .4) 50%, rgba(5, 10, 12, 0) 75%); }
  .hero::after { content: ""; position: absolute; inset: 0; border-radius: inherit; box-shadow: inset 0 0 0 1px rgba(255, 255, 255, .1); pointer-events: none; }
  .copy { display: flex; flex-direction: column; align-items: flex-start; }
  .copy h1 { margin-top: 14px; }
  .copy p { font-size: 16px; line-height: 1.55; color: var(--muted); max-width: 470px; margin: 14px 0 26px; }
  .actions { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; }
  .ghost { height: var(--h-lg); padding: 0 28px; border: 0; border-radius: 14px; background: rgba(255, 255, 255, .1); color: var(--text);
    font: inherit; font-size: 16px; font-weight: 700; cursor: pointer; backdrop-filter: blur(12px); transition: background var(--dur-ui), transform var(--dur-fast); }
  .ghost:hover { background: rgba(255, 255, 255, .16); }
  .ghost:active { transform: scale(.97); }
  .dots { position: absolute; right: 30px; bottom: 30px; display: flex; gap: 6px; }
  .dots button { width: 8px; height: 8px; padding: 0; border: 0; border-radius: 4px; background: rgba(255, 255, 255, .3); cursor: pointer;
    transition: width var(--dur-sheet) var(--ease-emph), background var(--dur-ui); }
  .dots button.on { width: 24px; background: #fff; }
  .row-h { display: flex; align-items: baseline; justify-content: space-between; margin: 30px 0 14px; }
  .link { background: none; border: 0; padding: 0; font: inherit; font-size: 13px; color: var(--muted); font-weight: 600; cursor: pointer; }
  button.link:hover { color: var(--text); }
  .strip { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 20px; }
  .card { display: flex; flex-direction: column; align-items: flex-start; gap: 0; padding: 0; border: 0; background: none; color: var(--text);
    font: inherit; text-align: left; cursor: pointer; animation: rise var(--dur-slow) var(--ease-emph) both; animation-delay: calc(var(--i) * 50ms + 120ms); }
  .card :global(.cover) { transition: transform var(--dur-ui) var(--ease-out), box-shadow var(--dur-ui) var(--ease-out); }
  .card:hover :global(.cover) { transform: translateY(-4px); box-shadow: var(--shadow-lift); }
  .card:hover :global(img) { transform: scale(1.05); }
  .card b { margin-top: 10px; font-size: 14.5px; font-weight: 700; }
  .card .eyebrow { margin-top: 2px; text-transform: none; letter-spacing: .02em; font-size: 12px; }
  .card .eyebrow::before { box-shadow: none; }
  .sys { position: relative; animation: rise var(--dur-slow) var(--ease-emph) both; animation-delay: calc(var(--i) * 50ms + 220ms); }
  .sys :global(img) { filter: saturate(.3) brightness(.75) !important; }
  .sys-label { position: absolute; left: 16px; bottom: 14px; display: flex; flex-direction: column; text-shadow: 0 2px 12px rgba(0, 0, 0, .6); }
  .sys-label b { font-size: 18px; font-weight: 800; letter-spacing: -.02em; }
  .sys-label small { color: var(--muted); font-size: 12px; }
  @keyframes rise { from { opacity: 0; transform: translateY(12px); } }
  .notes { margin: 0; padding: 0 0 0 18px; color: var(--muted); display: flex; flex-direction: column; gap: 8px; max-width: 760px; }
  .soon { padding: 60px 0 20px; display: flex; flex-direction: column; gap: 10px; }
  .soon p, .muted { margin: 0; color: var(--muted); }
  @media (max-width: 1200px) { .strip { grid-template-columns: repeat(4, minmax(0, 1fr)); } .strip > :nth-child(5) { display: none; } }
  :global([data-reduce-motion='true']) .art img { animation: none; }
</style>
