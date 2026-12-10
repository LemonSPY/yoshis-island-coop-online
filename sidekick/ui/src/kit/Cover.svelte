<script lang="ts">
  // Cover art. Until metadata providers supply real art, a generated original picture (demo/art.ts), never third-party art.
  import { artFor, GRAIN } from '../demo/art';
  import type { Snippet } from 'svelte';
  let { title, src = '', ratio = '3:4', seed = '', fill = false, children }:
    { title: string; src?: string; ratio?: '3:4' | '16:9'; seed?: string; fill?: boolean; children?: Snippet } = $props();
  const art = $derived(artFor(seed || title));
</script>

<div class="cover" class:wide={ratio === '16:9'} class:fill style="background-image: {src ? 'none' : `${GRAIN}, ${art.motif}, ${art.background}`}; background-color: #101520">
  {#if src}<img {src} alt="" draggable="false" />{/if}
  {@render children?.()}
</div>

<style>
  .cover { position: relative; width: 100%; aspect-ratio: 3 / 4; border-radius: var(--radius-md); overflow: hidden;
    background-size: 160px 160px, cover, cover, cover; background-position: 0 0, center, center, center; background-repeat: repeat, no-repeat, no-repeat, no-repeat;
    box-shadow: 0 10px 28px rgba(0,0,0,.35); }
  .cover.wide { aspect-ratio: 16 / 9; }
  .cover.fill { position: absolute; inset: 0; width: 100%; height: 100%; aspect-ratio: auto; border-radius: 0; box-shadow: none; }
  img { width: 100%; height: 100%; object-fit: cover; display: block; }
</style>
