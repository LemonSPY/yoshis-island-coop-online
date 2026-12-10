<script lang="ts">
  export let label: string;
  export let active = false;
  export let onClick: (() => void) | undefined = undefined;
</script>

<button class="chip" class:active on:click={() => onClick?.()} aria-pressed={active}>{label}</button>

<style>
  .chip { height: var(--h-sm); padding: 0 var(--space-4); border-radius: var(--radius-pill); border: 0; background: transparent; color: var(--muted);
    font: inherit; font-size: var(--fs-caption); font-weight: 600; cursor: pointer;
    transition: background var(--dur-ui), color var(--dur-ui), transform var(--dur-fast) var(--ease-out); }
  .chip:hover { color: var(--text); background: var(--glass-raised); }
  .chip:active { transform: scale(0.97); }
  .chip.active { background: var(--glass-hover); color: var(--text); box-shadow: inset 0 0 0 1px var(--line-strong); }
  .chip.active:hover { background: var(--glass-press); }
</style>
