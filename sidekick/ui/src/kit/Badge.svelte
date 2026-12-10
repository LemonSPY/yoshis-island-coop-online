<script lang="ts">
  // Honest labels: Playable/Co-op, In testing, Coming soon, NEW, Experimental. Tone follows docs/gui.md §3.
  export let tone: 'mint' | 'amber' | 'coral' | 'muted' | 'glass' = 'glass';
</script>

<span class="badge {tone}"><slot /></span>

<style>
  .badge { display: inline-flex; align-items: center; gap: 6px; height: 20px; padding: 0 8px; border-radius: 999px;
    font-size: 11px; font-weight: 700; letter-spacing: .06em; text-transform: uppercase; background: rgba(0,0,0,.45); color: var(--text); }
  .mint { color: var(--mint); }
  .amber { color: var(--amber); }
  .coral { color: var(--coral); }
  .muted { color: var(--muted); }
  .glass { color: var(--text); }
</style>
