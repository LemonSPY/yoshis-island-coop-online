# SplitSync GUI: design system, rules and architecture

**Status:** plan for the launcher GUI rewrite. Mockups are in [launcher-redesign/](launcher-redesign/) (round 3 is the
target look). Nothing in this file is implemented yet. Each item is marked **[have]** (the backend already does it),
**[new GUI]** (presentation only) or **[needs backend]** (new client logic, site API or game-port work first).

---

## 0. Build brief (round 4, 2026-12-10): this section wins where the rest differs

### Decisions
- **Full redesign.** Nothing from the old Qt GUI or old splash is reused visually. `gui.py` and `splash.py` stay
  only until the new UI reaches parity (section 7), then they are deleted.
- **Web UI in a Qt WebEngine view** inside the existing Python app (section 5 note). Installers and the updater stay.
- **New intro** (replaces the old splash): the mark draws itself as two strokes (mint, then coral) that meet and
  "sync" with a soft pulse, the wordmark slides in, and a thin progress line shows real startup work. Under 1.6 s when
  ready, skippable, with a reduce-motion version. No LemonSPY card here (credits live in Settings → Help → About).
- **Small files, built to edit cheaply.** One component or page per file, about 150 lines max. No mega-files. A
  change to one button touches one file.

### The flow (in order)
1. **Intro** → checks the stored token.
2. **Sign in / Create account**, in the client, Discord-style:
   - *Welcome back*: email, password, *Forgot password?*, **Log in**, "Need an account? **Create one**". The right
     side shows *Sign in with your browser*: a code + button (existing device flow, the QR-equivalent). **[have]**
     login + browser approval.
   - *Create an account*: email, password (12+ chars, strength meter), "I'm 13 or older" checkbox, terms/privacy
     link, **Continue**. **[have]** `POST /api/client/signup` (the site has no terms page, so none is linked).
3. **Set up your profile** (fun, skippable, 3 short steps with progress dots):
   - **Pick a display name** (live preview on a friend-card) and a **unique @username** (live availability check).
   - **Avatar**: upload + crop, or pick one of our original generated avatars (color + shape, with the SplitSync mark motif).
   - **Your games folder**: pick folders and *Scan now* (shows found games popping in) → *Finish*.
   - **[have]** name, username check and avatar are saved to the account. Own pictures are cropped to a square from
     the middle by the site; there is no crop control. The picture is cached so it shows offline.
   - **[have]** the scan itself (`library.scan`, terminal `scan` / `scan-add` / `scan-forget`): SNES files in chosen
     folders, matched by SHA-256, local only. Zipped games are not read. **[have]** in My Games: *Scan my folders*, *Add all*, and *Review* (add one at a
     time, add or remove folders; also under Settings → Library). **[have]** the profile setup step:
     add a folder, scan again, found games with *Add* / *Add all*.
4. **Home** → **My Games** → game page → Host / Solo / Join (sections 3–4).
5. Friends: list, requests, presence, and **send a file** (peer to peer, existing). Transfers live there too.

### Sidebar (final)
Home · My Games · Friends · **Library** (was "Saves"; tabs: *Saves*, *Files*). The file manager **[have]** is
`Library → Files`. Incoming/outgoing transfers are on `Friends → Transfers` **[have]**.

