<script lang="ts">
  import { navPages } from '../registry';
  import { route, app } from './state';
  import { navigate } from './ui';
  import { getAction } from '../registry';
  import Icon from '../kit/Icon.svelte';
  import Avatar from '../kit/Avatar.svelte';
  import IconButton from '../kit/IconButton.svelte';

  $: online = $app?.friends.filter((f) => f.presence !== 'offline') ?? [];
  $: me = $app?.account;
  $: pages = navPages();
  $: pendingIn = $app?.transfers.filter((t) => t.direction === 'in' && t.status.startsWith('Waiting')).length ?? 0;
</script>

<aside class="side">
  <div class="brand">
    <Icon name="mark" size={28} />
    <span class="word">SplitSync</span>
  </div>

  <nav aria-label="Main">
    {#each pages as p (p.id)}
      <button class="item" class:active={$route.page === p.id} on:click={() => navigate(p.id)}>
        <Icon name={p.icon} size={20} />
        <span class="label">{p.title}</span>
        {#if p.id === 'friends' && online.length}<span class="count">{online.length} online</span>{/if}
        {#if p.id === 'library' && pendingIn}<span class="count warn">{pendingIn}</span>{/if}
      </button>
    {/each}
  </nav>

  <div class="section">Online now</div>
  <ul class="online">
    {#each online.slice(0, 5) as f (f.id)}
      <li>
        <Avatar id={f.avatar} name={f.name} size={30} presence={f.presence} />
        <span class="who"><b>{f.name}</b><small>{f.activity}</small></span>
      </li>
    {:else}
      <li class="none">Nobody online yet</li>
    {/each}
  </ul>

  <div class="foot">
    {#if me}
      <Avatar id={me.avatar ?? 'mint-spark'} name={me.displayName ?? me.email} size={34} presence="online" />
      <span class="who"><b>{me.displayName ?? 'Player'}</b><small>{me.username ? '@' + me.username : me.email}</small></span>
    {/if}
    <IconButton icon="gear" label="Settings" onClick={() => getAction('settings')?.run()} />
  </div>
</aside>

<style>
  .side { width: var(--sidebar-w); flex: none; display: flex; flex-direction: column; padding: 22px 14px 14px;
    background: var(--glass-sidebar); border-right: 1px solid var(--line); min-height: 0; }
  .brand { display: flex; align-items: center; gap: 10px; padding: 0 10px 22px; }
  .word { font-weight: 800; font-size: 17px; letter-spacing: -0.01em; }
  nav { display: flex; flex-direction: column; gap: 2px; }
  .item { display: flex; align-items: center; gap: 12px; height: 40px; padding: 0 12px; border: 0; border-radius: var(--radius-sm);
    background: transparent; color: var(--muted); font: inherit; font-size: 15px; font-weight: 600; cursor: pointer;
    transition: background var(--dur-ui), color var(--dur-ui); text-align: left; }
  .item:hover { background: var(--glass-hover); color: var(--text); }
  .item.active { background: var(--glass-raised); color: var(--text); }
  .label { flex: 1; }
  .count { font-size: 12px; color: var(--mint); font-weight: 700; }
  .count.warn { color: var(--amber); }
  .section { margin: 26px 12px 10px; font-size: 11px; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; color: var(--faint); }
  .online { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 12px; }
  .online li { display: flex; align-items: center; gap: 10px; padding: 0 12px; }
  .online li.none { color: var(--faint); font-size: 12px; }
  .who { display: flex; flex-direction: column; min-width: 0; line-height: 1.2; }
  .who b { font-weight: 600; font-size: 13px; }
  .who small { color: var(--faint); font-size: 11.5px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .foot { margin-top: auto; display: flex; align-items: center; gap: 10px; padding: 14px 12px 0; border-top: 1px solid var(--line); }
  .foot .who { flex: 1; }
</style>
