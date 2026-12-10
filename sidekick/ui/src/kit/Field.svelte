<script lang="ts">
  export let label: string;
  export let value = '';
  export let placeholder = '';
  export let type: 'text' | 'email' | 'password' = 'text';
  export let hint = '';
  export let error = '';
  export let autocomplete: "off" | "email" | "username" | "current-password" | "new-password" = "off";
  export let onInput: ((value: string) => void) | undefined = undefined;
</script>

<label class="field" class:bad={!!error}>
  <span class="lbl">{label}</span>
  <input {type} bind:value {placeholder} {autocomplete} spellcheck="false"
    on:input={() => onInput?.(value)} />
  {#if error}<span class="msg bad">{error}</span>{:else if hint}<span class="msg">{hint}</span>{/if}
</label>

<style>
  .field { display: flex; flex-direction: column; gap: var(--space-2); }
  .lbl { font-size: var(--fs-caption); color: var(--muted); font-weight: 600; }
  input { height: var(--h-field); padding: 0 var(--space-4); border-radius: var(--radius-input); border: 1px solid var(--line-strong);
    background: rgba(255, 255, 255, 0.05); color: var(--text); font: inherit; font-size: var(--fs-body); outline: none; user-select: text;
    transition: border-color var(--dur-ui), background var(--dur-ui); }
  input:hover { border-color: rgba(255, 255, 255, 0.24); }
  input::placeholder { color: var(--faint); }
  input:focus { border-color: var(--mint); background: rgba(255, 255, 255, 0.08); }
  .bad input, .bad input:focus { border-color: var(--coral); }
  .msg { font-size: var(--fs-caption); color: var(--faint); }
  .msg.bad { color: var(--coral); }
</style>
