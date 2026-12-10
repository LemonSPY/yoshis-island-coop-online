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
  button { background: none; border: 0; padding: var(--space-1) 0; border-radius: var(--radius-sm); color: var(--muted); font: inherit; font-size: var(--fs-body); font-weight: 600;
    cursor: pointer; border-bottom: 2px solid transparent; transition: color var(--dur-ui), border-color var(--dur-ui); }
  button:hover { color: var(--text); }
  button:active { transform: scale(0.97); }
  button.active { color: var(--text); border-bottom-color: var(--mint); }
</style>
