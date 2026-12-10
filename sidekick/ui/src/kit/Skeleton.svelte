<script lang="ts">
  // skeleton preset (docs/gui.md §6): glass shimmer sweep instead of a spinner. Static when reduced motion is on.
  import { skeleton } from '../motion/actions';
  export let w = '100%';
  export let h = '14px';
</script>

<span class="sk" style="width:{w};height:{h}" use:skeleton></span>

<style>
  .sk { display: block; border-radius: 8px; background: linear-gradient(90deg, var(--glass-raised) 25%, var(--glass-hover) 50%, var(--glass-raised) 75%) 0 0 / 200% 100%; }
</style>
