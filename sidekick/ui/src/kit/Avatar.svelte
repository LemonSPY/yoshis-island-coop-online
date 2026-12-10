<script lang="ts">
  // Original generated avatars: a colour pair + the SplitSync mark motif. Keys match fixtures (mint-spark, coral-moon...).
  export let id = 'mint-spark';
  export let name = '';
  export let size = 36;
  export let presence: 'online' | 'hosting' | 'away' | 'offline' | '' = '';
  const palette: Record<string, [string, string]> = {
    'mint-spark': ['#7be0a0', '#1f6b4a'], 'coral-moon': ['#ff8a7a', '#7a2f2a'],
    'blue-wave': ['#7fb3ff', '#24407a'], 'amber-sun': ['#f5c063', '#7a5a1c'],
    'violet-star': ['#b9a2ff', '#3b2a7a'], 'teal-leaf': ['#5fd6d0', '#1d5b59'],
  };
  $: [a, b] = palette[id] ?? palette['mint-spark'];
  $: initial = (name || '?').trim().charAt(0).toUpperCase();
  const dot: Record<string, string> = { online: 'var(--mint)', hosting: 'var(--mint)', away: 'var(--amber)', offline: 'var(--faint)' };
</script>

<span class="av" style="width:{size}px;height:{size}px;background:linear-gradient(140deg,{a},{b});font-size:{size * 0.42}px">
  {initial}
  {#if presence}<span class="dot" style="background:{dot[presence]}"></span>{/if}
</span>

<style>
  .av { position: relative; border-radius: 50%; display: inline-grid; place-items: center; flex: none; color: #0b0f14; font-weight: 800; }
  .dot { position: absolute; right: -1px; bottom: -1px; width: 10px; height: 10px; border-radius: 50%; border: 2px solid var(--glass-sidebar); }
</style>
