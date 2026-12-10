<script lang="ts">
  export let label: string;
  export let active = false;
  export let onClick: (() => void) | undefined = undefined;
</script>

<button class="chip" class:active on:click={() => onClick?.()} aria-pressed={active}>{label}</button>

<style>
  .chip { height: 30px; padding: 0 14px; border-radius: 999px; border: 0; background: transparent; color: var(--muted);
    font: inherit; font-size: var(--fs-caption); font-weight: 600; cursor: pointer; transition: background var(--dur-ui), color var(--dur-ui); }
  .chip:hover { color: var(--text); }
  .chip.active { background: var(--glass-raised); color: var(--text); }
</style>
