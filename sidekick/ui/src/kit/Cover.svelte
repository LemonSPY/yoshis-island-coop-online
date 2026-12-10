<script lang="ts">
  // Cover art: the art is the card. Real art (src) when metadata has it; until then our own island painting,
  // tinted per game (demo/art.ts). A soft inner edge and shadow, like the mockups.
  import { artFor, ISLAND, ISLAND_SMALL } from '../demo/art';
  import type { Snippet } from 'svelte';
  let { title, src = '', ratio = '3:4', seed = '', fill = false, position = '', large = false, children }:
    { title: string; src?: string; ratio?: '3:4' | '16:9' | 'strip'; seed?: string; fill?: boolean; position?: string; large?: boolean; children?: Snippet } = $props();
  const art = $derived(artFor(seed || title));
  const image = $derived(src || (large || fill ? ISLAND : ISLAND_SMALL));
</script>

<div class="cover" class:wide={ratio === '16:9'} class:strip={ratio === 'strip'} class:fill>
  <img src={image} alt="" draggable="false" loading="lazy" decoding="async"
    style="object-position:{position || art.position}; filter:{src ? 'none' : art.filter}" />
  {@render children?.()}
</div>

<style>
  .cover { position: relative; width: 100%; aspect-ratio: 3 / 4; border-radius: var(--radius-card); overflow: hidden; background: #0d1418;
    box-shadow: var(--shadow-card); }
  .cover::after { content: ""; position: absolute; inset: 0; border-radius: inherit; pointer-events: none; box-shadow: inset 0 0 0 1px rgba(255, 255, 255, .1); }
  .cover.wide { aspect-ratio: 16 / 9; }
  .cover.strip { aspect-ratio: auto; height: 150px; }
  .cover.fill { position: absolute; inset: 0; width: 100%; height: 100%; aspect-ratio: auto; border-radius: 0; box-shadow: none; }
  .cover.fill::after { display: none; }
  img { width: 100%; height: 100%; object-fit: cover; display: block; transition: transform 1.2s var(--ease-emph), filter var(--dur-ui); }
</style>
