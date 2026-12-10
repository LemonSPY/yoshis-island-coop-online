<script lang="ts">
  // Game page: full art fading into the glass, three facts, the primary row (Host / Solo / Join), and quiet links.
  import { app, route as routeStore } from '../../shell/state';
  import { navigate } from '../../shell/ui';
  import Cover from '../../kit/Cover.svelte';
  import Badge from '../../kit/Badge.svelte';
  import SlotBar from '../../kit/SlotBar.svelte';

  const game = $derived(($app?.games ?? []).find((g) => g.id === $routeStore.gameId));
</script>

{#if game}
  <section class="page">
    <button class="back" onclick={() => navigate('games')}>← My Games</button>
    <div class="hero">
      <Cover title={game.title} ratio="16:9" seed={game.id} fill />
      <div class="fade" aria-hidden="true"></div>
      <div class="over">
        <Badge tone={game.mode === 'coop' ? 'mint' : 'muted'}>{game.mode === 'coop' ? 'Co-op' : 'Solo'}</Badge>
        <h1 class="title">{game.title}</h1>
        <div class="facts">
          <div><small>Your save</small><b>{game.save ?? 'No save yet'}</b></div>
          <div><small>Build</small><b>{game.installed ? 'Installed' : 'Not installed'}</b></div>
          <div><small>Controller</small><b>{game.controller ?? 'Not set'}</b></div>
        </div>
        {#if !game.installed}
          <p class="why">Pick the game file to play. <SlotBar slot="game.card.needs_setup" ctx={game} size="sm" /></p>
        {/if}
        <div class="primary"><SlotBar slot="game.primary" ctx={game} /></div>
      </div>
    </div>
    <footer class="links">
      <SlotBar slot="game.links" ctx={game} size="sm" align="end" />
    </footer>
  </section>
{:else}
  <p class="muted">That game is not in your library.</p>
{/if}

<style>
  .page { display: flex; flex-direction: column; gap: var(--space-4); min-height: 100%; }
  .back { align-self: flex-start; background: none; border: 0; color: var(--muted); font: inherit; cursor: pointer; padding: 0; }
  .back:hover { color: var(--text); }
  .hero { position: relative; margin: 0 -36px; height: 64vh; min-height: 440px; overflow: hidden; display: flex; align-items: flex-end; }
  .fade { position: absolute; inset: 0; background: linear-gradient(0deg, var(--glass-tint) 4%, transparent 55%), linear-gradient(90deg, rgba(10,14,22,.7), transparent 65%); }
  .over { position: relative; display: flex; flex-direction: column; align-items: flex-start; gap: var(--space-4); padding: 0 var(--space-10) var(--space-10); max-width: 760px; }
  .title { margin: 0; font-size: 64px; font-weight: 800; letter-spacing: -0.02em; line-height: 1.05; }
  .facts { display: grid; grid-template-columns: repeat(3, auto); gap: var(--space-8); justify-content: start; }
  .facts small { display: block; color: var(--faint); font-size: 11px; text-transform: uppercase; letter-spacing: .06em; font-weight: 700; }
  .facts b { font-weight: 600; }
  .primary { display: flex; margin-top: var(--space-2); }
  .why { margin: 0; color: var(--muted); display: flex; align-items: center; gap: var(--space-3); font-size: var(--fs-caption); }
  .links { display: flex; justify-content: flex-end; margin-top: var(--space-2); }
  .muted { color: var(--muted); }
  @media (max-width: 760px) { .facts { grid-template-columns: 1fr; gap: var(--space-4); } .title { font-size: 32px; } }
</style>
