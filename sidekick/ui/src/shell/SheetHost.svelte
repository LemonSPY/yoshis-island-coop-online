<script lang="ts">
  import { sheet } from './state';
  import { closeSheet } from './ui';
  import Sheet from '../kit/Sheet.svelte';
  import { sheets, sheetTitle } from '../sheets';
</script>

{#if $sheet && sheets[$sheet.name]}
  {@const Body = sheets[$sheet.name]}
  <Sheet title={sheetTitle($sheet.name, $sheet.ctx)} onClose={closeSheet}>
    <svelte:component this={Body} ctx={$sheet.ctx} />
  </Sheet>
{/if}
