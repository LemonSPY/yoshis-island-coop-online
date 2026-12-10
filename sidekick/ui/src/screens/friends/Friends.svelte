<script lang="ts">
  // Friends: list by presence, requests (planned), and Transfers (send and receive files, existing backend).
  import { app } from '../../shell/state';
  import Tabs from '../../kit/Tabs.svelte';
  import SlotBar from '../../kit/SlotBar.svelte';
  import Badge from '../../kit/Badge.svelte';
  import ProgressLine from '../../kit/ProgressLine.svelte';
  import FriendRow from './FriendRow.svelte';
  import { describeSize } from '../../demo/format';

  let tab = $state('Friends');
  const friends = $derived(
    [...($app?.friends ?? [])].sort((a, b) => rank(a.presence) - rank(b.presence) || a.name.localeCompare(b.name)),
  );
  const rank = (p: string) => ({ hosting: 0, online: 1, away: 2, offline: 3 })[p] ?? 4;
  const incoming = $derived(($app?.transfers ?? []).filter((t) => t.direction === 'in'));
  const outgoing = $derived(($app?.transfers ?? []).filter((t) => t.direction === 'out'));
</script>

<section class="friends">
  <header class="top">
    <h1>Friends</h1>
    <SlotBar slot="friends.primary" />
  </header>
  <Tabs tabs={['Friends', 'Requests', 'Transfers']} active={tab} onSelect={(t) => (tab = t)} />

  {#if tab === 'Friends'}
    <ul class="list">
      {#each friends as f (f.id)}<FriendRow friend={f} />{:else}
        <li class="empty">No friends saved yet. Friends you add on this PC show here.</li>
      {/each}
    </ul>
  {:else if tab === 'Requests'}
    <div class="empty">
      <p>Friend requests need SplitSync accounts for friends. <Badge tone="muted">Needs friend-accounts</Badge></p>
    </div>
  {:else}
    <div class="transfers">
      <h2>Incoming</h2>
      {#each incoming as t (t.id)}
        <div class="item">
          <div class="meta"><b>{t.name}</b><small>From {t.friend} · {describeSize(t.size)} · {t.status}</small>
            {#if t.done > 0}<ProgressLine value={t.done / 100} label="Transfer progress" />{/if}</div>
          <SlotBar slot="transfer.in.primary" ctx={t} size="sm" />
          <SlotBar slot="transfer.in.more" ctx={t} size="sm" />
        </div>
      {:else}<p class="muted">Nothing waiting for you.</p>{/each}

      <h2>Outgoing</h2>
      {#each outgoing as t (t.id)}
        <div class="item">
          <div class="meta"><b>{t.name}</b><small>To {t.friend} · {describeSize(t.size)} · {t.status}</small>
            {#if t.done > 0}<ProgressLine value={t.done / 100} label="Transfer progress" />{/if}</div>
          <SlotBar slot="transfer.out.more" ctx={t} size="sm" />
        </div>
      {:else}<p class="muted">Nothing sent yet.</p>{/each}
      <p class="note">Files move directly between two open launchers. Nothing is stored on a server.</p>
    </div>
  {/if}
</section>

<style>
  .friends { display: flex; flex-direction: column; gap: var(--space-5); max-width: 760px; }
  .top { display: flex; justify-content: space-between; align-items: center; }
  h1 { margin: 0; font-size: var(--fs-display); font-weight: 800; letter-spacing: -0.02em; }
  h2 { margin: var(--space-4) 0 0; font-size: var(--fs-title); font-weight: 700; }
  .list { list-style: none; margin: 0; padding: 0; }
  .empty, .muted, .note { color: var(--muted); }
  .empty p { margin: 0; display: flex; gap: var(--space-3); align-items: center; }
  .note { font-size: var(--fs-caption); }
  .transfers { display: flex; flex-direction: column; gap: var(--space-3); }
  .item { display: flex; align-items: center; gap: var(--space-3); padding: var(--space-3) 0; border-bottom: 1px solid var(--line); }
  .meta { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 4px; }
  .meta b { font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .meta small { color: var(--muted); font-size: var(--fs-caption); }
</style>
