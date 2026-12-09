"""Compose the launcher redesign concept screens from shared shell parts."""
from pathlib import Path

HERE = Path(__file__).parent

def av(letter, color, status='', size=''):
    dot = f'<i class="{status}"></i>' if status is not None else ''
    return f'<div class="av {size}" style="background:{color}">{letter}{dot}</div>'

M, C, A, S, L = 'var(--mint)', 'var(--coral)', 'var(--amber)', 'var(--sky)', 'var(--lilac)'

def top(active, alerts=2):
    tabs = [('Home', ''), ('Library', ''), ('Lobby', '<span class="live"></span>'), ('Saves', '')]
    nav = ''.join(f'<a class="{"on" if t == active else ""}">{extra}{t}</a>' for t, extra in tabs)
    return f'''<div class="top g">
      <div class="brand"><img src="mark.svg">SplitSync</div>
      <div class="nav">{nav}</div>
      <div class="search">Search games, friends, rooms<kbd>Ctrl K</kbd></div>
      <div class="ib">🎮</div>
      <div class="ib">🔔<span class="badge">{alerts}</span></div>
      <div class="ib">⚙</div>
      <div class="me">{av("P", M, "", "s")}<div><b>Player</b><small>Online</small></div></div>
    </div>'''

def dock(mode='default'):
    rows = [
        ('M', C, '', 'Mia', 'Hosting “Sunday run” · 1/2', 'Join', ''),
        ('J', M, 'p', 'Jordan', 'In your party', None, ''),
        ('R', S, '', 'Riley', 'In library · Island Platformer', 'Invite', 'n'),
        ('K', A, 'a', 'Kai', 'Away · 12 min', None, ''),
        ('S', L, 'o', 'Sam', 'Last online yesterday', None, ''),
    ]
    if mode == 'lobby':
        rows[0] = ('M', C, '', 'Mia', 'In your room · host', None, '')
        rows[1] = ('J', M, '', 'Jordan', 'Left your room · online', 'Invite', 'n')
    body = ''
    for i, (l, c, st, n, sub, act, cls) in enumerate(rows):
        if i == 0: body += '<div class="sl">Playing now · 2</div>'
        if i == 2: body += '<div class="sl">Online · 2</div>'
        if i == 4: body += '<div class="sl">Offline</div>'
        x = f'<span class="x {cls}">{act}</span>' if act else ''
        hl = ' hl' if i == 0 and mode != 'lobby' else ''
        op = ' style="opacity:.55"' if st == 'o' else ''
        body += f'<div class="f{hl}"{op}>{av(l, c, st)}<div><b>{n}</b><small>{sub}</small></div>{x}</div>'
    return f'''<div class="dock g">
      <div class="dh"><h3>Friends</h3><span class="faint" style="font-size:12px;font-weight:700">4 online</span></div>
      <div class="code"><div>Add by friend code</div><a>+ Add</a></div>
      {body}
      <div class="sl">Requests · 1</div>
      <div class="f">{av("A", "#e1b2d7", None)}<div><b>Alex</b><small>Wants to be friends</small></div><span class="x">✓</span><span class="x n" style="margin-left:4px">✕</span></div>
      <div style="margin-top:auto" class="g3"><div style="padding:11px 12px;font-size:12px;display:flex;justify-content:space-between"><span class="muted">Your code</span><b style="letter-spacing:.1em;color:var(--mint)">MINT-4821</b></div></div>
    </div>'''

