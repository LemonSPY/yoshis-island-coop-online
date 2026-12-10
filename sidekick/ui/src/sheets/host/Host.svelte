<script lang="ts">
  // Host sheet (mockup 4-host.png): the two seats, one-tap invites, room options, then Start.
  import { app } from '../../shell/state';
  import { toast } from '../../shell/ui';
  import SlotBar from '../../kit/SlotBar.svelte';
  import Avatar from '../../kit/Avatar.svelte';
  import Toggle from '../../kit/Toggle.svelte';
  import type { Game, Friend } from '../../bridge/types';

  let { ctx }: { ctx?: Game } = $props();
  let room = $state('');
  const game = $derived(ctx as Game);
  const me = $derived($app?.account);
  const order = { hosting: 0, online: 1, away: 2, offline: 3 } as const;
  const friends = $derived([...($app?.friends ?? [])].sort((a, b) => order[a.presence] - order[b.presence]));
  const status = (f: Friend) =>
    f.presence === 'offline' ? 'Offline · gets a notification'
    : f.presence === 'away' ? 'Away'
    : f.presence === 'hosting' ? 'In a game'
    : f.sharesSave ? 'Online · shares your save' : 'Online';
  const c = $derived({ game, room });

  async function copyRoom() {
    if (!room.trim()) return toast('Name the room first.', 'warn');
    await navigator.clipboard?.writeText(room.trim());
    toast('Room name copied. Send it to your friend.', 'good');
  }
</script>

<div class="slots" aria-label="Players">
  <div class="slot">
    <Avatar id={me?.avatar ?? 'mint-spark'} name={me?.displayName ?? 'You'} size={40} />
    <div><b>You</b><small>P1 · host</small></div>
  </div>
  <div class="slot">
    <span class="empty">+</span>
    <div><b class="muted">Player 2</b><small>Waiting for invite</small></div>
  </div>
</div>

<div class="lh">Invite · one tap</div>
<ul class="inv">
  {#each friends as f, i (f.id)}
    <li style="--i:{i}">
      <Avatar id={f.avatar} name={f.name} size={40} presence={f.presence} />
      <div class="who"><b>{f.name}</b><small>{status(f)}</small></div>
      <SlotBar slot="host.invite" ctx={f} size="sm" limit={0} />
    </li>
  {:else}
    <li class="none">Add friends to invite them in one tap. Until then, share the room name.</li>
  {/each}
</ul>

<div class="lh">Room</div>
<label class="opt name">
  <span>Room name</span>
  <input bind:value={room} placeholder="Sunday island" maxlength="20" spellcheck="false" />
</label>
<div class="opt"><span>Save</span><b>{game?.save ?? 'Your save'}</b></div>
<div class="opt"><span>Who can join</span><b>Anyone with the room name</b></div>
<div class="opt"><span>Sync save after playing</span><span class="soon">Soon<Toggle label="Sync save after playing" disabled /></span></div>

<div class="foot">
  <div class="start"><SlotBar slot="host.footer" ctx={c} size="lg" limit={0} /></div>
  <button class="copy" onclick={copyRoom}>Copy name</button>
</div>

<style>
  .slots { display: flex; gap: 14px; margin: 6px 0 6px; }
  .slot { flex: 1; display: flex; align-items: center; gap: 11px; }
  .slot b { display: block; font-size: 14px; }
  .slot small, .who small { font-size: 12px; color: var(--muted); }
  .empty { width: 40px; height: 40px; border-radius: 50%; border: 1.5px dashed rgba(255, 255, 255, .3); display: grid; place-items: center; color: var(--faint);
    animation: breathe 2.4s ease-in-out infinite; }
  @keyframes breathe { 50% { border-color: rgba(123, 224, 160, .6); color: var(--mint); } }
  .muted { color: var(--muted); }
  .lh { font-size: 11px; font-weight: 700; letter-spacing: .1em; text-transform: uppercase; color: var(--faint); margin: 20px 0 4px; }
  .inv { list-style: none; margin: 0; padding: 0; }
  .inv li { display: flex; align-items: center; gap: 13px; padding: 9px 0; border-bottom: 1px solid var(--line);
    animation: rise var(--dur-slow) var(--ease-emph) both; animation-delay: calc(var(--i) * 45ms + 120ms); }
  .inv li:last-child { border: 0; }
  .inv li.none { color: var(--muted); font-size: 13px; }
  @keyframes rise { from { opacity: 0; transform: translateX(16px); } }
  .who { flex: 1; min-width: 0; }
  .who b { display: block; font-size: 14.5px; }
  .inv :global(.btn) { border-radius: 999px; height: 32px; padding: 0 16px; }
  .opt { display: flex; justify-content: space-between; align-items: center; gap: 12px; padding: 10px 0; font-size: 14px; border-bottom: 1px solid var(--line); }
  .opt b { font-weight: 500; color: var(--muted); }
  .opt > span:first-child { color: var(--text); }
  .name input { width: 220px; height: 34px; padding: 0 12px; border-radius: 10px; border: 1px solid var(--line-strong); background: rgba(255, 255, 255, .05);
    color: var(--text); font: inherit; font-size: 13.5px; outline: none; text-align: right; transition: border-color var(--dur-ui); }
  .name input:focus { border-color: var(--mint); text-align: left; }
  .soon { display: flex; align-items: center; gap: 10px; color: var(--faint); font-size: 11px; font-weight: 800; letter-spacing: .06em; text-transform: uppercase; }
  .foot { position: sticky; bottom: -30px; margin: auto -34px -30px; padding: 20px 34px 30px; display: flex; gap: 10px;
    background: linear-gradient(180deg, transparent, var(--glass-sheet) 30%); }
  .start { flex: 1; }
  .start :global(.bar), .start :global(.btn) { width: 100%; }
  .copy { height: var(--h-lg); padding: 0 24px; border: 0; border-radius: 14px; background: var(--glass-button); color: var(--text); font: inherit;
    font-size: 15px; font-weight: 700; cursor: pointer; transition: background var(--dur-ui), transform var(--dur-fast); }
  .copy:hover { background: var(--glass-hover); }
  .copy:active { transform: scale(.97); }
</style>
