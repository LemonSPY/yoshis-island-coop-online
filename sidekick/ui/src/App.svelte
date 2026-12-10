<script lang="ts">
  import { onMount } from 'svelte';
  import Shell from './shell/Shell.svelte';
  import { api, on } from './bridge';
  import { app } from './shell/state';
  import './registry';

  // Keep the backend snapshot current and mirror the reduce-motion setting onto the root element.
  onMount(() => {
    const off = on('state', (next) => app.set(next));
    void api.state().then((next) => app.set(next));
    return off;
  });
  $: document.documentElement.dataset.reduceMotion = String(!!$app?.settings?.reduceMotion);
  $: document.documentElement.dataset.transparency = ($app?.settings?.transparency ?? '').toLowerCase() === 'off' ? 'off' : 'auto';
</script>

<Shell />
