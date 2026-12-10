<script lang="ts">
  // Profile setup (docs/gui.md §0): three short, skippable steps. Name and avatar are saved to the account;
  // the folder scan is planned. "Next" saves the step; "Skip for now" saves nothing more.
  import { onMount } from 'svelte';
  import { api } from '../../bridge';
  import { app } from '../../shell/state';
  import { command, navigate, refresh } from '../../shell/ui';
  import { avatarPng } from '../../kit/avatars';
  import Field from '../../kit/Field.svelte';
  import Button from '../../kit/Button.svelte';
  import Avatar from '../../kit/Avatar.svelte';
  import Badge from '../../kit/Badge.svelte';

  const avatars = ['mint-spark', 'coral-moon', 'blue-wave', 'amber-sun', 'violet-star', 'teal-leaf'];
  let step = $state(0);
  let name = $state($app?.account?.displayName ?? '');
  let username = $state($app?.account?.username ?? '');
  let avatar = $state($app?.account?.avatar ?? 'mint-spark');
  let picked = $state(false);       // upload only an avatar the player chose here
  let own = $state($app?.account?.avatar?.startsWith('data:') ? $app.account.avatar : '');
  let busy = $state(false);
  let error = $state('');
  let check = $state<{ name: string; available: boolean; message: string } | null>(null);
  let timer: ReturnType<typeof setTimeout>;
  const names = ['Name', 'Avatar', 'Games folder'];
  const clean = (value: string) => value.trim().replace(/^@+/, '').toLowerCase();
  const handle = $derived(clean(username));
  const finish = () => navigate('home');

  // An existing account may already have a profile: fill in whatever the player hasn't typed over.
  onMount(() => {
    void (async () => {
      await api.call('profile-refresh');
      await refresh();
      name ||= $app?.account?.displayName ?? '';
      username ||= $app?.account?.username ?? '';
      if (!picked) {
        avatar = $app?.account?.avatar ?? avatar;
        if (avatar.startsWith('data:')) own = avatar;
      }
    })();
    return () => clearTimeout(timer);
  });

  function typed() {
    error = '';
    check = null;
    clearTimeout(timer);
    timer = setTimeout(async () => {
      const wanted = clean(username);
      if (!wanted || wanted === $app?.account?.username) return;
      const result = await api.call<{ available: boolean; message: string }>('username-check', [wanted]);
      if (wanted !== clean(username)) return;          // typed on since
      if (result.data) check = { name: wanted, ...result.data };
      else if (!result.ok) check = { name: wanted, available: true, message: result.error ?? '' };
    }, 450);
  }

  function choose(id: string) {
    avatar = id;
    picked = true;
    error = '';
  }

  function upload(e: Event) {
    const input = e.currentTarget as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (!file) return;
    if (!['image/png', 'image/jpeg', 'image/webp'].includes(file.type) || file.size > 2 * 1024 * 1024) {
      error = 'Pick a PNG, JPEG or WebP picture under 2 MB.';
      return;
    }
    const reader = new FileReader();
    reader.onload = () => { own = String(reader.result); choose(own); };
    reader.readAsDataURL(file);
  }

  async function save(): Promise<boolean> {
    if (step === 0) {
      const changedName = name.trim() !== ($app?.account?.displayName ?? '') ? name.trim() : '';
      const changedHandle = handle !== ($app?.account?.username ?? '') ? handle : '';
      if (!changedName && !changedHandle) return true;
      const result = await command('profile-save', [changedName, changedHandle], true);
      if (!result.ok) error = result.error ?? 'Could not save your name.';
      return result.ok;
    }
    if (step === 1 && picked) {
      const image = avatar.startsWith('data:') ? avatar : await avatarPng(avatar);
      const result = await command('avatar-save', [image], true);
      if (!result.ok) error = result.error ?? 'Could not save your avatar.';
      else picked = false;
      return result.ok;
    }
    return true;
  }

  async function next() {
    if (busy) return;
    busy = true;
    error = '';
    const saved = await save();
    busy = false;
    if (!saved) return;
    if (step < 2) step++;
    else finish();
  }

  function back() {
    error = '';
    step--;
  }
</script>

