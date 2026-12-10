<script lang="ts">
  // page_in preset (docs/gui.md §6): content fades and rises 8 px, 180 ms. Reduce motion makes it a plain 60 ms fade.
  import { pageIn } from '../motion/transitions';
</script>

<div class="page" in:pageIn>
  <slot />
</div>

<style>
  .page { flex: 1; min-height: 0; display: flex; flex-direction: column; overflow: auto; padding: 28px 36px 36px; }
</style>
