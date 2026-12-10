<script lang="ts">
  import { sheet } from './state';
  import { closeSheet } from './ui';
  import Sheet from '../kit/Sheet.svelte';
  import { sheets, sheetTitle, sheetSubtitle, sheetWidth } from '../sheets';
</script>

{#if $sheet && sheets[$sheet.name]}
  {@const Body = sheets[$sheet.name]}
  <Sheet title={sheetTitle($sheet.name, $sheet.ctx)} subtitle={sheetSubtitle($sheet.name, $sheet.ctx)} width={sheetWidth($sheet.name)} onClose={closeSheet}>
    <!-- Keyed on the sheet state: opening a sheet again (even the same one) starts fresh with the new ctx. -->
    {#key $sheet}
      <svelte:component this={Body} ctx={$sheet.ctx} />
    {/key}
  </Sheet>
{/if}