def party(state='idle'):
    if state == 'idle':
        slots = f'''<div class="slot">{av("P", M, "", "s")}<div><b>You <span class="rd y">P1</span></b><small>Xbox controller</small></div></div>
        <div class="slot">{av("J", C, "", "s")}<div><b>Jordan <span class="rd w">P2</span></b><small>Joined your party · 34 ms</small></div></div>'''
        right = '''<div class="checks"><span><span class="ok">✓</span>Same build</span><span><span class="ok">✓</span>Shared save rev 14</span></div>
        <a class="btn">Party settings</a><a class="btn p big">▶&nbsp; Play together</a>'''
        label = '<b>Party · Island Platformer</b><small>Not in a room yet. Play opens one for you.</small>'
    else:
        slots = f'''<div class="slot">{av("M", C, "", "s")}<div><b>Mia <span class="rd y">READY</span></b><small>Host · P1 · 22 ms</small></div></div>
        <div class="slot">{av("P", M, "", "s")}<div><b>You <span class="rd w">NOT READY</span></b><small>P2 · Xbox controller</small></div></div>'''
        right = '''<div class="checks"><span><span class="ok">✓</span>Build 0.3.0 · proto 7</span><span><span class="ok">✓</span>Save rev 14</span><span><span class="ok">✓</span>22 ms</span></div>
        <a class="btn c">Leave</a><a class="btn p big">✓&nbsp; I’m ready</a>'''
        label = '<b>Room · Sunday run</b><small>Mia is host · Friends only</small>'
    return f'''<div class="party g"><div class="pgame"><div class="thumb"></div><div>{label}</div></div>
      <div class="slots">{slots}</div>{right}</div>'''

def page(name, active, main, dock_mode='default', party_state='idle', overlay='', extra_css='', blobs=None):
    blobs = blobs or [('var(--mint)', 520, 80, 520), ('var(--coral)', 1250, 640, 460), ('#4fb6ff', 700, -200, 420)]
    b = ''.join(f'<div class="blob" style="background:{c};left:{x}px;top:{y}px;width:{s}px;height:{s}px"></div>' for c, x, y, s in blobs)
    html = f'''<!doctype html><html><head><meta charset="utf-8"><link rel="stylesheet" href="shell.css"><style>{extra_css}</style></head><body>
<div class="bd"></div>{b}<div class="veil"></div>
<div class="app">{top(active)}<div class="main">{main}</div>{dock(dock_mode)}{party(party_state)}</div>{overlay}
</body></html>'''
    (HERE / f'{name}.html').write_text(html, encoding='utf-8')

# ---------- 1. Home ----------
home_css = '''
.hero{flex:1.25;position:relative;overflow:hidden;padding:34px 36px;display:flex;flex-direction:column;justify-content:flex-end;border-radius:26px}
.hero .art{position:absolute;inset:0;background:linear-gradient(90deg,rgba(4,14,16,.85) 0%,rgba(4,14,16,.35) 55%,rgba(4,14,16,0)),url(art.png) center/cover;}
.hero>*:not(.art){position:relative}
.acts{display:flex;gap:10px;margin-top:22px}
.row3{display:grid;grid-template-columns:1.1fr 1fr;gap:14px;flex:1}
.card{padding:18px 20px;display:flex;flex-direction:column;gap:12px}
.save{display:flex;align-items:center;gap:12px;padding:10px;border-radius:14px}
.save b{font-size:13.5px;display:block}.save small{font-size:11.5px;color:var(--muted)}
.save .t{width:44px;height:44px;border-radius:11px;background:url(art.png) center/cover;flex:none}
.tiles{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}
.tile{height:118px;border-radius:15px;background:url(art.png) center/cover;border:1px solid rgba(255,255,255,.18);position:relative;overflow:hidden;display:flex;align-items:flex-end;padding:10px;font-weight:700;font-size:12.5px}
.tile::before{content:"";position:absolute;inset:0;background:linear-gradient(180deg,transparent 40%,rgba(0,0,0,.7))}
.tile span{position:relative}
.tile.add{background:rgba(255,255,255,.05);border-style:dashed;justify-content:center;align-items:center;font-size:24px;color:var(--muted)}
.tile.add::before{display:none}
'''
home = f'''
<div class="hero g"><div class="art"></div>
  <div style="display:flex;gap:8px"><span class="pill"><span class="dot"></span>Co-op ready</span><span class="pill n">Native port · 2 players</span></div>
  <h1 style="margin-top:14px;font-size:52px">Island Platformer</h1>
  <p class="muted" style="margin-top:10px;font-size:15px;max-width:460px">Continue World 3 with Jordan. Your shared save is up to date on both PCs.</p>
  <div class="acts"><a class="btn p big">▶&nbsp; Play together</a><a class="btn big">Play solo</a><a class="btn big">⚑&nbsp; Host a room</a><a class="btn big">⌨&nbsp; Controls</a></div>
</div>
<div class="row3">
  <div class="g card">
    <div class="sec"><h3>Shared saves</h3><a>All saves →</a></div>
    <div class="save g2"><div class="t"></div><div><b>With Jordan · World 3 start</b><small>Revision 14 · tonight 21:40 · synced</small></div><span class="pill" style="margin-left:auto">Synced</span></div>
    <div class="save g2"><div class="t" style="filter:hue-rotate(-50deg)"></div><div><b>With Mia · World 2-4</b><small>Revision 9 · Sunday · Mia is newer</small></div><span class="pill a" style="margin-left:auto">Pull</span></div>
  </div>
  <div class="g card">
    <div class="sec"><h3>Library</h3><a>Open library →</a></div>
    <div class="tiles"><div class="tile"><span>Island Platformer</span></div><div class="tile" style="filter:hue-rotate(-50deg)"><span>Plumber World</span></div><div class="tile" style="filter:hue-rotate(160deg) saturate(.7)"><span>Retro core · SNES</span></div><div class="tile add">+</div></div>
  </div>
</div>'''
page('1-home', 'Home', home, extra_css=home_css)

