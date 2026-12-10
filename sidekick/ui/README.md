# SplitSync web UI

The launcher's window UI (see [docs/gui.md](../../docs/gui.md) §0 and §5). Vite + TypeScript + Svelte 5, no CSS framework,
shown in a Qt WebEngine window by `sidekick/source/webui.py` (`python sidekick/source/app.py --new-ui`).

```
npm install
npm run dev        # browser preview with fixtures (?demo); add ?page=games&game=island&sheet=host to jump
npm run build      # writes dist/, which the Python window serves (bundled in installers)
npm run check      # svelte-check with TypeScript
node scripts/screenshots.cjs http://localhost:4173   # screenshots of every screen (after npm run preview)
```

## Where things go

| To change | Edit |
| --- | --- |
| A button, where it shows | `src/registry/declarations/actions.ts` (declare once, then `place()` lines) |
| A setting | `src/registry/declarations/settings.ts` (the terminal uses the same command) |
| A page / sidebar item | `src/registry/declarations/pages.ts` and `src/screens/index.ts` |
| A sheet | `src/sheets/<name>/` and `src/sheets/index.ts` |
| Colours, radii, motion | `src/theme/tokens.css` and `src/theme/themes/default.json` |
| Icons | `src/icons/<name>.svg` (24 px grid, stroke 1.8, currentColor) |
| What the backend does | `sidekick/source/bridge.py` (maps UI calls to Terminal commands; no backend logic here) |

A planned feature is declared with `status: 'planned'` and `needs: '<id>'` (ids in SPLITSYNC_BACKLOG.md). It shows
"Coming soon" until the backend lands; remove the flag then.

## Rules the code keeps

- One primary (mint) action per slot, at most three inline, the rest in ⋯ (`src/registry/slots.ts`).
- The UI never talks to Python except through `src/bridge/api.ts`. Demo mode serves `src/demo/fixtures/` (original placeholder data only).
- Cover art is never bundled. Until the metadata providers exist, covers are generated gradients.
