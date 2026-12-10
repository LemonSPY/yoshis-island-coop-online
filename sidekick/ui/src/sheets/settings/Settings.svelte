<script lang="ts">
  // Settings: nine categories built from the settings registry. Every control applies through the same
  // Terminal command the terminal uses (settings.ts `command`), so the two stay consistent.
  import { app } from '../../shell/state';
  import { command } from '../../shell/ui';
  import { settings, CATEGORIES, resolve } from '../../registry';
  import type { SettingDef } from '../../registry/types';
  import Toggle from '../../kit/Toggle.svelte';
  import Slider from '../../kit/Slider.svelte';
  import Chip from '../../kit/Chip.svelte';
  import Badge from '../../kit/Badge.svelte';
  import SlotBar from '../../kit/SlotBar.svelte';

  let category = $state<SettingDef['category']>('account');
  const visible = $derived(CATEGORIES.filter((c) => c.id !== 'owner' || $app?.account?.email));
  const rows = $derived(settings.filter((s) => s.category === category && !s.hidden));

  // Current value, read from the backend snapshot where one exists.
  function current(def: SettingDef): unknown {
    const s = $app?.settings;
    const map: Record<string, unknown> = {
      device: s?.device, delay: s?.delay, volume: s?.volume, transparency: s?.transparency === 'off' ? 'Off' : 'Auto',
      'reduce-motion': s?.reduceMotion, 'show-fps': s?.fps, 'auto-update': s?.autoUpdate,
      'account.email': $app?.account?.email ?? '',
      folders: s?.folders.join(', ') || 'None yet',
    };
    return def.key in map && map[def.key] !== undefined ? map[def.key] : def.default;
  }

  async function apply(def: SettingDef, value: unknown) {
    const c = def.command?.(value);
    if (c) await command(c[0], c[1]);
  }

  const toText = (v: unknown) => String(v ?? '');
  const planned = (s: SettingDef) => s.status === 'planned';
</script>

<div class="settings">
  <nav class="cats" aria-label="Settings categories">
    {#each visible as c}
      <button class:on={category === c.id} onclick={() => (category = c.id)}>{c.label}</button>
    {/each}
  </nav>

  <div class="rows">
    {#each rows as s (s.key)}
      <div class="row">
        <div class="text">
          <span class="label">{s.label}</span>
          {#if s.hint}<small>{s.hint}</small>{/if}
        </div>
        <div class="control">
          {#if planned(s)}
            <Badge tone="muted">Coming soon</Badge>
          {:else if s.control.type === 'toggle'}
            <Toggle label={s.label} checked={!!current(s)} onChange={(v) => apply(s, v)} />
          {:else if s.control.type === 'slider'}
            <Slider label={s.label} value={Number(current(s))} min={s.control.min} max={s.control.max} step={s.control.step ?? 1}
              unit={s.control.unit ?? ''} onChange={(v) => apply(s, v)} />
          {:else if s.control.type === 'choice'}
            <div class="chips">
              {#each s.control.options as o}
                <Chip label={o} active={toText(current(s)) === o} onClick={() => apply(s, o)} />
              {/each}
            </div>
          {:else}
            <span class="value">{toText(current(s)) || '—'}</span>
          {/if}
        </div>
      </div>
    {:else}
      <p class="empty">Nothing to set here yet.</p>
    {/each}

    {#if category === 'account'}
      <div class="actions"><SlotBar slot="settings.account" /></div>
      <p class="note">Your password and sign-in token are stored by your operating system, never in settings or logs.</p>
    {:else if category === 'library'}
      <div class="actions"><SlotBar slot="settings.library" /></div>
    {:else if category === 'updates'}
      <p class="note">SplitSync {$app?.version ?? ''}{$app?.update?.available ? ' · an update is ready' : ' · up to date'}</p>
      <div class="actions"><SlotBar slot="settings.updates" /></div>
    {:else if category === 'help'}
      <div class="actions"><SlotBar slot="settings.help" /></div>
      <p class="note">Logs are saved to a file you choose. Nothing is uploaded.</p>
    {/if}
  </div>
</div>

<style>
  .settings { display: grid; grid-template-columns: 150px minmax(0, 1fr); gap: var(--space-6); min-height: 360px; }
  .cats { display: flex; flex-direction: column; gap: 2px; }
  .cats button { text-align: left; background: none; border: 0; color: var(--muted); font: inherit; font-size: var(--fs-caption); font-weight: 600; padding: 8px 10px; border-radius: 8px; cursor: pointer; }
  .cats button:hover { color: var(--text); background: var(--glass-hover); }
  .cats button.on { color: var(--text); background: var(--glass-raised); }
  .rows { display: flex; flex-direction: column; min-width: 0; }
  .row { display: flex; justify-content: space-between; align-items: center; gap: var(--space-4); padding: var(--space-3) 0; border-bottom: 1px solid var(--line); }
  .text { display: flex; flex-direction: column; min-width: 0; }
  .label { font-weight: 600; }
  small, .note, .empty { color: var(--muted); font-size: var(--fs-caption); }
  .note { margin: var(--space-3) 0 0; }
  .control { flex: none; display: flex; align-items: center; }
  .chips { display: flex; gap: 4px; flex-wrap: wrap; justify-content: flex-end; }
  .value { color: var(--muted); font-size: var(--fs-caption); max-width: 240px; text-align: right; overflow: hidden; text-overflow: ellipsis; }
  .actions { display: flex; gap: var(--space-2); padding-top: var(--space-4); }
</style>