### Code layout (web)
```
sidekick/ui/                      # web project (Vite + TypeScript + Svelte, no CSS framework)
  index.html                      # tiny shell only
  src/main.ts                     # boot: theme, bridge, router
  src/bridge/{api.ts,desktop.ts,demo.ts,events.ts}   # the ONLY way UI talks to Python
  src/registry/{actions.ts,settings.ts,slots.ts,pages.ts}  # declare once, place anywhere
  src/theme/{tokens.css,themes/*.json}                # all colors/sizes/radii/motion as variables
  src/motion/{presets.ts,*.ts}                        # named animations (section 6)
  src/kit/<Component>.svelte      # Button, IconButton, Cover, Sheet, Row, Field, Toggle, Slider, Avatar,
                                  # Toast, Skeleton, Tabs, Chip, Badge, ProgressLine, Icon
  src/icons/*.svg                 # one icon per file, 24px grid, stroke 1.8, currentColor
  src/screens/intro/  auth/  setup/  home/  games/  game/  friends/  library/
  src/sheets/host/  join/  controls/  settings/  profile/  send-file/
  src/demo/fixtures/*.json        # fake friends/games/rooms for the site demo (original art only)
sidekick/source/bridge.py         # QWebChannel object: call(command, args) → result, emits events
sidekick/source/webui.py          # window: frameless, translucent, OS blur, loads built ui/dist
```
- Python serves the built `ui/dist` (bundled in installers). In development, `npm run dev` + `--ui-dev-url` gives hot reload.
- `bridge.py` maps calls to the existing `Terminal` commands (`play`, `host`, `join`, `delay`, `bind`, `device`,
  `rooms`, `games`, `use`, `game-path`, `rom`, `backup(s)`, `restore`, `mods`, `mod-install`, `files`, `file-*`,
  `file-send`, `transfers`, `file-accept/decline/cancel/clear`, `friends`, `friend-add/email/remove/join`,
  `login`, `sign-in`, `logout`, `account`, `update`, `whats-new`, `send-logs`, `settings`, `motion`, `volume`, `mute`)
  and adds structured JSON results + events. **No backend logic moves into the UI.**

### Tagging what isn't built yet
- Every planned feature is still **declared and placed** in the registry with `status: 'planned'` and
  `needs: '<backlog-id>'`. Planned items render as "Coming soon" (or stay hidden with `hidden: true`) and show in
  the demo with fixtures. Remove the flag when the backend lands. No UI rewrite is needed.
- In code: `// TODO(<backlog-id>): ...` only. The ids match `SPLITSYNC_BACKLOG.md` → *GUI-blocked backend items*:
  `client-signup`, `profile`, `rom-scan`, `metadata`, `presence`, `friend-accounts`, `invites`, `room-settings-sync`,
  `host-handoff`, `shared-saves`, `ingame-menu`, `public-rooms`, `couch-seat`.

## 1. Goals in one breath

- One clean, translucent, animated launcher that is **game first**: find a game, click it, host or play solo.
- **Friends are first-class.** Co-op, invites and save sharing all start from a friend.
- **Changing the GUI is cheap.** Adding a button, moving it to another menu or showing it in three places is one
  line. Adding a setting is one line, and it appears in the GUI and the terminal.
- **One flow, enforced by rules** (section 3), so new features don't make the app cluttered again.

---

## 2. Does the backend need to change?

**Mostly no.** Today `gui.py` already drives everything through the shared `Terminal` controller (`main.py`) with
`run('command', args)`, and `library.py`, `saves.py`, `updater.py`, `account.py`, `expansions.py` and `session.py`
hold the logic. The rewrite replaces **only the presentation layer** (`gui.py`, about 2,800 lines, becomes the `ui/`
package below). Game ports are untouched.

Small backend additions, in order of need:

| Change | Why | Size |
| --- | --- | --- |
| Controller emits **events** (`game_changed`, `room_updated`, `update_available`, `save_changed`, `progress`) instead of the GUI parsing printed text | Widgets bind to state, so a feature can show in many places without wiring | Small |
| Shared **settings registry** in core (`settings_schema.py`) | One declaration feeds GUI rows *and* terminal commands (AGENTS.md: GUI and terminal stay consistent) | Small |
| `library.scan(folders)` **auto-detect**: hash-match files in chosen folders against known game fingerprints, locally only | My Games "Found N new games" | Medium |
| Friends, presence and invites | Friends page, dock and one-tap invite | **[needs backend]** site API + client |
| Room host settings broadcast + host hand-off | Lobby rules visible to all | **[needs backend]** lobby protocol |
| Cloud/shared saves with revisions | Saves page, sync toggle | **[needs backend]**, already deferred in `site-and-api.md` |

Anything marked **[needs backend]** ships in the GUI as a hidden or "Coming soon" placement until the backend passes its end-to-end check.

---

## 3. The rule set (the flow we stick to)

### Navigation
1. **Four places in the sidebar, never more:** Home, My Games, Friends, Saves. Settings is the gear by your name.
   A new feature joins one of these. It never gets a fifth tab.
2. **Everything secondary opens in the right-hand sheet** (Host, Join, Controls, Game options, Settings, Friend
   profile). Never a popup window, drawer or modal of a different style. The only exception is centered dialogs for
   *blocking* decisions (required update, destructive confirm).