# ---------- 2. Lobby ----------
lobby_css = '''
.banner{display:flex;align-items:center;gap:14px;padding:12px 16px;border-radius:16px;background:rgba(245,196,107,.14);border:1px solid rgba(245,196,107,.3)}
.lg{display:grid;grid-template-columns:1fr 1.25fr;gap:14px;flex:1;min-height:0}
.col{padding:20px;display:flex;flex-direction:column;gap:12px;min-height:0}
.pl{display:flex;align-items:center;gap:14px;padding:14px;border-radius:18px}
.pl b{font-size:15px;display:block}.pl small{font-size:12px;color:var(--muted)}
.pl .tags{margin-left:auto;display:flex;flex-direction:column;align-items:flex-end;gap:6px}
.set{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.s{padding:12px 14px;border-radius:14px;position:relative}
.s small{display:block;font-size:11px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:var(--faint);margin-bottom:6px}
.s b{font-size:14px;display:flex;justify-content:space-between;align-items:center}
.s .lock{font-size:11px;color:var(--faint);font-weight:600}
.s.chg{border-color:rgba(245,196,107,.5);background:rgba(245,196,107,.1)}
.s.chg::after{content:"Changed by Mia · 8 → 6";position:absolute;right:10px;top:10px;font-size:10px;font-weight:800;color:var(--amber)}
.feed{font-size:12.5px;line-height:1.9;padding:12px 14px;border-radius:14px;margin-top:auto}
.feed .sys{color:var(--faint)}
.seg{display:flex;padding:3px;border-radius:10px;background:rgba(0,0,0,.25);gap:2px}
.seg span{flex:1;text-align:center;padding:6px 0;border-radius:8px;font-size:12px;font-weight:700;color:var(--muted)}
.seg span.on{background:rgba(255,255,255,.16);color:var(--text)}
'''
lobby = f'''
<div class="banner"><span style="font-size:20px">👑</span><div><b>Jordan left · Mia is the host now</b><div class="muted" style="font-size:12.5px">Room settings carried over. If Mia leaves too, host passes to the next player and the room stays open.</div></div><a class="btn" style="margin-left:auto;padding:8px 14px;font-size:12.5px">Dismiss</a></div>
<div class="lg">
  <div class="g col">
    <div class="sec"><h2>Sunday run</h2><span class="pill n">🔒 Friends only</span></div>
    <div class="pl g2">{av("M", C, "", "l")}<div><b>Mia <span class="faint" style="font-weight:600">· host</span></b><small>P1 · Keyboard · 22 ms</small></div><div class="tags"><span class="rd y">READY</span><span class="faint" style="font-size:11px">Save rev 14 ✓</span></div></div>
    <div class="pl g2">{av("P", M, "", "l")}<div><b>You</b><small>P2 · Xbox controller · <u>change</u></small></div><div class="tags"><span class="rd w">NOT READY</span><span class="faint" style="font-size:11px">Save rev 14 ✓</span></div></div>
    <div class="pl g2" style="border-style:dashed;background:transparent"><div class="av l" style="background:rgba(255,255,255,.06);color:var(--muted);border:1.5px dashed rgba(255,255,255,.25)">+</div><div><b class="muted">Spectator slot</b><small>Invite a friend to watch</small></div><a class="btn" style="margin-left:auto;padding:8px 14px;font-size:12.5px">Invite</a></div>
    <div class="feed g3">
      <div class="sys">● Jordan left the room</div>
      <div class="sys">● Mia became host</div>
      <div class="sys" style="color:var(--amber)">● Mia changed input delay 8 → 6</div>
      <div><b style="color:var(--coral)">Mia</b> <span class="muted">6 should be fine, we’re both on wifi lol</span></div>
      <div style="margin-top:6px;padding:8px 10px;border-radius:10px;background:rgba(255,255,255,.06);color:var(--faint)">Message the room…</div>
    </div>
  </div>
  <div class="g col">
    <div class="sec"><h2>Room settings</h2><span class="faint" style="font-size:12px">🔒 Only the host can change these · everyone sees them live</span></div>
    <div class="set">
      <div class="s g2"><small>Game &amp; build</small><b>Island Platformer 0.3.0 <span class="lock">required</span></b></div>
      <div class="s g2"><small>Save to play</small><b>Shared · rev 14 <span class="lock">host picks</span></b></div>
      <div class="s g2 chg"><small>Input delay</small><b>6 frames</b></div>
      <div class="s g2"><small>Who can pause</small><b>Anyone</b></div>
      <div class="s g2"><small>Privacy</small><b>Friends only</b></div>
      <div class="s g2"><small>Spectators</small><b>Allowed · 0 / 2</b></div>
      <div class="s g2"><small>If a player drops</small><b>Pause &amp; wait 60 s</b></div>
      <div class="s g2"><small>Host leaves</small><b>Pass to next player</b></div>
    </div>
    <div class="g3" style="padding:14px 16px">
      <div style="display:flex;justify-content:space-between;align-items:center"><b style="font-size:13.5px">Your seat</b><span class="faint" style="font-size:11.5px">Only affects you</span></div>
      <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px;margin-top:10px">
        <div><div class="faint" style="font-size:11px;margin-bottom:5px">Input</div><div class="seg"><span class="on">Pad</span><span>Keys</span></div></div>
        <div><div class="faint" style="font-size:11px;margin-bottom:5px">Volume</div><div class="seg"><span>Mute</span><span class="on">70%</span></div></div>
        <div><div class="faint" style="font-size:11px;margin-bottom:5px">Controls</div><div class="seg"><span class="on">Edit bindings</span></div></div>
      </div>
    </div>
  </div>
</div>'''
page('2-lobby', 'Lobby', lobby, dock_mode='lobby', party_state='room', extra_css=lobby_css,
     blobs=[('var(--coral)', 300, 60, 520), ('var(--amber)', 1100, 500, 420), ('var(--mint)', 900, -220, 420)])