<section class="setup">
  <div class="steps" aria-label="Progress">
    {#each names as label, i}
      <span class="dot" class:on={i <= step}></span>
    {/each}
    <span class="label">Step {step + 1} of 3 · {names[step]}</span>
  </div>

  <div class="body">
    {#if step === 0}
      <h1>Pick a name</h1>
      <p class="muted">Friends see this on your card. You can change it later.</p>
      <div class="split">
        <div class="stack">
          <Field label="Display name" bind:value={name} placeholder="Your name" onInput={() => (error = '')} />
          <Field label="Username" bind:value={username} placeholder="@yourname" onInput={typed}
            hint={check?.available ? check.message : 'Friends can find you by this.'}
            error={check && !check.available ? check.message : ''} />
        </div>
        <div class="card" aria-label="Preview">
          <Avatar id={avatar} name={name || 'P'} size={56} presence="online" />
          <div><b>{name || 'Your name'}</b><small>{handle ? '@' + handle : '@username'}</small></div>
        </div>
      </div>
    {:else if step === 1}
      <h1>Choose an avatar</h1>
      <p class="muted">Use your own picture (cropped to a square from the middle) or one of the SplitSync avatars.</p>
      <div class="grid">
        {#if own}
          <button class="pick" class:on={avatar === own} aria-pressed={avatar === own} aria-label="Your picture" onclick={() => choose(own)}>
            <Avatar id={own} name={name || 'P'} size={64} />
          </button>
        {/if}
        {#each avatars as id}
          <button class="pick" class:on={avatar === id} aria-pressed={avatar === id} aria-label={id.replace('-', ' ')} onclick={() => choose(id)}>
            <Avatar {id} name={name || 'P'} size={64} />
          </button>
        {/each}
      </div>
      <label class="upload">Upload a picture
        <input type="file" accept="image/png,image/jpeg,image/webp" onchange={upload} />
      </label>
    {:else}
      <h1>Where are your games?</h1>
      <p class="muted">Pick the folders SplitSync should look in. Scanning checks file fingerprints on this PC and uploads nothing.</p>
      <div class="stack">
        <Field label="Folder" placeholder="D:\Games\Roms" hint="Folder picking and scanning are coming soon." />
        <div class="row"><Badge tone="muted">Coming soon</Badge></div>
      </div>
    {/if}
    {#if error}<p class="err" role="alert">{error}</p>{/if}
  </div>

  <footer>
    <button class="link" onclick={finish}>Skip for now</button>
    <span class="grow"></span>
    {#if step > 0}<Button label="Back" onClick={back} />{/if}
    <Button label={busy ? 'Saving…' : step === 2 ? 'Finish' : 'Next'} tone="primary" disabled={busy} onClick={next} />
  </footer>
</section>

<style>
  .setup { flex: 1; display: flex; flex-direction: column; max-width: 860px; width: 100%; margin: 0 auto; padding: 40px 56px; box-sizing: border-box; }
  .steps { display: flex; align-items: center; gap: 8px; }
  .dot { width: 8px; height: 8px; border-radius: 50%; background: var(--line); }
  .dot.on { background: var(--mint); }
  .label { margin-left: 10px; color: var(--faint); font-size: var(--fs-caption); }
  .body { flex: 1; display: flex; flex-direction: column; gap: var(--space-4); padding-top: 40px; }
  h1 { margin: 0; font-size: 28px; font-weight: 800; letter-spacing: -0.02em; }
  .muted { margin: 0; color: var(--muted); }
  .split { display: grid; grid-template-columns: minmax(0, 1fr) 260px; gap: var(--space-8); align-items: start; margin-top: var(--space-4); }
  .stack { display: flex; flex-direction: column; gap: var(--space-4); }
  .row { display: flex; gap: var(--space-2); }
  .card { display: flex; flex-direction: column; gap: var(--space-3); padding: var(--space-5); border-radius: var(--radius-lg); background: var(--glass-raised); }
  .card b { display: block; font-size: 16px; }
  .card small { color: var(--muted); }
  .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(96px, 1fr)); gap: var(--space-4); margin-top: var(--space-4); }
  .pick { justify-self: center; padding: 8px; border-radius: 50%; border: 2px solid transparent; background: none; cursor: pointer; display: grid; place-items: center; }
  .pick.on { border-color: var(--mint); }
  footer { display: flex; align-items: center; gap: var(--space-3); padding-top: var(--space-6); border-top: 1px solid var(--line); }
  .grow { flex: 1; }
  .err { margin: 0; color: var(--coral); font-size: var(--fs-caption); }
  .upload { position: relative; align-self: flex-start; padding: 10px 18px; border-radius: var(--radius-button); background: var(--glass-button); font-weight: 700; cursor: pointer; }
  .upload:hover { background: var(--glass-hover); }
  .upload:focus-within { outline: 2px solid var(--mint); }
  .upload input { position: absolute; width: 1px; height: 1px; opacity: 0; }
  .link { background: none; border: 0; color: var(--muted); font: inherit; cursor: pointer; }
  .link:hover { color: var(--text); }
  @media (max-width: 760px) { .setup { padding: 24px; } .split { grid-template-columns: 1fr; } }
</style>
