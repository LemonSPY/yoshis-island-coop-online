# Site concepts

Design concepts for the SplitSync public site, not the live site. The web agent owns the hosted site.

- `1-home.png`: landing page (library, friends and lobbies, sync across PCs, four-step setup, download)
- `2-friends-lobbies.png`: friend code, friends list and requests, open lobbies, your room with ready and compatibility checks
- `3-coop-conversions-sync.png`: how a conversion works, the conversion catalog with status labels, devices and the shared-save timeline

The art is original. It uses the SplitSync mark, its mint/coral palette and `sidekick/art/island-gateway.png`. Game names and catalog entries are placeholders. Friends, cloud sync and shared saves are not built yet (see `docs/site-and-api.md`), and the launcher window in the home hero is a stand-in for the upcoming glass redesign, not the current UI.

To regenerate, run `node source/shoot.js <output-dir>` from this folder. It needs Playwright and `mark.svg` and `art.png`, both included in `source/`.
