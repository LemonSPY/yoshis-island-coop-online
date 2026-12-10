<script lang="ts">
  // Review the folder scan: what was found (add one at a time) and which folders are scanned.
  // The sheet and the games-folder step of profile setup (`setup`) both render this.
  import { app } from '../../shell/state';
  import { pageIn } from '../../motion/transitions';
  import SlotBar from '../../kit/SlotBar.svelte';

  let { setup = false }: { setup?: boolean } = $props();
  const found = $derived($app?.found ?? []);
  const folders = $derived($app?.settings.folders ?? []);
</script>

<div class="found">
  {#if setup}
    <div class="actions">
      <SlotBar slot="setup.games.pick" ctx={$app} />
      {#if folders.length}<SlotBar slot="setup.games.scan" ctx={$app} />{/if}
      {#if found.some((f) => !f.needs)}<SlotBar slot="setup.games.add" ctx={$app} />{/if}
    </div>
  {/if}
  {#if !setup || folders.length || found.length}
  <section aria-live="polite">
    <span class="label">New games</span>
    {#each found as f, i (f.gameId)}
      <div class="row" in:pageIn={{ delay: i * 90 }}>
        <div class="text">
          <b>{f.title} <small class="system">{f.system}</small></b>
          <small title={f.path}>{f.path}</small>
          {#if f.needs}<small class="needs">{f.needs}</small>{/if}
        </div>
        <SlotBar slot={f.needs ? 'found.row.setup' : 'found.row'} ctx={f} size="sm" />
      </div>
    {:else}
      <p class="empty">{$app?.scanning ? 'Scanning…' : 'Nothing new. Scan again after adding files to a folder.'}</p>
    {/each}
  </section>
  {/if}

  <section>
    <span class="label">Folders</span>
    {#each folders as folder (folder)}
      <div class="row">
        <div class="text"><small title={folder}>{folder}</small></div>
        <SlotBar slot="folder.row" ctx={folder} size="sm" />
      </div>
    {:else}
      <p class="empty">No folders yet. Add the one that holds your games.</p>
    {/each}
  </section>

  {#if !setup}<footer><SlotBar slot="found.footer" ctx={$app} /></footer>{/if}
</div>

<style>
  .found { display: flex; flex-direction: column; gap: var(--space-6); }
  section { display: flex; flex-direction: column; }
  .label { color: var(--muted); font-size: var(--fs-caption); font-weight: 600; }
  .row { display: flex; justify-content: space-between; align-items: center; gap: var(--space-4); padding: var(--space-3) 0; border-bottom: 1px solid var(--line); }
  .text { display: flex; flex-direction: column; min-width: 0; }
  .text small { color: var(--muted); font-size: var(--fs-caption); overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
  .text .system { margin-left: var(--space-2); }
  .text .needs { color: var(--amber); white-space: normal; }
  .empty { color: var(--muted); font-size: var(--fs-caption); margin: var(--space-3) 0 0; }
  .actions { display: flex; flex-wrap: wrap; gap: var(--space-3); }
  footer { padding-top: var(--space-4); border-top: 1px solid var(--line); }
</style>
