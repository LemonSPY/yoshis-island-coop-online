<script lang="ts">
  // Window frame: the translucent glass itself (OS acrylic underneath), grain, edge light, sidebar + content,
  // sheet host and toasts.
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
  <div class="grain" aria-hidden="true"></div>
  <Titlebar />
  {#if !full}<Sidebar />{/if}
  <main class:full>
    <Router />
  </main>
  <SheetHost />
  <Toasts />
</div>

<style>
  .frame { position: fixed; inset: 0; display: flex; isolation: isolate; overflow: hidden;
    background: var(--glass-tint); border-radius: var(--radius-window); border: 1px solid var(--edge);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, .12); backdrop-filter: blur(60px) saturate(180%); }
  /* Film grain over the glass, like the mockups (5%). */
  .grain { position: absolute; inset: 0; z-index: 0; pointer-events: none; opacity: .05;
    background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='120' height='120'%3E%3Cfilter id='n'%3E%3CfeTurbulence baseFrequency='.9' numOctaves='2'/%3E%3C/filter%3E%3Crect width='120' height='120' filter='url(%23n)'/%3E%3C/svg%3E"); }
  main { flex: 1; min-width: 0; min-height: 0; position: relative; z-index: 1; overflow: hidden; display: flex; flex-direction: column; }
  main.full { width: 100%; }
</style>
