# SplitSync site

Public site: https://splitsync-lemonspy.devinmarr.chatgpt.site

This is the source for the SplitSync website. It uses Vinext on Cloudflare Workers, D1 for email/password accounts and sessions, and an R2 binding reserved for future save backups. The public pages explain supported co-op ports and their current playtest status. The site does **not** yet receive game saves from the client.

## Local development

Use Node 22.13 or later. Install dependencies with `npm ci`, run `npm run db:generate` after a schema edit, then `npm run build`. For a local D1 preview, apply each pending SQL file once through Wrangler using `dist/server/wrangler.json` and `.wrangler/state`; run `npm start` to serve the built Worker. Never point tests at production accounts or saves.

## Account API available now

- `POST /api/auth/signup` with JSON `{ "email": "…", "password": "…" }` creates an account and secure session cookie.
- `POST /api/auth/login` creates a session; five failed attempts temporarily lock an email for 15 minutes.
- `POST /api/auth/logout` invalidates the current session.
- `GET /api/me` returns the signed-in account or 401.

Browser writes require the same `Origin` as the site. Passwords are salted and PBKDF2-SHA256 hashed; session tokens are stored as SHA-256 hashes. The current site does **not** offer email verification or password reset. Do not use an account as the sole copy of any data. The browser's HTTP-only cookie is not a native-client credential.

## Native-client account API available now

- `POST /api/client/login` accepts `{ "email": "…", "password": "…", "deviceName": "…" }` and returns a 30-day bearer token once. The client must keep it in OS-protected storage and never log it.
- `GET /api/client/me` accepts `Authorization: Bearer <token>` and returns the account.
- `POST /api/client/logout` revokes that token. Re-login is needed when the token expires.

The personal save endpoints under `/api/client/saves` are **disabled** and return `503 cloud_saves_not_ready`. Their source is a prototype; the production-style local preview stalled on download. Do not set `SPLITSYNC_CLOUD_ENABLED=true` or connect the client until upload, download, restore, and interruption tests pass on the deployed Worker. Friend sharing is deferred by request. Run `node scripts/smoke-api.mjs` against local preview to check account/token behavior; `smoke-cloud-api.mjs` is a future gated test.

Site version 3 fixed production sign-in by using 100,000 PBKDF2 iterations and storing the count per account. The live users table had no rows before this migration. Run `SPLITSYNC_TEST_URL=https://splitsync-lemonspy.devinmarr.chatgpt.site node scripts/smoke-live-auth.mjs` to verify browser and native-client login, logout, token revocation, JSON errors, and the disabled cloud-save gate against the deployed Worker. Each run leaves a random test account in D1 until account deletion is implemented; do not use it for real saves.

## Pending service work

Add verified email delivery, password recovery, account deletion/export, abuse controls, tested cloud save upload/restore, shared-save membership and conflict protection, release manifests, and the client integration. Follow [the repo's service contract](../docs/site-and-api.md) and [backlog](../SPLITSYNC_BACKLOG.md). Do not claim cloud backup until a client-to-service restore test passes.

The Sites-hosted source repository is the deployment target. The main game repository includes this source as a reviewable mirror; synchronize changes deliberately to avoid drift.
