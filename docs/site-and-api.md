# Public site and account service

**Status:** the [public SplitSync site](https://splitsync-lemonspy.devinmarr.chatgpt.site), browser email/password accounts, and 30-day native-client bearer tokens are deployed. The current launcher uses site accounts for sign-in. Browser approval is deployed on the site; launcher integration is tracked in issue #7. Cloud and shared saves, password reset, and email verification remain deferred.

The public SplitSync site explains the project, game support and playtest status, downloads/updates, privacy, account access, and save recovery. Styling follows original SplitSync branding. The first account method is email/password.

## Service contract

- **Implemented:** `POST /api/auth/signup`, `/login`, `/logout`, and `GET /api/me` for browser accounts. Sessions use secure, HTTP-only, SameSite cookies. Passwords are salted and hashed. Email verification and password reset are pending; the UI discloses this.
- **Implemented:** `POST /api/client/signup` accepts `{ email, password, deviceName?, ageConfirmed: true }` and returns 201 `{ token, expiresAt, user }`. Errors: `age_required`, `invalid_signup` (400), `email_registered` (409), `rate_limited` (429). The new launcher UI uses it.
- **Implemented:** `GET /api/client/me` also returns `displayName`, `username`, `avatarUrl` (null until set). `GET /api/client/username-available?u=`, `PATCH /api/client/me` `{ displayName?, username? }` (409 `username_taken`) and `PUT /api/client/me/avatar` (PNG/JPEG/WebP, 2 MB; returns `{ avatarUrl }`) need the bearer token. The new launcher UI uses all four.
- **Implemented:** `POST /api/client/login` accepts email, password, and optional `deviceName`; it returns `{ token, expiresAt, user }` once. `GET /api/client/me` checks `Authorization: Bearer <token>`. `POST /api/client/logout` revokes the token. The client must store it securely, reauthenticate at expiry, and never put it in URLs or logs.
- **Deferred:** email verification, password recovery, browser-approval integration in the launcher (issue #7), and friend sharing. Verify email ownership before enabling sensitive account recovery or friend sharing.
- `GET /api/releases` is live with a signed-push D1 cache and a 10-second response cache. Launcher 0.3.0-preview.8 reads it first and falls back to GitHub; see the Site version 8 note below.
- **Disabled prototype:** `/api/client/saves` and `/api/client/saves/{id}` return `503 cloud_saves_not_ready` by default. Upload, revision checks, and local dev flow exist in source, but the production-style local preview stalled during download. Keep `SPLITSYNC_CLOUD_ENABLED` unset until a complete deployed upload/download/restore check passes. Do not use the site as a save backup now.
- **Later:** friend invite/accept/revoke and one shared timeline with compare-and-swap revisions. The user deferred shared saves for this release.
- Account and client endpoints return JSON error codes, including `internal_error` for caught server failures. Email login has a five-failure lockout. Versioned JSON, audit records, and broader abuse protection remain future work. Secrets stay outside the repository.

## Browser approval for the launcher (site version 5)

The site implements a short-code flow based on [RFC 8628](https://www.rfc-editor.org/rfc/rfc8628.html). The launcher side is assigned to [issue #7](https://github.com/LemonSPY/yoshis-island-coop-online/issues/7); this documentation does not mean the current client opens a browser yet.

1. `POST /api/client/device/start` with optional `{ "deviceName": "SplitSync on Windows" }` returns 201 `{ deviceCode, userCode, verificationUrl, expiresAt, intervalSeconds }`. The request lasts 10 minutes. The launcher keeps `deviceCode` private, displays `userCode`, and opens `verificationUrl` in the system browser. Start may return JSON 429 `rate_limited`.
2. The browser signs up or signs in at `/account`, then shows the matching code and launcher name at `/connect`. The user explicitly approves or denies the request. The browser's same-origin, cookie-authenticated `POST /api/auth/device/decision` accepts `{ userCode, decision: "approve" | "deny" }`.
3. `POST /api/client/device/poll` with `{ deviceCode }` returns 202 `authorization_pending`, 429 `slow_down` with a new `intervalSeconds`, 403 `access_denied`, 400 `expired_token`, or one-time 200 `{ token, expiresAt, user: { id, email } }`. Poll no faster than the returned interval. A successful code cannot be claimed twice.
4. Keep the 30-day token in OS-protected storage. `/api/client/me` and `/api/client/logout` are unchanged. Keep `/api/client/login` for older launchers during migration. Never put the private device code or bearer token in browser URLs or logs. Cloud saves remain disabled.

The deployed `scripts/smoke-device-auth.mjs` test passed start, browser approval, pending/slowdown, token claim and replay rejection, `/me`, logout, denial, and invalid-code handling on 2026-12-09. The hosted Site source is commit `0260367798159553a41a1f73fad90f276bb6847b`. The `site/` folder in this game repository is a historical mirror through site version 4 and is not the deployment source for this change; repository edit permissions currently allow documentation changes only.

## Production login verification

On 2026-12-09, the deployed Worker rejected the original 310,000-iteration PBKDF2 request. Site version 3 lowered the count to the Worker-supported 100,000 and added `users.password_iterations` (default 310,000 for preexisting rows). The live users table contained zero rows before the migration. New production smoke accounts were created at 100,000 iterations. The live smoke test passed browser signup/login/session/logout, client login, bearer lookup, logout, revoked-token rejection, JSON invalid-credential errors, and the disabled cloud-save gate. Site version 4 documents that complete smoke path. The production-style **local** Wrangler preview still stalls on a post-logout lookup; the deployed Worker completes that step. Launcher browser-approval integration remains for Claude to test.

## Pending operational choices

Hosting is the public Sites deployment with D1 accounts and an R2 binding reserved for future save objects. The [privacy note](https://splitsync-lemonspy.devinmarr.chatgpt.site/privacy) discloses current account storage. Select email delivery, retention/quota, account deletion/export, and device-token recovery before calling the account service stable. The current launcher permits offline play for up to 30 days after sign-in. A site account is not a save backup until an upload and restore round trip passes.

## Encrypted expansion delivery (site version 6)

The public [expansion repository](https://github.com/devinmarrazzo-dot/cybersecurityctf) holds `catalog.json`, encrypted objects named by the ciphertext SHA-256, a Node packer, and a package verification test. The catalog is currently empty. The supplied `expansion.sfc` is the unchanged Yoshi's Island ROM, not a mod; do not publish it. A modified file or BPS patch is needed for a real Yoshi package.

The site reads the repository catalog. `GET /api/client/expansions?gameId=yoshis-island` returns `{schemaVersion:1,packages:[...]}` with validated IDs, version, relative target, install kind (`copy` or `bps-patch`), optional clean-ROM `baseSha256`, launch kind (`managed` or `standalone`), sizes, encrypted and plaintext SHA-256 hashes, AES-GCM nonce/tag, and a GitHub object download URL. Cache lifetime is 60 seconds. The site does not proxy binary downloads.

`POST /api/client/expansions/key` requires a bearer token and `{cipherSha256}`. It returns `{cipherSha256,algorithm:"AES-256-GCM",keyHex}` only if the package is in the live catalog and a matching key has been provisioned in the site's private `expansion_keys` D1 table. Missing keys return `503 key_unavailable`; no key is committed to the public repository. Any signed-in user can access a published key, so this is controlled delivery and integrity, not DRM.

Launcher work is assigned to [issue #11](https://github.com/LemonSPY/yoshis-island-coop-online/issues/11). The client must verify the encrypted hash and size, authenticate AES-GCM, verify the plaintext hash and size, enforce path containment, and install atomically with rollback. BPS patches apply to a player's own ROM only after verifying its base hash. GUI and terminal flows need the same package options. No client source was changed by the site work.

Site version 6 was deployed on 2026-12-09 from source commit `ae36cd41924bc71924a454622a16a45849b9eea2`. Local checks passed catalog 200, unauthenticated key 401, signed-in unknown package 404, type checking, and build. The live site returned an empty catalog with 200 and unauthenticated key 401; the live D1 database contains `expansion_keys`. No package install is possible until a real patch or mod and its key are published.

## Encrypted packages in the launcher (client 0.3.0-preview.7)

The launcher reads the package config directly from the package repository (`catalog.json` on `HEAD`, refreshed every minute and cached for offline launches). It only asks the site for keys. The full field reference is in the package repository [README](https://github.com/devinmarrazzo-dot/cybersecurityctf#catalogjson-reference). Schema 1 adds these optional fields: `name`, `description`, `required`, `audience` (`everyone`/`owner`), `enabled`, `minLauncher`, `installKind: "zip"`, `installRoot` (`expansions`/`game`), `stripRoot`, `overwrite` (`replace`/`keep`) and a GitHub-only `url`. Catalog game ids are `yoshis-island` and `super-mario-world`.

The client verifies the download size and SHA-256 before asking `POST /api/client/expansions/key`. It authenticates AES-256-GCM, verifies the plaintext SHA-256, then installs all or nothing (staged, rolled back on failure, overwritten files backed up and restored on remove). Packages may not write into saves, userdata, `rom.cfg` or settings files. Required packages install before Play/host/join. A 503 `key_unavailable` shows "isn't ready yet".

The owner-only encrypter (Settings → Package owner, terminal `mod-pack`) writes the object and catalog entry into a local clone of the package repository. It keeps keys in the git-ignored `keys.local.json`. It then calls `POST /api/client/expansions/keys` with bearer auth and `{cipherSha256, keyHex}`. That endpoint is live in Site version 7, but owner upload is blocked until the site owner email is configured and the production flow is verified. Until then, keys stay local and the client says so. The client shows the encrypter only to the owner's account id; the site must enforce ownership itself.

## Site version 7: downloads and release feed

Site source commit `29cc87b190055b985e9f6be6b26d016baf388ae7` is live at https://splitsync-lemonspy.devinmarr.chatgpt.site. `GET /api/releases` returns the main branch's `sidekick/compatibility.json` bytes with `Content-Type: application/json` and `Cache-Control: public, max-age=15`. The live body matched the current GitHub raw body. A post-push 30-second freshness check remains for Claude on the next release; [client issue #14](https://github.com/LemonSPY/yoshis-island-coop-online/issues/14) covers the launcher switch and fallback.

The site accepts schema 1 package fields added in launcher 0.3.0-preview.7, including zip installs and optional metadata. It skips malformed entries. Anonymous and non-owner catalog requests hide `audience: owner` packages; disabled packages are hidden from all catalog results and cannot receive keys. The live anonymous Yoshi catalog returns 200 with an empty list because its only package is owner-only. `POST /api/client/expansions/keys` is deployed with bearer authentication, owner-only authorization, idempotent same-key uploads, and 409 on a conflicting key. The owner's email must be configured in `SPLITSYNC_OWNER_EMAIL` before this route can accept uploads; no email or key is hardcoded in source. The owner-only package and key flow passed the local Worker smoke test. Production owner-upload verification remains pending configuration and a real owner session. [Issue #12](https://github.com/LemonSPY/yoshis-island-coop-online/issues/12) tracks that completion.

The site uses the new launcher mark from `sidekick/art/splitsync-mark.svg` for header and favicon, and has a Game downloads help section. Sanitized launcher screenshots from [issue #13](https://github.com/LemonSPY/yoshis-island-coop-online/issues/13) are live on the site. The main game repository remains documentation-only for site work.

## Site version 8: push-driven release feed and current launcher screens

The public Site version 8 was deployed from source commit `c750433b380248d0521025ad722f46e7cc10d21f` on 2026-12-09. It adds a signed GitHub push webhook at `POST /api/hooks/github` for main-branch updates. The hook verifies `X-Hub-Signature-256`, confirms the pushed SHA is still main, fetches `sidekick/compatibility.json` by immutable commit SHA, and stores the exact bytes in D1. `GET /api/releases` serves that cached body with `Cache-Control: public, max-age=10` and `X-SplitSync-Source-Commit`. If the cache is empty, it falls back to the GitHub raw main URL. The webhook secret is held in the Site's production environment and GitHub hook settings, not in source. Local signed-hook tests passed invalid-signature rejection, current-commit verification, and byte equality. The documentation commit `911d816573b2a109449cf50321e5b9c34dc15dff` triggered the production push hook; GitHub reported HTTP 200 and `/api/releases` showed that exact commit with byte-for-byte matching manifest content. A future launcher-version push can measure the full update notice latency.

The home page now shows the launcher library, browser sign-in, Game setup, and startup screenshots provided under `docs/screenshots`. The account page describes browser approval as the primary launcher sign-in path and direct email/password as an alternative. `/connect` already shows the code and requesting launcher name. The site has preview.8 release notes. These are site text and image changes; no client source was modified.

## Site version 9: release notes from the manifest

Site source commit `69f78005087fb0653879293ff0edb80d882487e7` is live. The home page reads the same `launcher.releases[].summary` values from the D1 copy of `sidekick/compatibility.json` that `/api/releases` serves, showing the three latest notes. This avoids separate site text that drifts from the launcher's What's new panel. The page currently shows preview.9 and the exact preview.9 summary. The gallery includes `docs/screenshots/whats-new.png` alongside the library, sign-in, Game setup and startup images.

The site account page now describes browser approval as the primary launcher sign-in method and direct email/password as the alternative. `/connect` displays the code and requesting launcher name for comparison. The deployed home and account pages returned 200 with the expected copy and image path. The Site's recent Worker logs did not show a failed browser sign-in; an actual two-device first sign-in remains a player/client test.

## Site version 10: reliable signed release webhook

Site source commit `dcab32cd50928e90986c425c3760507cf6d7ff24` removes the webhook's GitHub REST ref lookup, which failed on a later valid push with HTTP 503. The signed push provides repository, branch, before/after SHAs, and commit timestamp. The hook fetches the manifest by the immutable after SHA and uses the before/after chain and timestamp to keep delayed older deliveries from replacing a newer release. The local Worker test passed valid and invalid signatures, exact manifest bytes, and stale delivery rejection. A production push delivery is required to confirm this change end to end.
