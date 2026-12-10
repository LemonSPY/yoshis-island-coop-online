<script lang="ts">
  export let value = 0;      // 0..1, or -1 for indeterminate
  export let label = '';
  $: pct = Math.max(0, Math.min(1, value)) * 100;
</script>

<div class="progress" role="progressbar" aria-label={label} aria-valuenow={Math.round(pct)} aria-valuemin="0" aria-valuemax="100">
  <div class="fill" class:indet={value < 0} style="width:{value < 0 ? 35 : pct}%"></div>
</div>

<style>
  .progress { height: 3px; border-radius: 3px; background: var(--line); overflow: hidden; }
  .fill { height: 100%; background: var(--mint); transition: width var(--dur-ui) var(--ease-out); }
  .fill.indet { animation: slide 1.2s linear infinite; }
  @keyframes slide { from { transform: translateX(-100%); } to { transform: translateX(300%); } }
  @media (prefers-reduced-motion: reduce) { .fill.indet { animation: none; } }
</style>
