<script lang="ts">
  // Honest labels: Playable/Co-op, In testing, Coming soon, NEW, Experimental. Tone follows docs/gui.md §3.
  export let tone: 'mint' | 'amber' | 'coral' | 'muted' | 'glass' = 'glass';
</script>

<span class="badge {tone}"><slot /></span>

<style>
  /* Pill, tinted by its tone. Mint and amber are status colors; coral is reserved for leave, remove or conflict. */
  .badge { display: inline-flex; align-items: center; gap: var(--space-2); height: 22px; padding: 0 var(--space-3); border-radius: var(--radius-pill);
    font-size: var(--fs-caption); font-weight: 700; letter-spacing: 0.06em; text-transform: uppercase; background: var(--badge-bg); color: var(--text); white-space: nowrap; }
  .mint { color: var(--mint); background: color-mix(in srgb, var(--mint) 14%, transparent); }
  .amber { color: var(--amber); background: color-mix(in srgb, var(--amber) 14%, transparent); }
  .coral { color: var(--coral); background: color-mix(in srgb, var(--coral) 14%, transparent); }
  .muted { color: var(--muted); }
  .glass { color: var(--text); }
</style>
