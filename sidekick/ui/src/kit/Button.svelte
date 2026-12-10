<script lang="ts">
  import Icon from './Icon.svelte';
  import type { Tone } from '../registry/types';
  // One button kit: primary (mint), glass (default), quiet (text link), danger (coral), warn (amber).
  export let label: string;
  export let icon: string | undefined = undefined;
  export let tone: Tone = 'normal';
  export let disabled = false;
  export let reason = '';
  export let size: 'md' | 'sm' = 'md';
  export let status: 'live' | 'planned' = 'live';
  /** Backlog id a planned action waits on (SPLITSYNC_BACKLOG.md). Shown in the tooltip. */
  export let needs = '';
  export let title = '';
  export let onClick: (() => void) | undefined = undefined;

  $: planned = status === 'planned';
  $: isDisabled = disabled || planned;
  $: tip = planned ? `Coming soon${needs ? ` · needs ${needs}` : ''}` : disabled ? reason : title;
</script>

<button
  class="btn {planned ? 'normal' : tone} {size}"
  class:planned
  disabled={isDisabled}
  title={tip}
  aria-label={label}
  on:click|stopPropagation={() => onClick?.()}
>
  {#if icon}<Icon name={icon} size={size === 'sm' ? 16 : 18} />{/if}
  <span class="label">{planned ? 'Coming soon' : label}</span>
</button>

<style>
  .btn {
    display: inline-flex; align-items: center; gap: var(--space-2); justify-content: center;
    height: 40px; padding: 0 var(--space-5); border: 0; border-radius: 999px;
    background: var(--glass-raised); color: var(--text); font: inherit; font-weight: 600;
    cursor: pointer; white-space: nowrap;
    transition: transform var(--dur-fast) var(--ease-out), background var(--dur-ui) var(--ease-out), opacity var(--dur-ui);
  }
  .btn.sm { height: 32px; padding: 0 var(--space-4); font-size: var(--fs-caption); }
  .btn:hover:not(:disabled) { background: var(--glass-hover); }
  .btn:active:not(:disabled) { transform: scale(0.97); }
  .btn.primary { background: var(--mint); color: var(--mint-ink); }
  .btn.primary:hover:not(:disabled) { background: #92e9b1; }
  .btn.quiet { background: transparent; color: var(--muted); padding: 0 var(--space-2); }
  .btn.quiet:hover:not(:disabled) { color: var(--text); background: transparent; }
  .btn.danger { color: var(--coral); }
  .btn.warn { color: var(--amber); }
  .btn:disabled { opacity: 0.45; cursor: default; }
  .btn.planned { opacity: 0.6; }
</style>
