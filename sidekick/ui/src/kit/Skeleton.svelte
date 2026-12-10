<script lang="ts">
  export let w = '100%';
  export let h = '14px';
</script>

<span class="sk" style="width:{w};height:{h}"></span>

<style>
  .sk { display: block; border-radius: 8px; background: linear-gradient(90deg, var(--glass-raised) 25%, var(--glass-hover) 50%, var(--glass-raised) 75%) 0 0 / 200% 100%; animation: shimmer 1.4s linear infinite; }
  @keyframes shimmer { to { background-position: -200% 0; } }
  @media (prefers-reduced-motion: reduce) { .sk { animation: none; } }
</style>
