<script lang="ts">
  // page_in preset (docs/gui.md §6): content fades and rises 8 px, 180 ms. Reduce motion makes it a plain fade.
  import { fly } from 'svelte/transition';
  import { app } from './state';
  $: reduce = !!$app?.settings?.reduceMotion;
</script>

<div class="page" in:fly={{ y: reduce ? 0 : 8, duration: reduce ? 0 : 180 }}>
  <slot />
</div>

<style>
  .page { flex: 1; min-height: 0; display: flex; flex-direction: column; overflow: auto; padding: 28px 36px 36px; }
</style>