# ---------- 3. Saves ----------
saves_css = '''
.sg{display:grid;grid-template-columns:320px 1fr;gap:14px;flex:1;min-height:0}
.col{padding:18px;display:flex;flex-direction:column;gap:10px;min-height:0}
.sv{display:flex;gap:12px;align-items:center;padding:12px;border-radius:15px}
.sv.on{background:rgba(255,255,255,.13);border-color:rgba(255,255,255,.24)}
.sv b{font-size:13.5px;display:block}.sv small{font-size:11.5px;color:var(--muted)}
.sv .t{width:46px;height:46px;border-radius:12px;background:url(art.png) center/cover;flex:none}
.stack{display:flex}.stack .av{margin-left:-8px;border:2px solid #2a3b40}
.tl{position:relative;padding-left:26px;display:flex;flex-direction:column;gap:10px}
.tl::before{content:"";position:absolute;left:8px;top:8px;bottom:8px;width:2px;background:rgba(255,255,255,.14)}
.ev{position:relative;padding:12px 14px;border-radius:14px;display:flex;align-items:center;gap:12px}
.ev::before{content:"";position:absolute;left:-24px;top:50%;margin-top:-7px;width:14px;height:14px;border-radius:50%;background:#20343a;border:2.5px solid var(--mint)}
.ev.c::before{border-color:var(--amber)}
.ev b{font-size:13.5px;display:block}.ev small{font-size:11.5px;color:var(--muted)}
.ev .r{margin-left:auto;display:flex;gap:8px}
.mini{padding:7px 12px;border-radius:10px;font-size:12px;font-weight:700;background:rgba(255,255,255,.1);border:1px solid rgba(255,255,255,.12)}
.conf{padding:16px;border-radius:18px;background:rgba(245,196,107,.1);border:1px solid rgba(245,196,107,.35)}
.vs{display:grid;grid-template-columns:1fr auto 1fr;gap:12px;align-items:center;margin-top:12px}
.vs .g2{padding:12px}
'''
saves = f'''
<div class="sg">
  <div class="g col">
    <div class="sec"><h2>Saves</h2><a>+ Share a save</a></div>
    <div class="sl" style="margin-top:4px">Shared with friends</div>
    <div class="sv g2 on"><div class="t"></div><div><b>Island Platformer</b><small>You &amp; Jordan · rev 14</small></div><div class="stack" style="margin-left:auto">{av("P", M, None, "s")}{av("J", C, None, "s")}</div></div>
    <div class="sv g2"><div class="t" style="filter:hue-rotate(-50deg)"></div><div><b>Island Platformer</b><small>You &amp; Mia · rev 9</small></div><span class="pill a" style="margin-left:auto">1 new</span></div>
    <div class="sv g2"><div class="t" style="filter:hue-rotate(160deg)"></div><div><b>Plumber World</b><small>You, Mia &amp; Riley · rev 31</small></div></div>
    <div class="sl">Only you</div>
    <div class="sv g2"><div class="t" style="filter:saturate(.3)"></div><div><b>Island Platformer · solo</b><small>Local · 40 backups kept</small></div></div>
    <div class="g3" style="margin-top:auto;padding:12px;font-size:12px" ><span class="muted">Backed up on this PC and in</span> <b>Documents/SplitSync</b></div>
  </div>
  <div class="g col">
    <div class="sec"><div><h2>You &amp; Jordan · Island Platformer</h2><div class="muted" style="font-size:12.5px;margin-top:4px">One shared history. Each change is accepted only on top of the latest revision.</div></div><div style="display:flex;gap:8px"><a class="btn">Manage access</a><a class="btn p">▶ Play this save</a></div></div>
    <div class="conf"><div style="display:flex;align-items:center;gap:10px"><span style="font-size:18px">⚠</span><b>Jordan played offline from revision 13</b><span class="muted" style="font-size:12.5px">Both copies are kept. Pick which continues the shared save.</span></div>
      <div class="vs"><div class="g2"><b style="font-size:13.5px">Shared · rev 14</b><div class="muted" style="font-size:12px">World 3 start · 34 stars · you &amp; Jordan</div></div><b class="faint">vs</b><div class="g2"><b style="font-size:13.5px">Jordan offline copy</b><div class="muted" style="font-size:12px">World 2 castle · 31 stars · Jordan solo</div></div></div>
      <div style="display:flex;gap:8px;margin-top:12px"><a class="btn p" style="padding:9px 16px;font-size:13px">Keep shared rev 14</a><a class="btn" style="padding:9px 16px;font-size:13px">Use Jordan’s copy</a><span class="faint" style="font-size:12px;align-self:center;margin-left:6px">The other one stays as a backup.</span></div></div>
    <div class="tl">
      <div class="ev g2"><div><b>Revision 14 · World 3 start</b><small>Played together · tonight 21:40 · on both PCs</small></div><div class="r"><span class="mini">Restore</span></div></div>
      <div class="ev g2"><div><b>Revision 13 · Boss cleared</b><small>Played together · tonight 21:12</small></div><div class="r"><span class="mini">Restore</span></div></div>
      <div class="ev g2"><div><b>Revision 12 · World 2-4</b><small>Played together · Sunday</small></div><div class="r"><span class="mini">Restore</span></div></div>
    </div>
  </div>
</div>'''
page('3-saves', 'Saves', saves, extra_css=saves_css,
     blobs=[('var(--mint)', 200, 500, 480), ('var(--sky)', 1000, -100, 520), ('var(--lilac)', 1200, 600, 380)])

