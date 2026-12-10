<script lang="ts">
  export let checked = false;
  export let label: string;
  export let disabled = false;
  export let onChange: ((value: boolean) => void) | undefined = undefined;
  function flip() { if (disabled) return; checked = !checked; onChange?.(checked); }
</script>

<button class="toggle" class:on={checked} role="switch" aria-checked={checked} aria-label={label} {disabled} on:click={flip}>
  <span class="knob"></span>
</button>

<style>
  .toggle { width: 42px; height: 24px; border-radius: 999px; border: 0; background: var(--glass-raised); position: relative; cursor: pointer; flex: none; transition: background var(--dur-ui); }
  .toggle.on { background: var(--mint); }
  .knob { position: absolute; top: 3px; left: 3px; width: 18px; height: 18px; border-radius: 50%; background: var(--text); transition: transform var(--dur-ui) var(--ease-spring); }
  .toggle.on .knob { transform: translateX(18px); background: var(--mint-ink); }
  .toggle:disabled { opacity: .45; cursor: default; }
</style>
