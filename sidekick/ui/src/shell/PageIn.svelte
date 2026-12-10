<script lang="ts">
  // page_in preset (docs/gui.md §6): content fades and rises 8 px, 180 ms. Reduce motion makes it a plain 60 ms fade.
  import { pageIn } from '../motion/transitions';
  import { route } from './state';
  // Full-bleed pages (splash, sign in, profile setup) own the whole window: no page padding.
  $: bleed = ['intro', 'auth', 'setup'].includes($route.page);
</script>

<div class="page" class:bleed in:pageIn>
  <slot />
</div>

<style>
  .page { flex: 1; min-height: 0; display: flex; flex-direction: column; overflow: auto; padding: var(--page-top) var(--page-x) 40px; }
  .page.bleed { padding: 0; overflow: hidden; }
</style>
