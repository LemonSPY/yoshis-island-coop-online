<script lang="ts">
  // Mods: the same list the terminal prints (`mods`). Install and remove stay in the terminal until the UI lands them.
  import { onMount } from 'svelte';
  import { command } from '../../shell/ui';
  import SlotBar from '../../kit/SlotBar.svelte';
  import type { Game } from '../../bridge/types';

  let { ctx }: { ctx?: Game } = $props();
  let lines = $state<string[] | null>(null);
  let error = $state('');

  async function load() {
    if (!ctx) return;
    const result = await command('mods', [ctx.id], true);
    lines = result.lines ?? [];
    error = result.ok ? '' : result.error ?? '';
  }
  onMount(load);
</script>

<div class="mods">
  {#if error}<p class="err">{error}</p>{/if}
  {#if lines === null}
    <p class="muted">Loading…</p>
  {:else}
    <pre>{lines.join('\n') || 'No mods for this game yet.'}</pre>
  {/if}
  <footer><SlotBar slot="mods.footer" ctx={ctx} /></footer>
</div>

<style>
  .mods { display: flex; flex-direction: column; gap: var(--space-3); }
  pre { margin: 0; white-space: pre-wrap; font: 12px/1.5 ui-monospace, Menlo, Consolas, monospace; color: var(--muted); user-select: text; }
  .muted { color: var(--muted); }
  .err { color: var(--coral); margin: 0; }
  footer { display: flex; padding-top: var(--space-4); border-top: 1px solid var(--line); }
</style>
