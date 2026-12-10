<script lang="ts">
  import { route } from './state';
  import { screens } from '../screens';
  import PageIn from './PageIn.svelte';
  $: Screen = screens[$route.page];
</script>

{#if Screen}
  {#key $route.page + ($route.gameId ?? '')}
    <PageIn>
      <svelte:component this={Screen} />
    </PageIn>
  {/key}
{/if}
