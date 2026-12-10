<script lang="ts">
  export let label: string;
  export let active = false;
  export let onClick: (() => void) | undefined = undefined;
</script>

<button class="chip" class:active on:click={() => onClick?.()} aria-pressed={active}>{label}</button>

<style>
  .chip { padding: 8px 15px; border-radius: var(--radius-pill); border: 0; background: transparent; color: var(--muted);
    font: inherit; font-size: 13px; font-weight: 600; cursor: pointer;
    transition: background var(--dur-ui), color var(--dur-ui), transform var(--dur-fast) var(--ease-out); }
  .chip:hover { color: var(--text); background: rgba(255, 255, 255, .06); }
  .chip:active { transform: scale(0.97); }
  .chip.active { background: rgba(255, 255, 255, .12); color: var(--text); }
</style>
