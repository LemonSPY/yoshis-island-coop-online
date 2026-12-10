<script lang="ts">
  // The one right-hand sheet. Esc or the backdrop closes it (Back rule, docs/gui.md §3).
  import { fly, fade } from 'svelte/transition';
  import { cubicOut } from 'svelte/easing';
  import { onMount } from 'svelte';
  import IconButton from './IconButton.svelte';
  export let title: string;
  export let subtitle = '';
  export let onClose: () => void;
  export let width = 440;
  onMount(() => {
    const key = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose(); };
    window.addEventListener('keydown', key);
    return () => window.removeEventListener('keydown', key);
  });
</script>

<div class="backdrop" transition:fade={{ duration: 180 }} on:click={onClose} aria-hidden="true"></div>
<div class="sheet" style="width:min({width}px, calc(100% - 24px))" role="dialog" aria-label={title} transition:fly={{ x: 80, duration: 240, easing: cubicOut }}>
  <header>
    <div>
      <h2>{title}</h2>
      {#if subtitle}<p class="sub">{subtitle}</p>{/if}
    </div>
    <IconButton icon="x" label="Close" onClick={onClose} />
  </header>
  <div class="body"><slot /></div>
  {#if $$slots.footer}<footer><slot name="footer" /></footer>{/if}
</div>

<style>
  .backdrop { position: fixed; inset: 0; background: var(--backdrop); z-index: 40; }
  .sheet { position: fixed; top: 12px; right: 12px; bottom: 12px; z-index: 41;
    display: flex; flex-direction: column; background: var(--glass-sheet); border: 1px solid var(--line);
    border-radius: var(--radius-sheet); backdrop-filter: blur(24px) saturate(1.2); box-shadow: 0 24px 60px rgba(0,0,0,.45); }
  header { display: flex; justify-content: space-between; align-items: flex-start; gap: var(--space-3); padding: var(--space-6) var(--space-6) var(--space-3); }
  h2 { margin: 0; font-size: var(--fs-title); font-weight: 700; }
  .sub { margin: var(--space-1) 0 0; color: var(--muted); font-size: var(--fs-caption); }
  .body { flex: 1; overflow: auto; padding: 0 var(--space-6) var(--space-6); user-select: text; }
  footer { display: flex; flex-wrap: wrap; gap: var(--space-2); padding: var(--space-4) var(--space-6) var(--space-6); border-top: 1px solid var(--line); }
</style>
