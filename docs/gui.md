# SplitSync GUI: design system, rules and architecture

**Status:** plan for the launcher GUI rewrite. Mockups are in [launcher-redesign/](launcher-redesign/) (round 3 is the
target look). Nothing in this file is implemented yet. Each item is marked **[have]** (the backend already does it),
**[new GUI]** (presentation only) or **[needs backend]** (new client logic, site API or game-port work first).

---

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
4. **Library**: auto-detect folders, rescan, game builds. **[needs backend]** scan
5. **Saves & storage**: backup location, keep count, cloud sync (later). **[have]** local
6. **Appearance**: window transparency Auto/Off, reduce motion, accent per game on/off. **[new GUI]** + **[have]** motion
7. **Updates**: channel, check now, What's new history. **[have]**
8. **Help**: save logs for a bug report, support site, about/credits. **[have]**
9. **Package owner**: shown only to the owner account. **[have]**

---

## 5. Architecture: declare once, place anywhere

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
