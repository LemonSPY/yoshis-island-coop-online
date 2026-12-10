<script lang="ts">
  // The mockups' search pill. Ctrl K (or /) focuses it from anywhere on the page.
  import { onMount } from 'svelte';
  import Icon from './Icon.svelte';
  let { value = $bindable(''), placeholder = 'Search games', width = 340, onEnter }:
    { value?: string; placeholder?: string; width?: number; onEnter?: (v: string) => void } = $props();
  let input: HTMLInputElement;
  onMount(() => {
    const key = (e: KeyboardEvent) => {
      const typing = (e.target as HTMLElement)?.closest?.('input, textarea, select');
      if ((e.ctrlKey && e.key.toLowerCase() === 'k') || (e.key === '/' && !typing)) { e.preventDefault(); input?.focus(); input?.select(); }
    };
    window.addEventListener('keydown', key);
    return () => window.removeEventListener('keydown', key);
  });
</script>

<label class="search" style="width:{width}px">
  <Icon name="search" size={16} />
  <input bind:this={input} bind:value {placeholder} spellcheck="false" aria-label={placeholder}
    onkeydown={(e) => { if (e.key === 'Enter') onEnter?.(value); if (e.key === 'Escape') { value = ''; input.blur(); } }} />
  <kbd>Ctrl K</kbd>
</label>

<style>
  .search { display: flex; align-items: center; gap: 10px; height: 44px; padding: 0 16px; border-radius: var(--radius-pill);
    background: rgba(255, 255, 255, .07); color: var(--faint); cursor: text; max-width: 100%;
    transition: background var(--dur-ui), box-shadow var(--dur-ui); }
  .search:hover { background: rgba(255, 255, 255, .09); }
  .search:focus-within { background: rgba(255, 255, 255, .1); box-shadow: inset 0 0 0 1px var(--mint), 0 0 0 4px rgba(123, 224, 160, .12); color: var(--text); }
  input { flex: 1; min-width: 0; border: 0; outline: 0; background: transparent; color: var(--text); font: inherit; font-size: 13.5px; user-select: text; }
  input::placeholder { color: var(--faint); }
  kbd { font-family: inherit; font-size: 11px; color: var(--faint); white-space: nowrap; }
  .search:focus-within kbd { opacity: 0; }
</style>
