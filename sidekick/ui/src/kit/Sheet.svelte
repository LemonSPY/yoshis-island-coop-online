<script lang="ts">
  // The one right-hand sheet (mockup 4-host.png): full height, flush right, denser glass over a dim.
  // Esc or the backdrop closes it (Back rule, docs/gui.md §3).
  import { fly, fade } from 'svelte/transition';
  import { quintOut } from 'svelte/easing';
  import { onMount } from 'svelte';
  export let title: string;
  export let subtitle = '';
  export let onClose: () => void;
  export let width = 470;
  onMount(() => {
    const key = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose(); };
    window.addEventListener('keydown', key);
    return () => window.removeEventListener('keydown', key);
  });
</script>

<div class="dim" transition:fade={{ duration: 220 }} on:click={onClose} aria-hidden="true"></div>
<div class="sheet" style="width:min({width}px, calc(100% - 24px))" role="dialog" aria-label={title}
  in:fly={{ x: 120, duration: 420, easing: quintOut, opacity: 0 }} out:fly={{ x: 80, duration: 220, opacity: 0 }}>
  <header>
    <div>
      <h2>{title}</h2>
      {#if subtitle}<p class="sub">{subtitle}</p>{/if}
    </div>
    <button class="x" aria-label="Close" on:click={onClose}>
      <svg viewBox="0 0 12 12"><path d="M3 3l6 6M9 3l-6 6" /></svg>
    </button>
  </header>
  <div class="body"><slot /></div>
  {#if $$slots.footer}<footer><slot name="footer" /></footer>{/if}
</div>

<style>
  .dim { position: absolute; inset: 0; background: var(--backdrop); z-index: 40; }
  .sheet { position: absolute; top: 0; right: 0; bottom: 0; z-index: 41; display: flex; flex-direction: column;
    background: var(--glass-sheet); backdrop-filter: blur(34px) saturate(170%); border-left: 1px solid rgba(255, 255, 255, .12);
    box-shadow: -30px 0 80px rgba(0, 0, 0, .4); }
  header { display: flex; justify-content: space-between; align-items: flex-start; gap: var(--space-3); padding: 34px 34px 0; }
  h2 { margin: 0; font-size: 24px; font-weight: 800; letter-spacing: -.02em; }
  .sub { margin: 6px 0 0; color: var(--muted); font-size: 13px; }
  .x { width: 32px; height: 32px; margin: -2px -6px 0 0; display: grid; place-items: center; border: 0; border-radius: 10px; background: transparent;
    color: var(--faint); cursor: pointer; transition: color var(--dur-ui), background var(--dur-ui), transform var(--dur-ui) var(--ease-out); }
  .x:hover { color: var(--text); background: var(--glass-hover); transform: rotate(90deg); }
  .x svg { width: 13px; height: 13px; fill: none; stroke: currentColor; stroke-width: 1.5; }
  .body { flex: 1; overflow: auto; padding: 18px 34px 30px; user-select: text; display: flex; flex-direction: column; }
  footer { display: flex; gap: 10px; padding: 0 34px 30px; }
</style>
