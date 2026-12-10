<script lang="ts">
  // Full-bleed blurred island art behind the glass, for sign-in and profile setup (continues from the splash).
  import { ISLAND } from '../demo/art';
</script>

<div class="bg" aria-hidden="true"><img src={ISLAND} alt="" /></div>
<div class="vignette" aria-hidden="true"></div>

<style>
  .bg { position: absolute; inset: -40px; z-index: -2; animation: in 1.2s ease-out both; }
  .bg img { width: 100%; height: 100%; object-fit: cover; filter: blur(22px) saturate(150%) brightness(.62); transform: scale(1.02); }
  .vignette { position: absolute; inset: 0; z-index: -1;
    background: radial-gradient(75% 75% at 50% 45%, rgba(6, 10, 12, .1) 0%, rgba(6, 10, 12, .5) 70%, rgba(6, 10, 12, .8) 100%); }
  @keyframes in { from { opacity: .4; } }
</style>
