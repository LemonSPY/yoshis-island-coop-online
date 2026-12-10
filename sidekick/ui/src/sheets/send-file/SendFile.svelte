<script lang="ts">
  // Send a file to a friend (file-send, existing peer-to-peer backend). Pick the file and the friend.
  import { app } from '../../shell/state';
  import { command, closeSheet } from '../../shell/ui';
  import Button from '../../kit/Button.svelte';
  import Badge from '../../kit/Badge.svelte';
  import type { Friend, LibraryFile } from '../../bridge/types';
  import { untrack } from 'svelte';

  let { ctx }: { ctx?: { friend?: Friend; file?: LibraryFile } } = $props();
  // Preselect from ctx once; SheetHost remounts the sheet whenever it is opened with a new ctx.
  let friendId = $state(untrack(() => ctx?.friend?.id ?? ''));
  let fileId = $state(untrack(() => ctx?.file?.id ?? ''));
  let busy = $state(false);
  const friends = $derived($app?.friends ?? []);
  const files = $derived($app?.files ?? []);
  const who = $derived(friends.find((f) => f.id === friendId));
  const canSend = $derived(!!who?.email && !!fileId);

  async function send() {
    if (!who || !fileId) return;
    busy = true;
    const result = await command('file-send', [fileId, who.email ?? who.name], true);
    busy = false;
    if (result.ok) closeSheet();
  }
</script>

<div class="send">
  <h3>File</h3>
  <div class="list">
    {#each files as f (f.id)}
      <button class="opt" class:on={fileId === f.id} onclick={() => (fileId = f.id)}>{f.name}</button>
    {:else}<p class="muted">Add a file in Library → Files first.</p>{/each}
  </div>
  <h3>Friend</h3>
  <div class="list">
    {#each friends as f (f.id)}
      <button class="opt" class:on={friendId === f.id} onclick={() => (friendId = f.id)}>
        {f.name}{f.email ? '' : ' · no account email yet'}
      </button>
    {:else}<p class="muted">Add a friend first.</p>{/each}
  </div>
  {#if who && !who.email}<p class="muted">Add {who.name}'s SplitSync account email in Friends before sending.</p>{/if}
  <footer>
    <Button label={busy ? 'Sending…' : 'Send file'} tone="primary" disabled={!canSend || busy} reason="Pick a file and a friend with an account email" onClick={send} />
    <Badge tone="muted">Both launchers must be open</Badge>
  </footer>
</div>

<style>
  .send { display: flex; flex-direction: column; gap: var(--space-3); }
  h3 { margin: var(--space-3) 0 0; font-size: 13px; font-weight: 700; color: var(--muted); }
  .list { display: flex; flex-direction: column; gap: 4px; }
  .opt { text-align: left; background: var(--glass-raised); border: 0; color: var(--text); font: inherit; padding: 10px 12px; border-radius: var(--radius-sm); cursor: pointer; }
  .opt.on { outline: 1px solid var(--mint); }
  .muted { margin: 0; color: var(--muted); font-size: var(--fs-caption); }
  footer { display: flex; align-items: center; gap: var(--space-3); padding-top: var(--space-4); border-top: 1px solid var(--line); }
</style>
