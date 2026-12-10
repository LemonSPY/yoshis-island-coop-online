<script lang="ts">
  // Host sheet: the room opens when you start. Slots, one-tap invites (planned), room options, then Start.
  import { app } from '../../shell/state';
  import Field from '../../kit/Field.svelte';
  import SlotBar from '../../kit/SlotBar.svelte';
  import Avatar from '../../kit/Avatar.svelte';
  import Badge from '../../kit/Badge.svelte';
  import type { Game } from '../../bridge/types';

  let { ctx }: { ctx?: Game } = $props();
  let room = $state('');
  const game = $derived(ctx as Game);
  const me = $derived($app?.account);
  const hosts = $derived(($app?.friends ?? []).filter((f) => f.sharesSave));
  const c = $derived({ game, room });
</script>

<div class="host">
  <p class="muted">{game?.title}. Co-op with one friend is ready; the room opens when you start.</p>

  <div class="slots" aria-label="Players">
    <div class="slot filled"><Avatar id={me?.avatar ?? 'mint-spark'} name={me?.displayName ?? 'You'} size={40} /><span>You · Player 1 · host</span></div>
    <div class="slot"><span class="open">Open seat for a friend</span></div>
  </div>

  <h3>Invite · one tap</h3>
  <ul class="invite">
    {#each hosts as f (f.id)}
      <li><Avatar id={f.avatar} name={f.name} size={30} presence={f.presence} /><span>{f.name}</span><SlotBar slot="host.invite" ctx={f} size="sm" /></li>
    {:else}
      <li class="muted">Friends who share this save show here.</li>
    {/each}
  </ul>
  <div class="row"><Badge tone="muted">Needs invites</Badge></div>

  <h3>Room</h3>
  <Field label="Room name" bind:value={room} placeholder="Sunday island" hint="Up to 20 bytes. Friends join with this name." />
  <div class="options">
    <div><span>Who can join</span><b>Friends you invite</b></div>
    <div><span>Input delay</span><b>Your default · change in Settings</b></div>
    <div><span>Sync save after playing</span><b class="soon">Coming soon</b></div>
  </div>
  <div class="row"><Badge tone="muted">More room options need room-settings-sync</Badge></div>

  <footer>
    <SlotBar slot="host.footer" ctx={c} />
  </footer>
</div>

<style>
  .host { display: flex; flex-direction: column; gap: var(--space-4); }
  .muted { margin: 0; color: var(--muted); }
  h3 { margin: var(--space-4) 0 0; font-size: 13px; font-weight: 700; color: var(--muted); letter-spacing: .02em; }
  .slots { display: flex; flex-direction: column; gap: var(--space-2); }
  .slot { display: flex; align-items: center; gap: var(--space-3); padding: var(--space-3); border-radius: var(--radius-md); border: 1px dashed var(--line); color: var(--muted); }
  .slot.filled { border-style: solid; background: var(--glass-raised); color: var(--text); }
  .open { font-size: var(--fs-caption); }
  .invite { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: var(--space-2); }
  .invite li { display: flex; align-items: center; gap: var(--space-3); }
  .invite li span { flex: 1; }
  .options { display: flex; flex-direction: column; border-top: 1px solid var(--line); }
  .options div { display: flex; justify-content: space-between; padding: var(--space-3) 0; border-bottom: 1px solid var(--line); font-size: var(--fs-caption); }
  .options span { color: var(--muted); }
  .soon { color: var(--faint); font-weight: 600; }
  .row { display: flex; }
  footer { display: flex; justify-content: flex-start; padding-top: var(--space-4); border-top: 1px solid var(--line); }
</style>
