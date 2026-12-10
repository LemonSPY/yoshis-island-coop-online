# Launcher redesign concept: translucent window, game first

**Status:** design proposal, round 3 (round 2 layout on a translucent window). Nothing here is implemented. Friends, invites, presence, shared saves and
auto-detect need the site/API work in [site-and-api.md](../site-and-api.md) and the save contract in
[saves.md](../saves.md) first. Game names are placeholders and all art is the original `island-gateway.png`.

Mockups show the window over an abstract desktop wallpaper so the transparency is visible.

Round 1 (removed; see git history) put everything on screen at once in glass boxes. Feedback: too cluttered and too many boxes.
This round keeps the clean look of the current launcher and fixes what was wrong with it: button placement,
menus that don't match each other, and no real home or library page.

| Screen | File |
| --- | --- |
| Home: new co-op additions and supported systems | `1-home.png` |
| My Games: auto-detected library with cards and search | `2-games.png` |
| Game page: click a title | `3-game.png` |
| Host co-op: one-tap friend invites | `4-host.png` |

## Principles

- **Art is the card.** Game covers and hero art carry the page. No bordered panels around content. Sections are
  separated by space and a heading, and a hairline only where a list needs it.
- **The window itself is the glass.** The whole app is a translucent, blurred, dark-tinted window (acrylic) that
  lets the desktop show through, like Windows 11 Mica/Acrylic or macOS vibrancy. Game art never fills the
  background. It only appears on cover cards, the Home hero and the game page, where it fades out into the glass.
- **Layers stay flat:** the sidebar is a slightly lighter tint of the same glass. Slide-in sheets (Host, Join,
  Controls, Settings) are a denser tint on top. There are no other panels.
- **One menu system.** A sidebar with four places (Home, My Games, Friends, Saves). Every secondary action
  opens the same right-hand sheet. There are no drawers, popups or tab rows that each look different.
- **Same buttons, same places.** The primary action is always mint, always first, always bottom-left of the hero or
  bottom of a sheet. Secondary actions are plain glass. Rare actions are text links at the far right.

## Flow

1. **Home** shows what's new: a featured new co-op conversion, *Recently added co-op* with a status for each
   (Playable / In testing / Coming soon), and *Supported systems*. Tabs: Featured · New co-op · Coming soon.
2. **My Games** works like a store library. Cover cards in a grid, search, filter chips (All, Co-op ready, Solo only,
   Needs setup) and sort. A strip at the top reports games **found on this PC** with *Add both / Review*.
   Detection only checks known file fingerprints locally and uploads nothing. Hovering a card shows **Host** and
   **Solo** directly. Cards say what to do next: "Pick the game file", "Co-op in testing".
3. **Click a title** to open its page: full-bleed art, three facts (your save, build, controller), and three
   buttons: **Host co-op**, **Play solo**, **Join a friend**. Controls, Saves and Mods are quiet links at the far right.
   - **Play solo** starts immediately with your own save. No room, no sync.
4. **Host co-op** slides in a sheet. The room is already open. Player slots sit at the top, then friends
   with **one-tap Invite** (friends who share this save are sorted first, and offline friends get a notification).
   Under that are three room options: which save, who can join, and whether to sync the save afterwards. Then **Start**.
   The button names what it's waiting for ("Start when Jordan joins").

## Where things live

| Visible at once | One click | In Settings (⚙ next to your name) |
| --- | --- | --- |
| Sidebar: 4 places, online friends, your code | Game page: Host / Solo / Join | Account, updates, What's new |
| Home: featured + new co-op | Host sheet: invite, save, privacy, sync | Default input delay, network |
| My Games: covers, search, filters, found games | Controls, Saves, Mods links on the game page | Library folders for auto-detect |
|  | Friends page: add by code, requests | Diagnostics, bug-report logs, owner tools |

Host settings that every player sees (delay, pause rules, drop handling, host hand-off) appear inside the Host
sheet under **More room options**, collapsed by default. Guests see the same sheet read-only. A change shows
as one line ("Mia changed delay 8 → 6") and clears Ready. If the host leaves, host passes to the next player and
the settings carry over.

## Implementation notes

- The sidebar replaces today's icon rail plus the bottom game switcher. The Library page replaces the selected-card row.
- **Translucency is native per OS, not drawn by Qt.** Use a frameless `Qt.WA_TranslucentBackground` window and ask
  the OS for the blur. Windows 11: `DwmSetWindowAttribute(DWMWA_SYSTEMBACKDROP_TYPE, DWMSBT_TRANSIENTWINDOW)` (acrylic)
  or `DWMSBT_MAINWINDOW` (Mica, subtler). Windows 10: the undocumented `SetWindowCompositionAttribute` accent.
  macOS: an `NSVisualEffectView` behind the Qt view. Linux: KWin's blur-behind where available. Then paint the dark
  tint (about 60–75 % opacity) over it in Qt. Text contrast must hold at the lightest wallpaper.
- **Fallback:** when the OS gives no blur (Windows 10 with transparency effects off, most Linux compositors,
  Reduce transparency on macOS, or remote desktop), draw an opaque tint of the same color. Add a Settings toggle
  **Window transparency: Auto / Off**.
- Build order: sidebar + Home/My Games/game page on today's features → Host sheet on the current room flow →
  auto-detect → friends and invites (needs site API) → shared-save options (needs cloud saves).

## Open questions

- Which folders should auto-detect scan by default, and should it ask before the first scan?
- Should Home's featured item rotate, or always show the newest co-op addition?
- Does "Join a friend" open the Friends page filtered to people hosting, or a list of rooms you've been invited to?

## Regenerating

From `source/`: `python v3.py` writes the HTML, then `node shoot3.js .. 2` renders the PNGs (requires Playwright).
