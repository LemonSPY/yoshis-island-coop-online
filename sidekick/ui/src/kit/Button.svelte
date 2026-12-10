<script lang="ts">
  import Icon from './Icon.svelte';
  import type { Tone } from '../registry/types';
  // One button kit: primary (mint), glass (default), quiet (text link), danger (coral), warn (amber).
  export let label: string;
  export let icon: string | undefined = undefined;
  export let tone: Tone = 'normal';
  export let disabled = false;
  export let reason = '';
  export let size: 'md' | 'sm' | 'lg' = 'md';
  export let status: 'live' | 'planned' = 'live';
  /** Backlog id a planned action waits on (SPLITSYNC_BACKLOG.md). Shown in the tooltip. */
  export let needs = '';
  export let title = '';
  export let onClick: (() => void) | undefined = undefined;

  $: planned = status === 'planned';
  $: isDisabled = disabled || planned;
  // `needs` (backlog id) is for developers only: players see just "Coming soon".
  $: tip = planned ? 'Coming soon' : disabled ? reason : title;
</script>

<button
  class="btn {planned ? 'normal' : tone} {size}"
  class:planned
  data-needs={planned && needs ? needs : undefined}
  disabled={isDisabled}
  title={tip}
  aria-label={label}
  on:click|stopPropagation={() => onClick?.()}
>
  {#if icon}<Icon name={icon} size={size === 'sm' ? 15 : size === 'lg' ? 20 : 18} />{/if}
  <span class="label">{label}</span>{#if planned}<small class="soon">Soon</small>{/if}
</button>

<style>
  /* Glass is the default. Primary is mint with dark ink. Quiet is a text link. Planned reads muted, never mint.
     Soft 12 px rectangles like the mockups; lg is the hero size. */
  .btn {
    display: inline-flex; align-items: center; gap: 9px; justify-content: center;
    height: var(--h-md); padding: 0 24px; border: 0; border-radius: var(--radius-button);
    background: var(--glass-button); color: var(--text); font: inherit; font-size: var(--fs-nav); font-weight: 700; letter-spacing: -.005em;
    cursor: pointer; white-space: nowrap; backdrop-filter: blur(12px);
    transition: transform var(--dur-fast) var(--ease-out), background var(--dur-ui) var(--ease-out), color var(--dur-ui) var(--ease-out),
      box-shadow var(--dur-ui) var(--ease-out), opacity var(--dur-ui);
  }
  .btn.sm { height: var(--h-sm); padding: 0 14px; font-size: 12.5px; font-weight: 800; border-radius: 10px; }
  .btn.lg { height: var(--h-lg); padding: 0 32px; font-size: 16px; border-radius: 14px; }
  .btn:hover:not(:disabled) { background: var(--glass-hover); }
  .btn:active:not(:disabled) { transform: scale(0.97); background: var(--glass-press); transition-duration: var(--dur-fast); }
  .btn.primary { background: var(--mint); color: var(--mint-ink); box-shadow: 0 6px 20px rgba(123, 224, 160, .18); }
  .btn.primary:hover:not(:disabled) { background: var(--mint-hover); box-shadow: 0 8px 28px var(--mint-glow); transform: translateY(-1px); }
  .btn.primary:active:not(:disabled) { background: var(--mint-hover); transform: scale(.97); }
  .btn.quiet { background: transparent; color: var(--muted); padding: 0 6px; backdrop-filter: none; }
  .btn.quiet:hover:not(:disabled) { color: var(--text); background: transparent; }
  .btn.danger { color: var(--coral); }
  .btn.warn { color: var(--amber); }
  .btn:disabled { opacity: 0.45; cursor: default; }
  .soon { font-size: 9.5px; font-weight: 800; letter-spacing: .06em; text-transform: uppercase; padding: 2px 6px; border-radius: 6px; background: var(--line-strong); color: var(--muted); }
  .btn.planned { color: var(--muted); background: rgba(255, 255, 255, .04); box-shadow: inset 0 0 0 1px var(--line); opacity: .8; }
</style>
