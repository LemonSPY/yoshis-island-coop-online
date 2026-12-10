<script lang="ts">
  // Renders a registry slot: one primary, up to 3 inline, the rest in ⋯. Pages use this instead of building buttons.
  import { resolve, type ResolvedSlot } from '../registry';
  import Button from './Button.svelte';
  import IconButton from './IconButton.svelte';
  import type { ActionDef } from '../registry/types';
  export let slot: string;
  export let ctx: unknown = undefined;
  export let size: 'md' | 'sm' | 'lg' = 'md';
  export let align: 'start' | 'end' = 'start';
  /** Show at most this many inline buttons (heroes show only the primary). The rest are not lost: they stay in ⋯ when `more` is on. */
  export let limit = 3;
  let open = false;

  $: r = resolve(slot) as ResolvedSlot;
  $: inline = ([r.primary, ...r.inline].filter(Boolean) as ActionDef[]).slice(0, limit + 1);

  function state(def: ActionDef) {
    const planned = def.status === 'planned';
    const enabled = planned ? false : (def.enabled ? def.enabled(ctx) : true);
    return { planned, enabled, reason: !enabled && def.reason ? def.reason(ctx) : '' };
  }
  function go(def: ActionDef) { open = false; void def.run(ctx); }
</script>

<div class="bar" class:end={align === 'end'}>
  {#each inline as def (def.id)}
    {@const s = state(def)}
    <Button label={def.label} icon={def.icon} tone={def.primary ? 'primary' : (def.tone ?? 'normal')}
      status={s.planned ? 'planned' : 'live'} disabled={!s.enabled} reason={s.reason} {size}
      onClick={() => go(def)} />
  {/each}
  {#if r.more.length}
    <div class="more">
      <IconButton icon="more" label="More" active={open} onClick={() => (open = !open)} />
      {#if open}
        <ul class="menu" role="menu" on:mouseleave={() => (open = false)}>
          {#each r.more as def (def.id)}
            {@const s = state(def)}
            <li><button role="menuitem" class:danger={def.tone === 'danger'} disabled={!s.enabled} title={s.reason}
              on:click={() => go(def)}>{s.planned ? `${def.label} · Coming soon` : def.label}</button></li>
          {/each}
        </ul>
      {/if}
    </div>
  {/if}
</div>

<style>
  .bar { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
  .bar.end { justify-content: flex-end; }
  .more { position: relative; }
  .menu { position: absolute; right: 0; top: calc(100% + var(--space-2)); z-index: 30; min-width: 200px; margin: 0; padding: var(--space-2); list-style: none;
    background: var(--glass-sheet); border: 1px solid var(--line-strong); border-radius: var(--radius-card); box-shadow: 0 16px 40px rgba(0,0,0,.45);
    backdrop-filter: blur(30px) saturate(160%); animation: pop var(--dur-ui) var(--ease-emph); transform-origin: top right; }
  @keyframes pop { from { opacity: 0; transform: scale(.96) translateY(-4px); } }
  .menu button { width: 100%; text-align: left; background: none; border: 0; color: var(--text); font: inherit; font-size: var(--fs-body);
    height: var(--h-sm); padding: 0 var(--space-3); border-radius: var(--space-2); cursor: pointer; }
  .menu button:hover:not(:disabled) { background: var(--glass-hover); }
  .menu button:active:not(:disabled) { background: var(--glass-press); }
  .menu button:disabled { opacity: .4; cursor: default; }
  .menu button.danger { color: var(--coral); }
</style>
