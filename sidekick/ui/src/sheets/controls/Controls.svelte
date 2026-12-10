<script lang="ts">
  // Controls: default device (live, same as the terminal's `device`). Diagram and binding table are coming soon.
  import { app } from '../../shell/state';
  import { command } from '../../shell/ui';
  import Chip from '../../kit/Chip.svelte';
  import Badge from '../../kit/Badge.svelte';
  import type { Game } from '../../bridge/types';

  let { ctx }: { ctx?: Game } = $props();
  const device = $derived($app?.settings?.device ?? 'Xbox controller');
  async function pick(value: string) {
    await command('device', [value === 'Keyboard' ? 'keyboard' : 'xbox'], true);
    await command('settings', [], true);
  }
</script>

<div class="controls">
  <p class="muted">{ctx?.title ?? 'Default'} · per-game binding is coming soon.</p>
  <h3>Device</h3>
  <div class="chips">
    {#each ['Xbox controller', 'Keyboard'] as d}
      <Chip label={d} active={device === d} onClick={() => pick(d)} />
    {/each}
  </div>
  <h3>Bindings</h3>
  <div class="placeholder" aria-label="Controller diagram">
    <span>Live diagram and binding table</span>
  </div>
  <div class="row"><Badge tone="muted">Coming soon</Badge></div>
</div>

<style>
  .controls { display: flex; flex-direction: column; gap: var(--space-4); }
  .muted { margin: 0; color: var(--muted); }
  h3 { margin: var(--space-3) 0 0; font-size: 13px; font-weight: 700; color: var(--muted); }
  .chips { display: flex; gap: var(--space-2); }
  .placeholder { height: 160px; border-radius: var(--radius-lg); border: 1px dashed var(--line); display: grid; place-items: center; color: var(--faint); }
  .row { display: flex; }
</style>