# ---------- 4. Controls overlay (over the lobby) ----------
ctrl_css = lobby_css + '''
.scrim{position:absolute;inset:0;background:rgba(3,10,12,.5);backdrop-filter:blur(6px);z-index:10}
.modal{position:absolute;z-index:11;left:170px;top:110px;width:1260px;height:780px;padding:26px 28px;display:flex;flex-direction:column;gap:16px;
  background:linear-gradient(145deg,rgba(255,255,255,.18),rgba(255,255,255,.07))}
.mtabs{display:flex;gap:6px}
.mtabs a{padding:9px 16px;border-radius:11px;font-weight:700;font-size:13px;color:var(--muted);background:rgba(0,0,0,.18)}
.mtabs a.on{background:rgba(255,255,255,.18);color:var(--text)}
.mg{display:grid;grid-template-columns:1fr 470px;gap:18px;flex:1;min-height:0}
.pad{position:relative;border-radius:22px;display:grid;place-items:center}
.bind{display:grid;grid-template-columns:1fr 150px 150px;gap:8px;align-items:center;padding:9px 12px;border-radius:12px;font-size:13px}
.bind:nth-child(odd){background:rgba(255,255,255,.04)}
.key{padding:7px 10px;border-radius:9px;background:rgba(0,0,0,.28);border:1px solid rgba(255,255,255,.14);font-weight:700;font-size:12px;text-align:center}
.key.listen{border-color:var(--mint);color:var(--mint);box-shadow:0 0 0 3px rgba(123,224,160,.2)}
.key.bad{border-color:var(--coral);color:#ffb3a8}
.lab{position:absolute;font-size:11.5px;font-weight:700;padding:4px 8px;border-radius:8px;background:rgba(0,0,0,.45);border:1px solid rgba(255,255,255,.18)}
'''
modal = '''
<div class="scrim"></div>
<div class="modal g">
  <div class="sec"><div><h2 style="font-size:26px">Controls</h2><div class="muted" style="margin-top:4px;font-size:13px">Island Platformer · per game, per player. Opens from anywhere with <kbd>F1</kbd> or the 🎮 button, also in-game.</div></div>
    <div style="display:flex;gap:8px"><a class="btn">Reset to default</a><a class="btn p">Done</a></div></div>
  <div style="display:flex;gap:12px;align-items:center">
    <div class="mtabs"><a class="on">You · P2</a><a>Couch player 2</a></div>
    <div style="margin-left:auto" class="mtabs"><a class="on">🎮 Xbox controller</a><a>⌨ Keyboard</a><a>+ Detect device</a></div>
  </div>
  <div class="mg">
    <div class="pad g3">
      <svg width="560" height="360" viewBox="0 0 560 360"><defs><linearGradient id="gp" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="rgba(255,255,255,.22)"/><stop offset="1" stop-color="rgba(255,255,255,.06)"/></linearGradient></defs>
        <path d="M150 70 Q280 40 410 70 Q500 80 530 200 Q560 320 480 330 Q430 335 390 270 L170 270 Q130 335 80 330 Q0 320 30 200 Q60 80 150 70Z" fill="url(#gp)" stroke="rgba(255,255,255,.35)" stroke-width="2"/>
        <circle cx="160" cy="150" r="34" fill="rgba(0,0,0,.3)" stroke="rgba(255,255,255,.3)"/><circle cx="160" cy="150" r="20" fill="rgba(255,255,255,.18)"/>
        <circle cx="345" cy="220" r="30" fill="rgba(0,0,0,.3)" stroke="rgba(255,255,255,.3)"/>
        <rect x="200" y="200" width="60" height="20" rx="4" fill="rgba(255,255,255,.18)"/><rect x="220" y="180" width="20" height="60" rx="4" fill="rgba(255,255,255,.18)"/>
        <circle cx="420" cy="120" r="15" fill="#e6c25a"/><circle cx="450" cy="150" r="15" fill="#ff7a6a"/><circle cx="390" cy="150" r="15" fill="#6aa8ff"/><circle cx="420" cy="180" r="15" fill="#7be0a0" stroke="#fff" stroke-width="3"/>
        <rect x="250" y="130" width="22" height="12" rx="6" fill="rgba(255,255,255,.25)"/><rect x="290" y="130" width="22" height="12" rx="6" fill="rgba(255,255,255,.25)"/>
      </svg>
      <span class="lab" style="left:470px;top:350px;border-color:var(--mint);color:var(--mint)">A · Jump</span>
      <span class="lab" style="left:552px;top:262px">B · Throw</span>
      <span class="lab" style="left:120px;top:240px">Move</span>
      <span class="lab" style="left:260px;top:430px">D-pad · Menu nav</span>
      <div style="position:absolute;bottom:16px;left:18px;right:18px;display:flex;justify-content:space-between;align-items:center"><span class="muted" style="font-size:12.5px">Press any button to test it. It lights up here.</span><span class="pill">Controller connected</span></div>
    </div>
    <div class="g3" style="padding:12px;display:flex;flex-direction:column;gap:2px;overflow:hidden">
      <div class="bind" style="background:none;color:var(--faint);font-size:11px;font-weight:800;letter-spacing:.08em">ACTION<span>PRIMARY</span><span>ALT</span></div>
      <div class="bind"><b>Jump</b><span class="key">A</span><span class="key">—</span></div>
      <div class="bind"><b>Throw</b><span class="key">B</span><span class="key">RT</span></div>
      <div class="bind"><b>Aim lock</b><span class="key listen">Press a button…</span><span class="key">—</span></div>
      <div class="bind"><b>Grab</b><span class="key">X</span><span class="key">—</span></div>
      <div class="bind"><b>Ground pound</b><span class="key">↓ + A</span><span class="key">—</span></div>
      <div class="bind"><b>Pause menu</b><span class="key bad">Start ⚠</span><span class="key">—</span></div>
      <div class="bind"><b>SplitSync overlay</b><span class="key">Hold Start</span><span class="key">F1</span></div>
      <div class="bind"><b>Quick save</b><span class="key">—</span><span class="key">F5</span></div>
      <div style="margin-top:auto;padding:10px 12px;border-radius:12px;background:rgba(255,138,122,.12);border:1px solid rgba(255,138,122,.3);font-size:12.5px"><b style="color:#ffb3a8">Start is used twice.</b> <span class="muted">Pause (tap) and the SplitSync overlay (hold) share it. Keep both, or pick another button.</span></div>
    </div>
  </div>
</div>'''
page('4-controls', 'Lobby', lobby, dock_mode='lobby', party_state='room', extra_css=ctrl_css, overlay=modal,
     blobs=[('var(--coral)', 300, 60, 520), ('var(--amber)', 1100, 500, 420), ('var(--mint)', 900, -220, 420)])
print('ok')
