<script lang="ts">
  // Icons are one SVG file per name in src/icons/. Unknown names render nothing (never a broken glyph).
  const files = import.meta.glob('../icons/*.svg', { query: '?raw', import: 'default', eager: true }) as Record<string, string>;
  const icons: Record<string, string> = {};
  for (const [path, svg] of Object.entries(files)) icons[path.split('/').pop()!.replace('.svg', '')] = svg;
  export let name: string;
  export let size = 18;
  let svg = '';
  $: svg = icons[name] ?? '';
</script>

<span class="icon" style="width:{size}px;height:{size}px" aria-hidden="true">{@html svg}</span>

<style>
  .icon { display: inline-flex; flex: none; color: inherit; }
  .icon :global(svg) { width: 100%; height: 100%; display: block; }
</style>
