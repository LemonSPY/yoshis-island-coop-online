<script lang="ts">
  // progress preset (docs/gui.md §6): the bar and MB counter tween smoothly toward the real value.
  import { Tween } from 'svelte/motion';
  import { progress } from '../motion/presets';

  let { value = 0, label = '', doneMb = undefined, totalMb = undefined }:
    { value?: number; label?: string; doneMb?: number; totalMb?: number } = $props();

  const hasMb = $derived(totalMb !== undefined && totalMb > 0);
  const target = $derived(hasMb && doneMb !== undefined ? Math.max(0, Math.min(1, doneMb / (totalMb as number))) : Math.max(0, Math.min(1, value)));
  const tween = new Tween(0, progress);
  $effect(() => { tween.target = target; });

  const pct = $derived(tween.current * 100);
  const mbText = $derived(hasMb ? `${(tween.current * (totalMb as number)).toFixed(1)} / ${(totalMb as number).toFixed(1)} MB` : '');
</script>

<div class="wrap">
  <div class="progress" role="progressbar" aria-label={label} aria-valuenow={Math.round(pct)} aria-valuemin="0" aria-valuemax="100">
    <div class="fill" class:indet={value < 0} style="width:{value < 0 ? 35 : pct}%"></div>
  </div>
  {#if mbText}<span class="mb">{mbText}</span>{/if}
</div>

<style>
  .wrap { display: grid; gap: 4px; }
  .progress { height: 3px; border-radius: 3px; background: var(--line); overflow: hidden; }
  .fill { height: 100%; background: var(--mint); }
  .fill.indet { animation: slide 1.2s linear infinite; }
  .mb { color: var(--faint); font-size: var(--fs-caption); font-variant-numeric: tabular-nums; }
  @keyframes slide { from { transform: translateX(-100%); } to { transform: translateX(300%); } }
  @media (prefers-reduced-motion: reduce) { .fill.indet { animation: none; } }
  :global(:root[data-reduce-motion="true"]) .fill.indet { animation: none; }
</style>
