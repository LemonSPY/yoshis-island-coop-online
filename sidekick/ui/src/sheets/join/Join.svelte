<script lang="ts">
  // Join sheet: friends who are hosting, or type a room name. Invites to you are planned.
  import { app } from '../../shell/state';
  import Field from '../../kit/Field.svelte';
  import SlotBar from '../../kit/SlotBar.svelte';
  import Avatar from '../../kit/Avatar.svelte';
  import Badge from '../../kit/Badge.svelte';
  import type { Game } from '../../bridge/types';

  let { ctx }: { ctx?: Game } = $props();
  let room = $state('');
  const hosting = $derived(($app?.friends ?? []).filter((f) => f.presence === 'hosting'));
  const c = $derived({ game: ctx as Game, room });
</script>

<div class="join">
  <h3>Friends hosting now</h3>
  <ul class="list">
    {#each hosting as f (f.id)}
      <li><Avatar id={f.avatar} name={f.name} size={36} presence={f.presence} />
        <div class="who"><b>{f.name}</b><small>{f.activity}</small></div>
        <SlotBar slot="friend.row" ctx={f} size="sm" /></li>
    {:else}
      <li class="muted">Nobody is hosting right now. Type a room name below, or ask a friend for theirs.</li>
    {/each}
  </ul>

  <h3>Join by room name</h3>
  <Field label="Room name" bind:value={room} placeholder="Room name" />

  <h3>Invites to you</h3>
  <div class="row"><span class="muted">None yet.</span> <Badge tone="muted">Needs invites</Badge></div>

  <footer><SlotBar slot="join.footer" ctx={c} /></footer>
</div>

<style>
  .join { display: flex; flex-direction: column; gap: var(--space-4); }
  h3 { margin: var(--space-3) 0 0; font-size: 13px; font-weight: 700; color: var(--muted); }
  .list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: var(--space-3); }
  .list li { display: flex; align-items: center; gap: var(--space-3); }
  .who { flex: 1; display: flex; flex-direction: column; }
  .who small, .muted { color: var(--muted); font-size: var(--fs-caption); }
  .row { display: flex; gap: var(--space-2); align-items: center; }
  footer { padding-top: var(--space-4); border-top: 1px solid var(--line); }
</style>
