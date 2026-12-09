# Public site and account service

**Status:** the [public SplitSync site](https://splitsync-lemonspy.devinmarr.chatgpt.site), browser email/password accounts, and 30-day native-client bearer tokens are deployed. The current client does not use these accounts yet. Cloud and shared saves, password reset, and email verification remain deferred.

The public SplitSync site explains the project, game support and playtest status, downloads/updates, privacy, account access, and save recovery. Styling follows original SplitSync branding. The first account method is email/password.

## Service contract

- **Implemented:** `POST /api/auth/signup`, `/login`, `/logout`, and `GET /api/me` for browser accounts. Sessions use secure, HTTP-only, SameSite cookies. Passwords are salted and hashed. Email verification and password reset are pending; the UI discloses this.
- **Implemented:** `POST /api/client/login` accepts email, password, and optional `deviceName`; it returns `{ token, expiresAt, user }` once. `GET /api/client/me` checks `Authorization: Bearer <token>`. `POST /api/client/logout` revokes the token. The client must store it securely, reauthenticate at expiry, and never put it in URLs or logs.
- **Deferred:** email verification, password recovery, client first-run login UI, and friend sharing. Verify email ownership before enabling sensitive account recovery or friend sharing.
- `GET /api/releases` is **not implemented**. The current client reads its compatibility manifest from GitHub. If a site release feed is added later, define one source of truth and verify its signatures and update policy.
- **Disabled prototype:** `/api/client/saves` and `/api/client/saves/{id}` return `503 cloud_saves_not_ready` by default. Upload, revision checks, and local dev flow exist in source, but the production-style local preview stalled during download. Keep `SPLITSYNC_CLOUD_ENABLED` unset until a complete deployed upload/download/restore check passes. Do not use the site as a save backup now.
- **Later:** friend invite/accept/revoke and one shared timeline with compare-and-swap revisions. The user deferred shared saves for this release.
- Account and client endpoints return JSON error codes, including `internal_error` for caught server failures. Email login has a five-failure lockout. Versioned JSON, audit records, and broader abuse protection remain future work. Secrets stay outside the repository.

## Production login verification

On 2026-12-09, the deployed Worker rejected the original 310,000-iteration PBKDF2 request. Site version 3 lowered the count to the Worker-supported 100,000 and added `users.password_iterations` (default 310,000 for preexisting rows). The live users table contained zero rows before the migration. New production smoke accounts were created at 100,000 iterations. The live smoke test passed browser signup/login/session/logout, client login, bearer lookup, logout, revoked-token rejection, JSON invalid-credential errors, and the disabled cloud-save gate. Site version 4 documents that complete smoke path. The production-style **local** Wrangler preview still stalls on a post-logout lookup; the deployed Worker completes that step. Launcher integration remains for Claude to test.

## Pending operational choices

Hosting is the public Sites deployment with D1 accounts and an R2 binding reserved for future save objects. The [privacy note](https://splitsync-lemonspy.devinmarr.chatgpt.site/privacy) discloses current account storage. Select email delivery, retention/quota, account deletion/export, device-token recovery, and how offline client use works before making client login mandatory. A site account is not a save backup until an upload and restore round trip passes.
