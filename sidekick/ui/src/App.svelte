<script lang="ts">
  import { onMount } from 'svelte';
  import Shell from './shell/Shell.svelte';
  import { api, on } from './bridge';
  import { app, route } from './shell/state';
  import { toast, navigate, openSheet } from './shell/ui';
  import './registry';

  // Demo only (site preview and screenshots): ?page=games&game=island&sheet=host jumps straight to a screen.
  function openDemoRoute() {
    const q = new URLSearchParams(location.search);
    const page = q.get('page');
    if (page) navigate(page, { gameId: q.get('game') ?? undefined, tab: q.get('tab') ?? undefined });
    const sheetName = q.get('sheet');
    if (sheetName) {
      const game = $app?.games.find((g) => g.id === q.get('game'));
      openSheet(sheetName, sheetName === 'settings' || sheetName === 'send-file' ? undefined : game);
    }
  }

  // Keep the backend snapshot current and mirror the reduce-motion setting onto the root element.
  onMount(() => {
    const offs = [
      on('state', (next) => app.set(next)),
      on('notice', (n) => toast(n.text, n.tone ?? 'info')),
    ];
    void api.state().then((next) => {
      app.set(next);
      if (api.mode === 'demo') openDemoRoute();
    });
    return () => offs.forEach((off) => off());
  });
  $: if (api.mode === 'demo') document.documentElement.dataset.demo = 'true';
  $: document.documentElement.dataset.reduceMotion = String(!!$app?.settings?.reduceMotion);
  // Opaque when the player turned transparency off, or when the desktop window got no OS blur (backend says so).
  $: document.documentElement.dataset.transparency =
    ($app?.settings?.transparency ?? '').toLowerCase() === 'off' || (api.mode === 'desktop' && !$app?.window?.translucent) ? 'off' : 'auto';

  // Sign-in is required (offline policy in SPLITSYNC_BACKLOG.md): signed out always lands on Sign in, e.g. after Sign out.
  $: if ($app && !$app.account?.signedIn && !['intro', 'auth'].includes($route.page)) navigate('auth');
</script>

<Shell />
