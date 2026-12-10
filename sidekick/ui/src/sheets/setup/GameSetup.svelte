<script lang="ts">
  // Game setup: point SplitSync at the game file (game-path). Auto-detect and file picking come later.
  import { app } from '../../shell/state';
  import Field from '../../kit/Field.svelte';
  import SlotBar from '../../kit/SlotBar.svelte';
  import Badge from '../../kit/Badge.svelte';
  import type { Game } from '../../bridge/types';
  import { untrack } from 'svelte';

  let { ctx }: { ctx?: Game } = $props();
  let path = $state('');
  let target = $state<string>(untrack(() => ctx?.id ?? ''));   // initial pick; the sheet remounts per open
  const games = $derived($app?.games ?? []);
  const c = $derived({ game: games.find((g) => g.id === target), path });
</script>

<div class="setup">
  {#if !ctx}
    <div class="stack">
      <span class="label">Game</span>
      <div class="chips">
        {#each games as g}
          <button class="pick" class:on={target === g.id} onclick={() => (target = g.id)}>{g.title}</button>
        {/each}
      </div>
    </div>
  {/if}
  <Field label="Path to the game file" bind:value={path} placeholder="D:\Games\Roms\..." hint="Paste the full path. A file picker arrives with folder scanning." />
  <div class="row"><Badge tone="muted">Coming soon</Badge></div>
  <footer><SlotBar slot="setup.footer" ctx={c} /></footer>
</div>

<style>
  .setup { display: flex; flex-direction: column; gap: var(--space-4); }
  .stack { display: flex; flex-direction: column; gap: var(--space-2); }
  .label { color: var(--muted); font-size: var(--fs-caption); font-weight: 600; }
  .chips { display: flex; flex-wrap: wrap; gap: var(--space-2); }
  .pick { background: var(--glass-raised); color: var(--muted); border: 0; border-radius: 999px; padding: 6px 12px; font: inherit; font-size: var(--fs-caption); cursor: pointer; }
  .pick.on { color: var(--text); outline: 1px solid var(--mint); }
  .row { display: flex; }
  footer { padding-top: var(--space-4); border-top: 1px solid var(--line); }
</style>
