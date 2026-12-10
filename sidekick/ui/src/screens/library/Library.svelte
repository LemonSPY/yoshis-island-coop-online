<script lang="ts">
  // Library: Saves (backups, restore) and Files (the local file manager). Shared saves are planned.
  import { app } from '../../shell/state';
  import Tabs from '../../kit/Tabs.svelte';
  import SlotBar from '../../kit/SlotBar.svelte';
  import Badge from '../../kit/Badge.svelte';
  import { describeSize } from '../../demo/format';
  import { navigate } from '../../shell/ui';

  let tab = $state<'Saves' | 'Files'>('Saves');
  const saves = $derived($app?.saves ?? []);
  const files = $derived($app?.files ?? []);
  const games = $derived($app?.games ?? []);
  const current = $derived(games.find((g) => g.installed) ?? games[0]);
  const title = (id: string) => games.find((g) => g.id === id)?.title ?? id;
  const when = (iso: string) => {
    const d = new Date(iso);
    return isNaN(d.getTime()) ? iso : d.toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });
  };
</script>

<section class="library">
  <header class="top">
    <h1>Library</h1>
    {#if tab === 'Saves' && current}<SlotBar slot="library.saves.primary" ctx={current} />{:else}<SlotBar slot="library.files.primary" />{/if}
  </header>
  <Tabs tabs={['Saves', 'Files']} active={tab} onSelect={(t) => (tab = t as 'Saves' | 'Files')} />

  {#if tab === 'Saves'}
    <h2>Only you</h2>
    <ul class="list">
      {#each saves as s (s.id)}
        <li class="item">
          <div class="meta"><b>{title(s.game)}</b><small>{when(s.when)} · {s.note}</small></div>
          <Badge tone={s.kind === 'documents' ? 'glass' : 'muted'}>{s.kind === 'documents' ? 'Documents copy' : 'App copy'}</Badge>
          <SlotBar slot="save.row" ctx={s} size="sm" />
        </li>
      {:else}
        <li class="empty">No backups yet. They are made automatically whenever a save changes.</li>
      {/each}
    </ul>
    <h2>Shared with friends</h2>
    <p class="muted">Shared saves and conflict resolution need the cloud save service. <Badge tone="muted">Needs shared-saves</Badge></p>
    <p class="link"><button onclick={() => navigate('games')}>Open My Games</button></p>
  {:else}
    <ul class="list">
      {#each files as f (f.id)}
        <li class="item">
          <div class="meta"><b>{f.name}</b><small>{describeSize(f.size)}{f.from ? ` · from ${f.from}` : ''}</small></div>
          <SlotBar slot="file.row" ctx={f} size="sm" />
          <SlotBar slot="file.more" ctx={f} size="sm" />
        </li>
      {:else}
        <li class="empty">Your file manager is empty. Add any file from this PC.</li>
      {/each}
    </ul>
    <p class="muted note">Files are copied into SplitSync. Originals are never moved or changed, and nothing is opened.</p>
  {/if}
</section>

<style>
  .library { display: flex; flex-direction: column; gap: var(--space-5); max-width: 820px; }
  .top { display: flex; justify-content: space-between; align-items: center; }
  h1 { margin: 0; font-size: var(--fs-display); font-weight: 800; letter-spacing: -0.02em; }
  h2 { margin: var(--space-4) 0 0; font-size: var(--fs-title); font-weight: 700; }
  .list { list-style: none; margin: 0; padding: 0; }
  .item { display: flex; align-items: center; gap: var(--space-3); padding: var(--space-3) 0; border-bottom: 1px solid var(--line); }
  .meta { flex: 1; min-width: 0; display: flex; flex-direction: column; }
  .meta b { font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .meta small, .muted, .empty, .note { color: var(--muted); font-size: var(--fs-caption); }
  .link button { background: none; border: 0; color: var(--mint); font: inherit; cursor: pointer; padding: 0; }
</style>
