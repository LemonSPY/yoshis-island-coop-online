<script lang="ts">
  // Custom window controls. The frameless window is moved by dragging this strip (bridge: window-drag).
  import { api } from '../bridge';
  const win = (op: string) => () => void api.call('window', [op]);
</script>

<!-- Mouse-only drag strip; the window buttons inside are real, focusable buttons. -->
<!-- svelte-ignore a11y_no_static_element_interactions -->
<header class="bar" on:mousedown={(e) => { if (e.button === 0 && e.detail === 1) void api.call('window', ['drag']); }}
  on:dblclick={win('maximize')}>
  <!-- svelte-ignore a11y_no_static_element_interactions -->
  <div class="ctl" on:mousedown|stopPropagation>
    <button aria-label="Minimize" on:click={win('minimize')}>
      <svg viewBox="0 0 12 12"><path d="M2 6h8" /></svg>
    </button>
    <button aria-label="Maximize" on:click={win('maximize')}>
      <svg viewBox="0 0 12 12"><rect x="2.5" y="2.5" width="7" height="7" rx="1.5" /></svg>
    </button>
    <button class="close" aria-label="Close" on:click={win('close')}>
      <svg viewBox="0 0 12 12"><path d="M3 3l6 6M9 3l-6 6" /></svg>
    </button>
  </div>
</header>

<style>
  .bar { position: absolute; top: 0; right: 0; left: 0; height: 36px; z-index: 60; display: flex; justify-content: flex-end; }
  .ctl { display: flex; height: 36px; padding-right: 4px; }
  button { width: 42px; height: 36px; border: 0; background: transparent; color: var(--faint); display: grid; place-items: center; cursor: pointer;
    transition: color var(--dur-ui), background var(--dur-ui); }
  button:hover { background: var(--glass-hover); color: var(--text); }
  button.close:hover { background: #c94d40; color: #fff; }
  svg { width: 11px; height: 11px; fill: none; stroke: currentColor; stroke-width: 1.3; }
</style>
