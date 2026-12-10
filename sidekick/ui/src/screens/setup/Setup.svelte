<script lang="ts">
  // Profile setup (docs/gui.md §0): three short, skippable steps. Saving the profile and the folder scan are planned.
  import { app } from '../../shell/state';
  import { navigate } from '../../shell/ui';
  import Field from '../../kit/Field.svelte';
  import Button from '../../kit/Button.svelte';
  import Avatar from '../../kit/Avatar.svelte';
  import Badge from '../../kit/Badge.svelte';

  const avatars = ['mint-spark', 'coral-moon', 'blue-wave', 'amber-sun', 'violet-star', 'teal-leaf'];
  let step = $state(0);
  let name = $state($app?.account?.displayName ?? '');
  let username = $state('');
  let avatar = $state($app?.account?.avatar ?? 'mint-spark');
  const names = ['Name', 'Avatar', 'Games folder'];
  const finish = () => navigate('home');
  const next = () => (step < 2 ? step++ : finish());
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
          <Field label="Display name" bind:value={name} placeholder="Your name" />
          <Field label="Username" bind:value={username} placeholder="@yourname" hint="Checking availability needs your SplitSync account (coming soon)." />
          <div class="row"><Badge tone="muted">Needs profile</Badge></div>
        </div>
        <div class="card" aria-label="Preview">
          <Avatar id={avatar} name={name || 'P'} size={56} presence="online" />
          <div><b>{name || 'Your name'}</b><small>{username ? '@' + username : '@username'}</small></div>
        </div>
      </div>
    {:else if step === 1}
      <h1>Choose an avatar</h1>
      <p class="muted">Upload and crop is coming soon. These are original SplitSync avatars.</p>
      <div class="grid">
        {#each avatars as id}
          <button class="pick" class:on={avatar === id} aria-pressed={avatar === id} onclick={() => (avatar = id)}>
            <Avatar {id} name={name || 'P'} size={64} />
          </button>
        {/each}
      </div>
    {:else}
      <h1>Where are your games?</h1>
      <p class="muted">Pick the folders SplitSync should look in. Scanning checks file fingerprints on this PC and uploads nothing.</p>
      <div class="stack">
        <Field label="Folder" placeholder="D:\Games\Roms" hint="Folder picking and scanning are coming soon." />
        <div class="row"><Badge tone="muted">Needs rom-scan</Badge></div>
      </div>
    {/if}
  </div>

  <footer>
    <button class="link" onclick={finish}>Skip for now</button>
    <span class="grow"></span>
    {#if step > 0}<Button label="Back" onClick={() => step--} />{/if}
    <Button label={step === 2 ? 'Finish' : 'Next'} tone="primary" onClick={next} />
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
  .pick { padding: 8px; border-radius: 50%; border: 2px solid transparent; background: none; cursor: pointer; display: grid; place-items: center; }
  .pick.on { border-color: var(--mint); }
  footer { display: flex; align-items: center; gap: var(--space-3); padding-top: var(--space-6); border-top: 1px solid var(--line); }
  .grow { flex: 1; }
  .link { background: none; border: 0; color: var(--muted); font: inherit; cursor: pointer; }
  .link:hover { color: var(--text); }
  @media (max-width: 760px) { .setup { padding: 24px; } .split { grid-template-columns: 1fr; } }
</style>
