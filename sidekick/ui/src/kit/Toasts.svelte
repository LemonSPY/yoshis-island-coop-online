<script lang="ts">
  import { fly } from 'svelte/transition';
  import { toasts, type Toast } from '../shell/state';
  import { dismiss } from '../shell/ui';
  import Button from './Button.svelte';
  const dot = (t: Toast) => ({ good: 'var(--mint)', warn: 'var(--amber)', bad: 'var(--coral)', info: 'var(--muted)' }[t.tone]);
</script>

<div class="stack" aria-live="polite">
  {#each $toasts as t (t.id)}
    <div class="toast" in:fly={{ y: 16, duration: 180 }} out:fly={{ y: 8, duration: 120 }}>
      <span class="dot" style="background:{dot(t)}"></span>
      <span class="text">{t.text}</span>
      {#if t.action}<Button size="sm" label={t.action.label} onClick={() => { t.action?.run(); dismiss(t.id); }} />{/if}
      <button class="x" aria-label="Dismiss" on:click={() => dismiss(t.id)}>×</button>
    </div>
  {/each}
</div>

<style>
  .stack { position: fixed; right: 16px; bottom: 16px; display: flex; flex-direction: column; gap: 8px; z-index: 60; width: 340px; pointer-events: none; }
  .toast { pointer-events: auto; display: flex; align-items: center; gap: var(--space-3); padding: var(--space-3) var(--space-3) var(--space-3) var(--space-4);
    background: var(--glass-sheet); border: 1px solid var(--line); border-radius: var(--radius-card); box-shadow: 0 12px 30px rgba(0,0,0,.4);
    backdrop-filter: blur(16px); }
  .dot { width: 8px; height: 8px; border-radius: 50%; flex: none; }
  .text { flex: 1; font-size: var(--fs-body); color: var(--text); }
  .x { width: var(--h-sm); height: var(--h-sm); display: grid; place-items: center; background: none; border: 0; border-radius: var(--radius-pill);
    color: var(--muted); font-size: var(--fs-title); line-height: 1; cursor: pointer; flex: none; }
  .x:hover { color: var(--text); background: var(--glass-hover); }
  .x:active { transform: scale(0.97); }
</style>
