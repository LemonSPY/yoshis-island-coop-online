<script lang="ts">
  import { navPages } from '../registry';
  import { route, app } from './state';
  import { navigate } from './ui';
  import { getAction } from '../registry';
  import Icon from '../kit/Icon.svelte';
  import Avatar from '../kit/Avatar.svelte';
  import mark from '../assets/mark.svg';

  $: online = $app?.friends.filter((f) => f.presence !== 'offline') ?? [];
  $: me = $app?.account;
  $: pages = navPages();
  $: pendingIn = $app?.transfers.filter((t) => t.direction === 'in' && t.status.startsWith('Waiting')).length ?? 0;
  // The page the sidebar highlights: a game page belongs to My Games.
  $: current = $route.page === 'game' ? 'games' : $route.page;
</script>

<aside class="side">
  <div class="brand">
    <img src={mark} alt="" width="26" height="26" />
    <span class="word">SplitSync</span>
  </div>

  <nav aria-label="Main">
    {#each pages as p, i (p.id)}
      <button class="item" class:on={current === p.id} style="--i:{i}" on:click={() => navigate(p.id)}>
        <Icon name={p.icon} size={19} />
        <span class="label">{p.title}</span>
        {#if p.id === 'friends' && online.length}<span class="count">{online.length} online</span>{/if}
        {#if p.id === 'library' && pendingIn}<span class="count warn">{pendingIn}</span>{/if}
      </button>
    {/each}
  </nav>

  <div class="section">Online now</div>
  <ul class="online">
    {#each online.slice(0, 6) as f (f.id)}
      <li>
        <Avatar id={f.avatar} name={f.name} size={30} presence={f.presence} />
        <span class="who"><span class="n">{f.name}</span><small>{f.activity}</small></span>
      </li>
    {:else}
      <li class="none">Nobody online yet</li>
    {/each}
  </ul>

  <div class="me">
    {#if me}
      <Avatar id={me.avatar ?? 'mint-spark'} name={me.displayName ?? me.email} size={32} presence="online" />
      <span class="who"><b>{me.displayName ?? 'Player'}</b><small>{me.username ? '@' + me.username : me.email}</small></span>
    {/if}
    <button class="gear" aria-label="Settings" title="Settings" on:click={() => getAction('settings')?.run()}>
      <Icon name="gear" size={18} />
    </button>
  </div>
</aside>

<style>
  .side { position: relative; z-index: 2; width: var(--sidebar-w); flex: none; display: flex; flex-direction: column; gap: 4px;
    padding: 26px 16px 14px; background: var(--glass-sidebar); border-right: 1px solid var(--line); min-height: 0;
    animation: side-in 700ms var(--ease-emph) both; }
  @keyframes side-in { from { opacity: 0; transform: translateX(-24px); } }
  nav .item { animation: item-in 600ms var(--ease-emph) both; animation-delay: calc(150ms + var(--i) * 50ms); }
  @keyframes item-in { from { opacity: 0; transform: translateX(-10px); } }
  .brand { display: flex; align-items: center; gap: 10px; padding: 0 10px 26px; }
  .brand img { display: block; filter: drop-shadow(0 0 12px rgba(123, 224, 160, .25)); }
  .word { font-weight: 800; font-size: 18px; letter-spacing: -.02em; }
  nav { display: flex; flex-direction: column; gap: 4px; }
  .item { position: relative; display: flex; align-items: center; gap: 13px; padding: 11px 12px; border: 0; border-radius: var(--radius-sm);
    background: transparent; color: var(--muted); font: inherit; font-size: var(--fs-nav); font-weight: 600; cursor: pointer; text-align: left;
    transition: background var(--dur-ui) var(--ease-out), color var(--dur-ui) var(--ease-out), transform var(--dur-fast) var(--ease-out); }
  .item:hover { background: rgba(255, 255, 255, .06); color: var(--text); }
  .item:active { transform: scale(.98); }
  .item.on { background: rgba(255, 255, 255, .1); color: var(--text); }
  .item.on::before { content: ""; position: absolute; left: -16px; top: 10px; bottom: 10px; width: 3px; border-radius: 0 3px 3px 0;
    background: var(--mint); box-shadow: 0 0 12px var(--mint-glow); animation: grow var(--dur-sheet) var(--ease-emph); }
  @keyframes grow { from { transform: scaleY(0); } }
  .label { flex: 1; }
  .count { font-size: 11.5px; color: var(--mint); font-weight: 700; }
  .count.warn { color: var(--amber); }
  .section { font-size: 11px; font-weight: 700; letter-spacing: .1em; text-transform: uppercase; color: var(--faint); padding: 22px 12px 8px; }
  .online { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; }
  .online li { display: flex; align-items: center; gap: 11px; padding: 7px 12px; border-radius: 10px; transition: background var(--dur-ui); }
  .online li:not(.none):hover { background: rgba(255, 255, 255, .05); }
  .online li.none { color: var(--faint); font-size: 12px; }
  .who { display: flex; flex-direction: column; min-width: 0; line-height: 1.25; }
  .n { font-size: 13.5px; }
  .who small { color: var(--faint); font-size: 11.5px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .me { margin-top: auto; display: flex; align-items: center; gap: 11px; padding: 12px; border-top: 1px solid var(--line); }
  .me .who { flex: 1; }
  .me b { font-size: 13.5px; }
  .gear { margin-left: auto; width: 32px; height: 32px; display: grid; place-items: center; border: 0; border-radius: 10px; background: transparent;
    color: var(--muted); cursor: pointer; transition: color var(--dur-ui), background var(--dur-ui), transform var(--dur-slow) var(--ease-emph); }
  .gear:hover { color: var(--text); background: rgba(255, 255, 255, .08); transform: rotate(60deg); }
</style>
