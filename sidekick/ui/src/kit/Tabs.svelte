<script lang="ts">
  // Text tabs with a mint underline that slides between them.
  export let tabs: string[];
  export let active: string;
  export let onSelect: (tab: string) => void;
  let nav: HTMLElement;
  let x = 0, w = 0;
  $: if (nav && active) requestAnimationFrame(measure);
  function measure() {
    const el = nav?.querySelector<HTMLElement>('button.active');
    if (el) { x = el.offsetLeft; w = el.offsetWidth; }
  }
</script>

<svelte:window on:resize={measure} />
<nav class="tabs" aria-label="Sections" bind:this={nav}>
  {#each tabs as tab}
    <button class:active={tab === active} on:click={() => onSelect(tab)}>{tab}</button>
  {/each}
  <span class="ink" style="transform:translateX({x}px);width:{w}px" aria-hidden="true"></span>
</nav>

<style>
  .tabs { position: relative; display: flex; gap: 26px; padding-bottom: 9px; }
  button { background: none; border: 0; padding: 0; color: var(--muted); font: inherit; font-size: var(--fs-nav); font-weight: 600;
    cursor: pointer; transition: color var(--dur-ui); }
  button:hover, button.active { color: var(--text); }
  .ink { position: absolute; left: 0; bottom: 0; height: 2px; border-radius: 2px; background: var(--mint); box-shadow: 0 0 10px var(--mint-glow);
    transition: transform var(--dur-sheet) var(--ease-emph), width var(--dur-sheet) var(--ease-emph); }
</style>