3. **Back always works:** Esc / B / mouse back closes the sheet, then goes back a page. Max depth: page → sheet → sub-sheet.
4. **Every screen is usable with a controller:** sidebar ↔ content ↔ sheet are focus zones. LB/RB switch tabs, and
   Y opens search.

### Buttons
5. **One primary (mint) button per view,** always the first in the row. Its label is a verb plus an object ("Host co-op",
   "Add both", "Start when Jordan joins").
6. **Placement is fixed:** primary actions sit bottom-left of a hero or at the bottom of a sheet. Secondary actions
   are glass buttons next to the primary. Rare actions are text links at the far right ("Controls · Saves · Mods · ⋯").
7. **Max three buttons in a row.** Anything else goes in ⋯ (the overflow menu, built from the same registry).
8. **Coral only for leave/remove/conflict, amber only for "changed / waiting".** Never used for decoration.

### Content
9. **Art is the card.** No bordered boxes around content. Groups are separated by a heading and space, and lists by
   a hairline.
10. **Say what's next, not what's wrong:** a disabled action explains itself ("Jordan needs build 0.3.1"). Honest
    labels: *Experimental*, *In testing*, *Coming soon*.
11. **Settings you set once live in Settings.** Things that change *who you play with* or *whether you can start* are
    up front. Things that change *how it feels for you* are one click away (Controls, audio).

### Where does a new thing go? (decision tree)
- Does it start or join play? → **game page primary row** + **game card hover** + **command palette**.
- Is it about a person? → **Friends page** + **friend row ⋯** + (if invite-like) **Host sheet**.
- Is it about progress/data? → **Saves page** + **game page "Saves" link**.
- Is it a preference? → **Settings → the matching category** (section 5).
- Is it news/content? → **Home** row.
- Otherwise → it probably belongs in ⋯ or doesn't need UI.

---

## 4. Screens and every feature on them

### Window
- Frameless, translucent acrylic window, rounded corners, custom min/max/close. **[new GUI]**
- Background is the blurred desktop (OS-native), with an opaque fallback. **[new GUI]**
- Startup splash and LemonSPY card, reduce-motion aware. **[have]** restyled.
- Toasts bottom-right (invites, update ready, save synced), actionable, controller-dismissable. **[new GUI]**
- Command palette (Ctrl K / Y): search games, friends, rooms and every registered action. **[new GUI]**

### Sidebar (always visible, collapses to icons under 1280 px)
- Logo, then Home / My Games / Friends (online count) / Saves (conflict badge).
- *Online now*: up to 5 friends with presence. Click opens their profile sheet with Join/Invite. **[needs backend]**
- Footer: avatar, name, friend code (click to copy), gear → Settings sheet.
- Update pill above the footer when an update is staged (idle-only, never interrupts play). **[have]** logic.

### Home
- Tabs: Featured · New co-op · Coming soon.
- Hero carousel: featured co-op conversion → *Add to My Games* / *What changed for co-op*.
- Rows: *Recently added co-op* (status per game), *Your friends are playing*, *Supported systems*, *What's new* (release notes). **[have]** notes.
- Data: the catalog comes from the compatibility manifest plus the site. Nothing is downloaded until the player adds their own copy.

### My Games
- Title, search, **+ Add game**, filter chips (All, Co-op ready, Solo only, Needs setup) and sort.
- *Found N new games* strip: *Add all* / *Review*. **[needs backend]** auto-detect.
- Cover grid: badge (NEW, CO-OP IN TESTING), title, last played, mode tag. Hover/focus shows **Host** and **Solo**.
- Needs-setup cards say the next step ("Pick the game file") and open the setup sheet. **[have]** setup and ROM verify.
- Custom cover/background per game. **[have]** (Game setup → Look).

### Game page (click a title)
- Full art fading into the glass, mode tag, title (animated reveal), three facts (save, build, controller).
- Primary row: **Host co-op**, **Play solo**, **Join a friend**. **[have]** play/host/join commands.
- Links: Controls · Saves · Mods · ⋯ (Game setup, Backups, Open folder, Remove).
- Version gate: if the build or launcher is incompatible, the primary row is replaced by the reason + *Update*. **[have]** compatibility manifest.

