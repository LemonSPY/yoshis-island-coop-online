"use client";

import { useState, type FormEvent } from "react";

const errorMessages: Record<string, string> = {
  invalid_origin: "Please reload the page and try again.",
  invalid_signup: "Use a valid email and a password of 12–128 characters.",
  email_registered: "That email is already registered. Try signing in.",
  invalid_credentials: "Invalid email or password.",
  rate_limited: "Too many attempts. Please try again later.",
  account_recovery_required: "This early account needs recovery. Please contact the project maintainer.",
  internal_error: "The account service had a problem. Please retry.",
};

export default function AccountForm({ signedIn = false }: { signedIn?: boolean }) {
  const [mode, setMode] = useState<"login" | "signup">("signup");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true); setError("");
    const data = new FormData(event.currentTarget);
    try {
      const response = await fetch(`/api/auth/${mode}`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ email: data.get("email"), password: data.get("password") }) });
      const result = await response.json() as { error?: string; message?: string };
      if (!response.ok) { setError(result.message || errorMessages[result.error || ""] || "Something went wrong. Please retry."); return; }
      window.location.reload();
    } catch { setError("Could not reach SplitSync. Please retry."); }
    finally { setBusy(false); }
  }

  async function logout() {
    setBusy(true); setError("");
    try {
      const response = await fetch("/api/auth/logout", { method: "POST" });
      if (!response.ok) { setError("Could not sign out. Please retry."); return; }
      window.location.reload();
    } catch { setError("Could not reach SplitSync. Please retry."); }
    finally { setBusy(false); }
  }

  if (signedIn) return <><button type="button" className="logout-button" onClick={logout} disabled={busy}>Sign out</button>{error && <p className="form-error" role="alert">{error}</p>}</>;
  return <><div className="account-tabs" role="tablist" aria-label="Account action"><button type="button" role="tab" aria-selected={mode === "signup"} className={mode === "signup" ? "selected" : ""} onClick={() => {setMode("signup");setError("");}}>Create account</button><button type="button" role="tab" aria-selected={mode === "login"} className={mode === "login" ? "selected" : ""} onClick={() => {setMode("login");setError("");}}>Sign in</button></div>
    <form onSubmit={submit}><label>Email<input type="email" name="email" required autoComplete="email" maxLength={254}/></label><label>Password<input type="password" name="password" required minLength={mode === "signup" ? 12 : undefined} maxLength={128} autoComplete={mode === "signup" ? "new-password" : "current-password"}/></label>{error && <div className="form-error" role="alert">{error}</div>}<button className="primary-button" disabled={busy}>{busy ? "Please wait…" : mode === "signup" ? "Create account" : "Sign in"}</button></form>
    <p>Use a unique password with at least 12 characters. If you tried to register while sign-in was broken, try creating your account again. Password reset and email verification are not available yet; do not rely on this account for sole-copy storage. Read our <a href="/privacy" style={{color:"#b9aaff",textDecoration:"underline"}}>privacy note</a>.</p>
  </>;
}
