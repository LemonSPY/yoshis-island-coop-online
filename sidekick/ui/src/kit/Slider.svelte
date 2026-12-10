<script lang="ts">
  export let value: number;
  export let min = 0;
  export let max = 100;
  export let step = 1;
  export let unit = '';
  export let label: string;
  export let onChange: ((value: number) => void) | undefined = undefined;
</script>

<div class="slider">
  <input type="range" {min} {max} {step} bind:value aria-label={label} on:change={() => onChange?.(value)} />
  <span class="val">{value}{unit}</span>
</div>

<style>
  .slider { display: flex; align-items: center; gap: var(--space-3); min-width: 220px; }
  input { flex: 1; height: var(--h-sm); margin: 0; accent-color: var(--mint); cursor: pointer; border-radius: var(--radius-pill); }
  input:hover { accent-color: var(--mint-hover); }
  input:focus-visible { box-shadow: var(--focus-ring); }
  .val { min-width: 64px; text-align: right; color: var(--muted); font-size: var(--fs-caption); font-variant-numeric: tabular-nums; }
</style>
