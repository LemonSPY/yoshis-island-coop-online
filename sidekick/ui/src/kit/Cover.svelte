<script lang="ts">
  // Cover art. Until the metadata providers supply art, a generated original gradient with the title (never a real cover).
  export let title: string;
  export let src = '';
  export let ratio: '3:4' | '16:9' = '3:4';
  export let seed = '';
  /** Fill the parent (used for full-bleed art on the game page). */
  export let fill = false;
  const hue = (s: string) => [...s].reduce((h, c) => (h * 31 + c.charCodeAt(0)) % 360, 7);
  $: h = hue(seed || title);
  $: bg = `linear-gradient(160deg, hsl(${h} 48% 34%), hsl(${(h + 50) % 360} 42% 14%))`;
</script>

<div class="cover" class:wide={ratio === '16:9'} class:fill style="background:{src ? '' : bg}">
  {#if src}<img {src} alt="" draggable="false" />{:else}<span class="ghost">{title}</span>{/if}
  <slot />
</div>

<style>
  .cover { position: relative; width: 100%; aspect-ratio: 3 / 4; border-radius: var(--radius-md); overflow: hidden; background-size: cover; }
  .cover.wide { aspect-ratio: 16 / 9; }
  .cover.fill { position: absolute; inset: 0; width: 100%; height: 100%; aspect-ratio: auto; border-radius: 0; }
  img { width: 100%; height: 100%; object-fit: cover; display: block; }
  .ghost { position: absolute; left: 12px; right: 12px; bottom: 12px; font-weight: 800; font-size: 15px; line-height: 1.15; color: rgba(255,255,255,.9); text-shadow: 0 2px 10px rgba(0,0,0,.4); }
</style>