### Host sheet
- Room opens immediately. Slots: you (P1, host) + open seat(s), couch player optional.
- *Invite · one tap*: friends sorted by shares-this-save → online → away → offline (offline friends get a notification). **[needs backend]**
- Room options: Save, Who can join, Sync save after playing. *More room options* (collapsed): input delay **[have]**,
  who can pause, drop handling, spectators, host hand-off. **[needs backend]** for broadcast.
- Bottom: **Start** (labelled with what it waits for) + *Copy link*. Changes by the host clear Ready and post one line.

### Join sheet
- Invites to you, friends hosting, *Join by name/link* **[have]**, and public rooms (optional, later).
- Incompatible rooms stay visible but show why and offer *Update*. Chat in the lobby still works.

### Friends
- Add by code / invite link, requests (accept/decline), list by presence, profile sheet (shared saves, games in
  common, Invite/Join, Remove/Block in ⋯). **[needs backend]**

### Saves
- Groups: *Shared with friends* and *Only you*. Detail shows the revision timeline with *Restore*.
- Conflict card: both versions side by side, the player picks, and the other is kept as a backup. **[needs backend]**
- Local backups, restore and corruption checks. **[have]** (`saves.py`), surfaced here.

### Controls sheet (also reachable in-game)
- Per game, per seat, per device. Live controller diagram, binding table (primary/alt), listen state, conflict
  warning with a fix, reset. **[have]** keyboard mapping + device choice; diagram/conflicts **[new GUI]**.

### Settings sheet (categories, in this order)
1. **Account**: email, sign out, browser sign-in, export/delete link, privacy. **[have]**
2. **Controls**: default device, global shortcuts (overlay, palette). **[have]** partly
3. **Online**: preferred input delay, region (later). **[have]** delay
4. **Library**: auto-detect folders, rescan, game builds. **[have]** folders and rescan
5. **Saves & storage**: backup location, keep count, cloud sync (later). **[have]** local
6. **Appearance**: window transparency Auto/Off, reduce motion, accent per game on/off. **[new GUI]** + **[have]** motion
7. **Updates**: channel, check now, What's new history. **[have]**
8. **Help**: save logs for a bug report, support site, about/credits. **[have]**
9. **Package owner**: shown only to the owner account. **[have]**

---

## 5. Architecture: declare once, place anywhere

> **Decision (2026-12-10): the UI is web-based**, rendered in a Qt WebEngine view inside the existing Python app.
> The Python backend, installers and self-updater stay. The UI talks to Python only through one bridge
> interface (`api.*` calls + events). That interface has two implementations: **desktop** (the real backend) and
> **demo** (mock data) for a live demo on the site. Themes are token files (CSS variables). The registry below is
> written in TypeScript with the same names. The Python layout shown is the original plan and is kept as the
> folder map: `ui/` becomes a web project (`ui/src/{kit,pages,sheets,registry,theme,motion}`), and Python keeps
> `bridge.py`.

```
sidekick/source/
  ui/
    app.py          # window, sidebar, page host, sheet host, palette, toasts
    theme.py        # design tokens → generated QSS (colors, radius, spacing, type, motion)
    motion.py       # named animations; respects Reduce motion
    state.py        # observable store fed by controller events
    registry.py     # Action, Setting, Page, place()  ← the "one line" API
    actions.py      # every user action declared + placed (the menu map lives here)
    settings.py     # every setting declared (shared schema from core)
    kit/            # Button, Cover, Sheet, Row, Chip, Toggle, Slider, Avatar, Toast, Skeleton, Icon
    pages/          # home.py, games.py, game.py, friends.py, saves.py (layout only, render slots)
    sheets/         # host.py, join.py, controls.py, settings.py, setup.py, profile.py
    icons/          # one SVG per icon, 24 px grid, 1.8 stroke, currentColor
```

