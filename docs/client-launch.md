# Client startup and accounts

**Status:** target behavior; the current Sidekick client does not implement this entire flow.

1. Start from the supported Windows, macOS, or Linux launcher. Check local files and show a recoverable error if a dependency or install is damaged.
2. Show the original SplitSync logo, app name, credit, and a loading indicator for at least three seconds. Show real startup/update progress separately; do not fake completion while a download remains.
3. If an update exists, present its size, changes, compatibility, and whether it is required. An optional update can be skipped. See [updates](updates.md).
4. Show a black transition, the LemonSPY logo, and “By LemonSPY” in a Game Boy-inspired reveal; then open the library. Honor reduced-motion settings. A blocker or error must be actionable without waiting for decorative animation.
5. On first use, require email/password signup or sign-in against the SplitSync site. Keep session tokens in OS-protected storage where available. Never log passwords or tokens. The client must explain whether offline mode is available; that policy is pending.
6. Library shows supported games, local install/ROM status, last stable save, playtest status, friends/rooms, and update status. Every displayed game action must have a working path or a clear unavailable state.

The terminal client uses the same startup checks, account session, release manifest, settings, and save services. It may represent animation as concise status text. A GUI-only toggle must not fork the underlying settings format.

**Recovery:** Failed sign-in must leave local saves readable. Repeated startup failure offers retry, previous working version, and log export without leaking secrets. Account deletion and password reset require a defined service flow before release.
