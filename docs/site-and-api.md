# Public site and account service

**Status:** the [public SplitSync site](https://splitsync-lemonspy.devinmarr.chatgpt.site), browser email/password accounts, and 30-day native-client bearer tokens are deployed. The current client does not use these accounts yet. Cloud and shared saves, password reset, and email verification remain deferred.

The public SplitSync site explains the project, game support and playtest status, downloads/updates, privacy, account access, and save recovery. Styling follows original SplitSync branding. The first account method is email/password.

## Service contract

- **Implemented:** `POST /api/auth/signup`, `/login`, `/logout`, and `GET /api/me` for browser accounts. Sessions use secure, HTTP-only, SameSite cookies. Passwords are salted and hashed. Email verification and password reset are pending; the UI discloses this.
- **Implemented:** `POST /api/client/login` accepts email, password, and optional `deviceName`; it returns `{ token, expiresAt, user }` once. `GET /api/client/me` checks `Authorization: Bearer <token>`. `POST /api/client/logout` revokes the token. The client must store it securely, reauthenticate at expiry, and never put it in URLs or logs.
- **Deferred:** email verification, password recovery, client first-run login UI, and friend sharing. Verify email ownership before enabling sensitive account recovery or friend sharing.
- `GET /api/releases` provides signed version, compatibility, required-update, size, checksum, and notes data. A client may cache it but must not treat a cached “compatible” result as authority for a new match.
- **Disabled prototype:** `/api/client/saves` and `/api/client/saves/{id}` return `503 cloud_saves_not_ready` by default. Upload, revision checks, and local dev flow exist in source, but the production-style local preview stalled during download. Keep `SPLITSYNC_CLOUD_ENABLED` unset until a complete deployed upload/download/restore check passes. Do not use the site as a save backup now.
- **Later:** friend invite/accept/revoke and one shared timeline with compare-and-swap revisions. The user deferred shared saves for this release.
- Every endpoint has stable error codes, versioned JSON, rate limiting, audit records for sensitive actions, and explicit migration compatibility. Secrets stay outside the repository.

## Pending operational choices

Hosting is the public Sites deployment with D1 accounts and an R2 binding reserved for future save objects. The [privacy note](https://splitsync-lemonspy.devinmarr.chatgpt.site/privacy) discloses current account storage. Select email delivery, retention/quota, account deletion/export, device-token recovery, and how offline client use works before making client login mandatory. A site account is not a save backup until an upload and restore round trip passes.
