<script lang="ts">
  // Discord-style sign-in (docs/gui.md §0): Welcome back on the left, browser sign-in on the right.
  import { onMount } from 'svelte';
  import { on } from '../../bridge';
  import { app } from '../../shell/state';
  import { command, navigate, refresh, toast } from '../../shell/ui';
  import Field from '../../kit/Field.svelte';
  import Button from '../../kit/Button.svelte';
  import Icon from '../../kit/Icon.svelte';
  import Badge from '../../kit/Badge.svelte';

  let mode = $state<'login' | 'create'>('login');
  let email = $state('');
  let password = $state('');
  let busy = $state(false);
  let code = $state<{ code: string; url: string } | null>(null);
  let adult = $state(false);
  let error = $state('');

  const strength = $derived(password.length >= 12 ? (password.length >= 16 ? 3 : 2) : password.length ? 1 : 0);

  async function login(e: Event) {
    e.preventDefault();
    if (busy) return;
    if (!email.includes('@') || !password) { error = 'Enter your email and password.'; return; }
    error = '';
    busy = true;
    const result = await command('login-password', [email.trim(), password], true);
    busy = false;
    if (result.ok) {
      await refresh();             // the sign-in gate in App.svelte needs the signed-in state before Home
      toast('Welcome back.', 'good');
      navigate('home');
    } else {
      error = result.error ?? 'Sign-in failed.';
    }
  }

  async function browser() {
    code = null;
    const result = await command('login-browser', [], true);
    if (!result.ok) error = result.error ?? 'Browser sign-in is unavailable.';
  }

  onMount(() => {
    const off = on('auth_code', (c) => (code = c));
    const offState = on('state', async () => {
      await refresh();
      if ($app?.account?.signedIn) navigate('home');
    });
    return () => { off(); offState(); };
  });

</script>

<section class="auth">
  <div class="col form">
    <div class="brand"><Icon name="mark" size={28} /><span>SplitSync</span></div>
    <div class="tabs" role="tablist">
      <button role="tab" aria-selected={mode === 'login'} class:on={mode === 'login'} onclick={() => (mode = 'login')}>Welcome back</button>
      <button role="tab" aria-selected={mode === 'create'} class:on={mode === 'create'} onclick={() => (mode = 'create')}>Create account</button>
    </div>

    {#if mode === 'login'}
      <form onsubmit={login} class="stack">
        <Field label="Email" type="email" autocomplete="email" bind:value={email} placeholder="you@example.com" />
        <Field label="Password" type="password" autocomplete="current-password" bind:value={password} />
        {#if error}<p class="err" role="alert">{error}</p>{/if}
        <div class="row">
          <Button label={busy ? 'Signing in…' : 'Log in'} tone="primary" onClick={() => {}} />
          <button class="link" type="button" disabled title="Coming soon">Forgot password?</button>
        </div>
        <p class="alt">Need an account? <button type="button" class="link" onclick={() => (mode = 'create')}>Create one</button></p>
      </form>
    {:else}
      <div class="stack">
        <Field label="Email" type="email" autocomplete="email" bind:value={email} placeholder="you@example.com" hint="We send a verification link once email is live." />
        <Field label="Password" type="password" autocomplete="new-password" bind:value={password} hint="12 characters or more." />
        <div class="meter" data-level={strength} aria-label="Password strength"><span></span><span></span><span></span></div>
        <label class="check"><input type="checkbox" bind:checked={adult} /> I'm 13 or older</label>
        <p class="terms">By continuing you agree to the <a href="https://splitsync-lemonspy.devinmarr.chatgpt.site/terms" target="_blank" rel="noreferrer">terms</a> and <a href="https://splitsync-lemonspy.devinmarr.chatgpt.site/privacy" target="_blank" rel="noreferrer">privacy policy</a>.</p>
        <div class="row">
          <Button label="Continue" tone="primary" status="planned" needs="client-signup" />
          <Badge tone="muted">Coming soon</Badge>
        </div>
        <p class="hint">Accounts are created on the SplitSync website for now. Sign in with your browser on the right.</p>
      </div>
    {/if}
  </div>

  <div class="col side">
    <h2>Sign in with your browser</h2>
    <p class="muted">Approve a short code on the website. Nothing is typed into the launcher.</p>
    {#if code}
      <div class="code" aria-live="polite">{code.code}</div>
      <a class="url" href={code.url} target="_blank" rel="noreferrer">{code.url}</a>
      <p class="hint">Waiting for approval…</p>
    {:else}
      <Button label="Get a sign-in code" icon="send" onClick={browser} />
    {/if}
  </div>
</section>

<style>
  .auth { flex: 1; display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: var(--space-10); align-items: center; padding: 40px 56px; max-width: 960px; margin: 0 auto; width: 100%; box-sizing: border-box; }
  .col { display: flex; flex-direction: column; gap: var(--space-4); }
  .brand { display: flex; align-items: center; gap: 10px; font-weight: 800; font-size: 17px; }
  .tabs { display: flex; gap: var(--space-6); border-bottom: 1px solid var(--line); }
  .tabs button { background: none; border: 0; color: var(--muted); font: inherit; font-weight: 600; font-size: 15px; padding: 8px 0; cursor: pointer; border-bottom: 2px solid transparent; }
  .tabs button.on { color: var(--text); border-bottom-color: var(--mint); }
  .stack { display: flex; flex-direction: column; gap: var(--space-4); }
  .row { display: flex; align-items: center; gap: var(--space-4); flex-wrap: wrap; }
  .link { background: none; border: 0; color: var(--mint); font: inherit; cursor: pointer; padding: 0; }
  .link:disabled { color: var(--faint); cursor: default; }
  .alt, .hint, .terms { margin: 0; color: var(--muted); font-size: var(--fs-caption); }
  .hint, .terms { color: var(--faint); }
  .terms a { color: var(--muted); }
  .err { margin: 0; color: var(--coral); font-size: var(--fs-caption); }
  .check { display: flex; gap: 8px; align-items: center; color: var(--muted); font-size: var(--fs-caption); }
  .meter { display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; }
  .meter span { height: 4px; border-radius: 4px; background: var(--line); }
  .meter[data-level='1'] span:nth-child(1) { background: var(--coral); }
  .meter[data-level='2'] span:nth-child(-n+2) { background: var(--amber); }
  .meter[data-level='3'] span { background: var(--mint); }
  .side { padding: var(--space-8); border-radius: var(--radius-lg); background: var(--glass-raised); align-items: flex-start; }
  h2 { margin: 0; font-size: var(--fs-title); }
  .muted { margin: 0; color: var(--muted); }
  .code { font-family: ui-monospace, Menlo, Consolas, monospace; font-size: 30px; font-weight: 800; letter-spacing: 0.12em; color: var(--mint); }
  .url { color: var(--muted); font-size: var(--fs-caption); word-break: break-all; user-select: text; }
  @media (max-width: 760px) { .auth { grid-template-columns: 1fr; gap: var(--space-6); padding: 24px; } }
</style>