### Actions (buttons/menu items everywhere)
```python
# ui/actions.py: the whole menu map is readable in one file
action('host',  'Host co-op', icon='play', primary=True, run=lambda g: host_sheet(g),
       enabled=can_host, reason=why_cannot_host)
action('solo',  'Play solo',  icon='user', run=lambda g: ctl('play', g, solo=True))
action('setup', 'Game setup', icon='wrench', run=lambda g: setup_sheet(g))

place('host',  'game.primary', 'game.card.hover', 'palette')        # ← one line, three places
place('solo',  'game.primary', 'game.card.hover', 'palette')
place('setup', 'game.more', 'game.card.needs_setup')
```
- A **slot** is a named spot a page renders (`game.primary`, `game.links`, `game.more`, `game.card.hover`,
  `home.rows`, `friend.row`, `friend.more`, `host.options`, `sidebar.footer`, `palette`, `ingame.menu`).
- Moving a button = editing its `place(...)` line. Removing it from a menu = deleting a slot name.
- `enabled`/`reason` are evaluated from `state`, so a disabled button explains itself everywhere automatically.
- Slots enforce the rules: `*.primary` accepts one primary and caps at 3, and the overflow goes to `*.more`.

### Settings (GUI + terminal from one line)
```python
setting('delay_frames', 'Preferred input delay', 'online', slider(0, 15), default=8,
        hint='8 is recommended. The lobby may negotiate a different delay.')
setting('transparency', 'Window transparency', 'appearance', choice('auto', 'off'), default='auto')
```
- The Settings sheet builds its category pages from this. The terminal gets `set <key> <value>` and lists the same keys.
- `scope='game'` makes a per-game setting that also shows in that game's ⋯ → Game options.

### Pages and rows
```python
page('home', 'Home', icon='home', nav=1, tabs=['Featured', 'New co-op', 'Coming soon'])
row('home.rows', 'Recently added co-op', source=catalog.recent_coop, card='cover.wide', see_all='catalog')
```
Adding a Home row or a whole page is one line plus a data source. Pages never construct buttons directly; they render slots.

### State and events
- The controller publishes events → `state` updates → bound widgets refresh. No widget reaches into another widget.
- Long work (download, verify, scan) runs off the UI thread and reports `progress` events to toasts or bars.

### Theme tokens
- Colors: `glass.tint`, `glass.sidebar`, `glass.sheet`, `text`, `muted`, `faint`, `mint` (go), `coral` (leave/conflict),
  `amber` (changed/waiting), `line`. Radius 12/14/22. Spacing 4-pt scale. Type: one family, 4 sizes.
- Per-game accent is optional and only tints focus rings and selection, never the primary button.

---

## 5b. Game art and metadata: every game gets real covers, ratings and a system badge

**Current state:** there is no real game art yet. Mockups use the original `island-gateway.png` as a stand-in.

### What each game shows, and where it is used

| Field | Used on | Shape |
| --- | --- | --- |
| `cover` (box art, portrait) | My Games grid, search, palette | 3:4 |
| `hero` (wide background art) | Game page, Home hero | 16:9, fades into glass |
| `logo` (transparent title logo) | Game page title (falls back to text) | wide PNG |
| `icon` | sidebar *Online now*, toasts, taskbar | square |
| `screenshots` | game page ⋯ → About | 4:3 / 16:9 |
| `rating` (critic/community score) + `age_rating` (ESRB/PEGI) | game page facts, card hover | text |
| `system` badge (console/platform) | every card corner, filters, game page | small glyph + name |
| `title`, `year`, `developer`, `genre`, `players`, `region` | game page, filters, sort | text |

### Where it comes from (fetched on the player's PC, never shipped)

1. **Identify the game exactly:** hash the player's file (CRC32/SHA-1) and match it against No-Intro/Redump DAT
   data. The result is the canonical title and region, with no guessing from file names. Unmatched files ask the
   player to pick the title.
2. **Ask providers in priority order, field by field.** First good result wins, and every result is cached:
   - **libretro-thumbnails**: box art, title screen and snaps by canonical name. Free, no key.
   - **SteamGridDB**: covers, heroes, logos and icons in exactly the shapes above. API key.
   - **IGDB**: ratings, age ratings, year, genres, developer, cover fallback. Key held by the **site as a proxy**,
     so no secret ships in the client (a `for-web` request).
   - **ScreenScraper**: retro-specific media and metadata. The player's own account (optional).
   - **TheGamesDB**: fallback metadata and box art. API key via the site proxy.
3. **The player's choice always wins:** custom cover/background (Game setup → Look, **[have]**) overrides any provider.
4. **Never blank:** if every provider misses, generate a cover (title + system badge on a tinted glass gradient).

