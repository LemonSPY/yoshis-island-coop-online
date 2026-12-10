<script lang="ts">
  import Icon from './Icon.svelte';
  export let icon: string;
  export let label: string;
  export let onClick: (() => void) | undefined = undefined;
  export let active = false;
</script>

<button class="ib" class:active aria-label={label} title={label} on:click|stopPropagation={() => onClick?.()}>
  <Icon name={icon} size={18} />
</button>

<style>
  .ib { width: var(--h-md); height: var(--h-md); border: 0; border-radius: var(--radius-pill); display: grid; place-items: center;
    background: transparent; color: var(--muted); cursor: pointer;
    transition: background var(--dur-ui), color var(--dur-ui), transform var(--dur-fast) var(--ease-out); }
  .ib:hover { background: var(--glass-hover); color: var(--text); }
  .ib:active { transform: scale(0.97); background: var(--glass-press); }
  .ib.active { color: var(--mint); }
</style>
