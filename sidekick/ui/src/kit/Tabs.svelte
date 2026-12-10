<script lang="ts">
  export let tabs: string[];
  export let active: string;
  export let onSelect: (tab: string) => void;
</script>

<nav class="tabs" aria-label="Sections">
  {#each tabs as tab}
    <button class:active={tab === active} on:click={() => onSelect(tab)}>{tab}</button>
  {/each}
</nav>

<style>
  .tabs { display: flex; gap: var(--space-6); }
  button { background: none; border: 0; padding: 6px 0; color: var(--muted); font: inherit; font-size: 15px; font-weight: 600; cursor: pointer;
    border-bottom: 2px solid transparent; }
  button:hover { color: var(--text); }
  button.active { color: var(--text); border-bottom-color: var(--mint); }
</style>
