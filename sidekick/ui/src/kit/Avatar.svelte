<script lang="ts">
  // Original generated avatars: a colour pair + a SplitSync motif (see avatars.ts). Unknown ids fall back to an initial.
  // A data: URL as the id is the player's own picture.
  import { avatarDef, motifSvg, FALLBACK_AVATAR } from './avatars';
  export let id = FALLBACK_AVATAR;
  export let name = '';
  export let size = 36;
  export let presence: 'online' | 'hosting' | 'away' | 'offline' | '' = '';
  $: def = avatarDef(id);
  $: initial = (name || '?').trim().charAt(0).toUpperCase();
  const dot: Record<string, string> = { online: 'var(--mint)', hosting: 'var(--mint)', away: 'var(--amber)', offline: 'var(--faint)' };
</script>

<span class="av" role="img" aria-label={name || 'Avatar'}
  style="width:{size}px;height:{size}px;font-size:{size * 0.42}px;background:{def ? `linear-gradient(140deg,${def.from},${def.to})` : 'linear-gradient(140deg,#7be0a0,#1f6b4a)'}">
  {#if id.startsWith('data:image/')}
    <img src={id} alt="" />
  {:else if def}
    <span class="mark">{@html motifSvg(def.motif)}</span>
  {:else}
    {initial}
  {/if}
  {#if presence}<span class="dot" style="background:{dot[presence]}"></span>{/if}
</span>

<style>
  .av { position: relative; border-radius: 50%; display: inline-grid; place-items: center; flex: none; overflow: visible; color: #0b0f14; font-weight: 800; }
  img { width: 100%; height: 100%; border-radius: 50%; object-fit: cover; }
  .mark { display: block; width: 100%; height: 100%; border-radius: 50%; overflow: hidden; color: #fffdf6; opacity: 0.92; }
  .mark :global(svg) { display: block; transform: scale(0.62); }
  .dot { position: absolute; right: -1px; bottom: -1px; width: 10px; height: 10px; border-radius: 50%; border: 2px solid var(--glass-sidebar); }
</style>
