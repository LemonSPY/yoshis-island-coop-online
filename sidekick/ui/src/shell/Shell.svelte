<script lang="ts">
  // Window frame: translucent glass, rounded corners, sidebar + content, sheet host, toasts.
  import Sidebar from './Sidebar.svelte';
  import Titlebar from './Titlebar.svelte';
  import SheetHost from './SheetHost.svelte';
  import Toasts from '../kit/Toasts.svelte';
  import Router from './Router.svelte';
  import { route } from './state';

  // Pages that run without the sidebar: intro, sign in, profile setup.
  $: full = ['intro', 'auth', 'setup'].includes($route.page);
</script>

<div class="frame" data-full={full}>
  <Titlebar />
  {#if !full}<Sidebar />{/if}
  <main class:full>
    <Router />
  </main>
  <SheetHost />
  <Toasts />
</div>

<style>
  .frame { position: fixed; inset: 0; display: flex; background: var(--glass-tint); border-radius: var(--radius-window);
    border: 1px solid var(--line); overflow: hidden; backdrop-filter: blur(30px) saturate(1.1); }
  main { flex: 1; min-width: 0; min-height: 0; position: relative; overflow: hidden; display: flex; flex-direction: column; }
  main.full { width: 100%; }
</style>