### Storage and code
- Cache: `<data>/metadata/<game-id>/` → `cover.webp`, `hero.webp`, `logo.png`, `icon.png`, `meta.json`
  (each field records `source`, `source_id`, `fetched_at`). Refreshed at most weekly, and it works offline from cache.
- `metadata/providers/*.py`: one file per source with the same interface: `match(game) → id`,
  `fetch(id, fields) → {field: value}`. `metadata/systems.json`: one entry per emulated system (see the rule below).
- The UI only reads `game.art.cover` etc. from state. It never knows which provider supplied it.

### Rights and safety (AGENTS.md)
- Box art, logos and ratings are third-party content. They are **downloaded at runtime to the player's PC for
  their own library only**. Never commit them, bundle them in installers, upload them to our site, or use them in
  the site demo (the demo uses original placeholder art).
- System badges are **our own drawn glyphs + system name** by default. Official console logos are fetched at runtime
  like other art, only if a provider supplies them, and are never bundled.
- Respect each provider's terms, rate limits and attribution (credits listed under Settings → Help → About).

### Rule: adding an emulator or system
A new system is not done until its `systems.json` entry has:
- an `id`, display name, manufacturer, year, and our badge glyph
- a DAT source for hash identification
- the platform id for **every** provider that knows it, so covers/heroes/logos/ratings resolve
- at least one provider for `cover`, `hero` and `rating`. **If the existing providers don't cover the system,
  add a new provider in the same change.**
- a test with one known game hash that resolves to a title and a non-generated cover (disposable data, no ROM in
  the repository: the test uses the hash only)

## 6. Motion (fast, purposeful, always skippable)

Named presets in `motion.py`. Each one checks **Reduce motion** (which swaps it for a short fade or nothing).

| Name | Where | Feel |
| --- | --- | --- |
| `page_in` | switching sidebar pages | content fades + rises 8 px, 180 ms, ease-out |
| `stagger` | cover grids, Home rows | cards cascade 30 ms apart, max 8 |
| `sheet_in/out` | every sheet | slides from right 240 ms, backdrop dims, spring settle |
| `press` | every button | scale 0.97 on press, back on release, 90 ms |
| `hover_lift` | covers | lift 4 px, mint focus ring, Host/Solo slide up |
| `title_reveal` | game page title | letters fade in left→right, 400 ms (callback to the splash) |
| `art_parallax` | game page / hero | art drifts slowly with the mouse, ±6 px |
| `skeleton` | loading lists/covers | glass shimmer sweep instead of spinners |
| `progress` | downloads/updates | smooth bar + MB counter ticking |
| `toast` | notifications | slide up + fade, auto-hide 5 s, hover to keep |
| `pulse` | live presence, "waiting for Jordan" | soft 2 s glow on the dot/button |
| `icon_morph` | play ▸ → spinner → ✓ | the icon changes in place on start/ready |
| `success` | invited / synced / added | quick check draw + tiny mint burst |

Rules: under 300 ms for UI response, never block input, never animate during gameplay, and one hero animation per screen.

---

## 7. Migration plan (nothing breaks along the way)

1. **Foundation:** `ui/` package, theme, motion, registry, kit. The old `gui.py` still ships. A hidden flag
   `--new-ui` opens the new shell. Terminal and saves are untouched.
2. **Parity:** rebuild every current feature on the new shell using **[have]** backends: sign-in, library, game
   setup, play/host/join, delay, keyboard mapping, backups, updates, What's new, logs, owner tools. Tick off each
   current `gui.py` panel against this spec. `--gui --smoke-test` must pass on the new UI.
3. **Switch:** the new UI becomes the default, and `--old-ui` stays for one release, then is removed.
4. **Grow:** auto-detect → friends/invites → host settings broadcast → shared saves, each behind its backend's
   end-to-end check, each added by declaring actions/settings and placing them.
5. Each player-visible step ships with release notes and a `for-web` issue carrying new screenshots (AGENTS.md).

**Acceptance for every new feature:** declared in `actions.py`/`settings.py`, placed by the decision tree (section 3),
appears in the palette, works with a controller, has a Reduce-motion path, and its terminal equivalent exists if
it's a setting or command.
