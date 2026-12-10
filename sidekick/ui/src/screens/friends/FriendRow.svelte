<script lang="ts">
  import Avatar from '../../kit/Avatar.svelte';
  import SlotBar from '../../kit/SlotBar.svelte';
  import type { Friend } from '../../bridge/types';
  let { friend }: { friend: Friend } = $props();
  const label = { hosting: 'Hosting', online: 'Online', away: 'Away', offline: 'Offline' } as const;
</script>

<li class="row">
  <Avatar id={friend.avatar} name={friend.name} size={40} presence={friend.presence} />
  <div class="who">
    <b>{friend.name}</b>
    <small>{friend.presence === 'offline' ? 'Offline' : `${label[friend.presence]} · ${friend.activity ?? ''}`}</small>
  </div>
  <SlotBar slot="friend.row" ctx={friend} size="sm" align="end" />
</li>

<style>
  .row { display: flex; align-items: center; gap: var(--space-4); padding: var(--space-3) 0; border-bottom: 1px solid var(--line); list-style: none; }
  .who { flex: 1; min-width: 0; display: flex; flex-direction: column; }
  .who b { font-weight: 600; }
  .who small { color: var(--muted); font-size: var(--fs-caption); }
</style>
