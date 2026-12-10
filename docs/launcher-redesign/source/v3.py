"""Redesign concept v2: clean menus, game-first flow. Writes v2-*.html next to this file."""
from pathlib import Path

HERE = Path(__file__).parent
M, C, A, S, L = 'var(--mint)', 'var(--coral)', 'var(--amber)', 'var(--sky)', 'var(--lilac)'

ICON = {
    'home': '<path d="M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/>',
    'games': '<rect x="3" y="3" width="7.5" height="7.5" rx="2"/><rect x="13.5" y="3" width="7.5" height="7.5" rx="2"/><rect x="3" y="13.5" width="7.5" height="7.5" rx="2"/><rect x="13.5" y="13.5" width="7.5" height="7.5" rx="2"/>',
    'friends': '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c.8-3.5 3.4-5.5 6.5-5.5s5.7 2 6.5 5.5"/><circle cx="17" cy="9" r="2.5"/><path d="M16.5 14.5c2.5.2 4.3 1.9 5 4.5"/>',
    'saves': '<path d="M5 3h11l3 3v14a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1z"/><path d="M8 3v5h7V3M8 21v-7h8v7"/>',
}

def svg(name):
    return f'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{ICON[name]}</svg>'

def av(l, c, st='', cls=''):
    dot = '' if st is None else f'<i class="{st}"></i>'
    return f'<div class="av {cls}" style="background:{c}">{l}{dot}</div>'

def side(active):
    items = [('home', 'Home', ''), ('games', 'My Games', ''), ('friends', 'Friends', '<span class="n">3 online</span>'), ('saves', 'Saves', '')]
    nav = ''.join(f'<div class="ni {"on" if k == active else ""}">{svg(k)}{t}{n}</div>' for k, t, n in items)
    return f'''<div class="side"><div class="brand"><img src="mark.svg">SplitSync</div>{nav}
      <div class="sh">Online now</div>
      <div class="fr">{av("M", C)}<div>Mia<small>Hosting · Island Platformer</small></div></div>
      <div class="fr">{av("J", M)}<div>Jordan<small>Browsing games</small></div></div>
      <div class="fr">{av("R", S, "a")}<div>Riley<small>Away</small></div></div>
      <div class="me">{av("P", M, "")}<div><b>Player</b><small>MINT-4821</small></div><span class="gear">⚙</span></div></div>'''

def page(name, active, body, css='', overlay=''):
    html = f'''<!doctype html><html><head><meta charset="utf-8"><link rel="stylesheet" href="v3.css"><style>{css}</style></head><body>
<div class="wp"><i style="left:-120px;top:600px;width:520px;height:520px;background:#3ad6a0;opacity:.55"></i><i style="left:1380px;top:-160px;width:560px;height:560px;background:#4f86ff;opacity:.6"></i><i style="left:620px;top:780px;width:420px;height:420px;background:#ff7f8f;opacity:.55"></i><i style="left:1100px;top:420px;width:260px;height:260px;border:40px solid #ffd27a;opacity:.5"></i><i style="left:260px;top:80px;width:180px;height:180px;background:#b98cff;opacity:.5"></i></div><div class="win">{side(active)}<div class="content">{body}</div>{overlay}<div class="wc"><span>—</span><span>▢</span><span>✕</span></div></div></body></html>'''
    (HERE / f'v3-{name}.html').write_text(html, encoding='utf-8')

# ---------- 1. Home ----------
home_css = '''
.hero{height:440px;border-radius:22px;background:linear-gradient(90deg,rgba(5,10,12,.9) 0%,rgba(5,10,12,.4) 50%,rgba(5,10,12,0) 75%),url(art.png) center 40%/cover;padding:46px 50px;display:flex;flex-direction:column;justify-content:flex-end;position:relative}
.hero p{font-size:16px;line-height:1.55;color:var(--muted);max-width:470px;margin:14px 0 26px}
.dots{position:absolute;right:30px;bottom:30px;display:flex;gap:6px}.dots i{width:8px;height:8px;border-radius:50%;background:rgba(255,255,255,.3)}.dots i.on{width:24px;border-radius:4px;background:#fff}
.strip{display:grid;grid-template-columns:repeat(5,1fr);gap:20px}
.strip .cv{height:150px}
'''
home = '''
<div class="bar"><div class="tabs"><span class="on">Featured</span><span>New co-op</span><span>Coming soon</span></div><div class="search" style="margin-left:auto">⌕&nbsp; Search games<kbd>Ctrl K</kbd></div></div>
<div class="hero">
  <span class="tag">NEW CO-OP CONVERSION</span>
  <h1 style="margin-top:14px">Island Platformer</h1>
  <p>Originally one player. Now the whole campaign is two-player, online or on one couch. Add your own copy to play.</p>
  <div style="display:flex;gap:12px;align-items:center"><a class="btn p lg">Add to My Games</a><a class="btn lg">What changed for co-op</a></div>
  <div class="dots"><i class="on"></i><i></i><i></i></div>
</div>
<div class="row-h"><h2>Recently added co-op</h2><a>See all</a></div>
<div class="strip">
  <div><div class="cv h1" style="height:150px"></div><div class="cap"><b>Plumber World</b><span class="tag">Playable</span></div></div>
  <div><div class="cv h2" style="height:150px"></div><div class="cap"><b>Dungeon Quest</b><span class="tag a">In testing</span></div></div>
  <div><div class="cv h3" style="height:150px"></div><div class="cap"><b>Space Hunter</b><span class="tag n">Coming soon</span></div></div>
  <div><div class="cv h4" style="height:150px"></div><div class="cap"><b>Kart Classic</b><span class="tag">Playable</span></div></div>
  <div><div class="cv h5" style="height:150px"></div><div class="cap"><b>Puzzle Towers</b><span class="tag">Playable</span></div></div>
</div>
<div class="row-h"><h2>Supported systems</h2><a>All 6</a></div>
<div class="strip">
  <div><div class="cv h6" style="height:150px"></div></div><div><div class="cv h2" style="height:150px;filter:hue-rotate(200deg) saturate(.4)"></div></div><div><div class="cv h3" style="height:150px;filter:saturate(.3) brightness(.8)"></div></div><div><div class="cv h4" style="height:150px;filter:hue-rotate(40deg) saturate(.4)"></div></div><div><div class="cv h1" style="height:150px;filter:saturate(.3)"></div></div>
</div>'''
page('1-home', 'home', home, home_css)

# ---------- 2. My Games ----------
games_css = '''
.filters{display:flex;gap:8px;align-items:center;margin-bottom:24px}
.chip{padding:8px 15px;border-radius:999px;font-size:13px;font-weight:600;color:var(--muted)}
.chip.on{background:rgba(255,255,255,.12);color:var(--text)}
.sort{margin-left:auto;font-size:13px;color:var(--muted)}
.found{display:flex;align-items:center;gap:14px;padding:14px 0 22px;margin-bottom:4px;border-bottom:1px solid var(--line);font-size:14px}
.grid{display:grid;grid-template-columns:repeat(5,1fr);gap:26px 22px}
.grid .cv{aspect-ratio:3/4}
.grid .cv .badge{position:absolute;left:10px;top:10px;z-index:1;font-size:10.5px;font-weight:800;letter-spacing:.06em;padding:4px 8px;border-radius:7px;background:rgba(0,0,0,.6);backdrop-filter:blur(6px)}
.cap .meta{display:flex;justify-content:space-between;align-items:center;margin-top:3px}
.hov{transform:translateY(-4px)}
.hov .cv{box-shadow:0 18px 40px rgba(0,0,0,.5),0 0 0 2px var(--mint)}
.hov .play{position:absolute;inset:auto 10px 10px 10px;z-index:2;display:flex;gap:6px}
.hov .play a{flex:1;text-align:center;padding:9px 0;border-radius:10px;font-size:12.5px;font-weight:800;background:rgba(255,255,255,.18);backdrop-filter:blur(10px)}
.hov .play a.p{background:var(--mint);color:#05170d}
'''
def gcard(title, h, state, tag, badge='', hover=False):
    b = f'<span class="badge">{badge}</span>' if badge else ''
    pl = '<div class="play"><a class="p">Host</a><a>Solo</a></div>' if hover else ''
    return f'''<div class="{"hov" if hover else ""}"><div class="cv {h}">{b}{pl}</div><div class="cap"><b>{title}</b><div class="meta"><small>{state}</small>{tag}</div></div></div>'''
games = f'''
<div class="bar"><h1 style="font-size:34px">My Games</h1><div class="search" style="margin-left:auto">⌕&nbsp; Search your games<kbd>Ctrl K</kbd></div><a class="btn" style="padding:11px 18px">+ Add game</a></div>
<div class="filters"><span class="chip on">All · 9</span><span class="chip">Co-op ready · 4</span><span class="chip">Solo only · 3</span><span class="chip">Needs setup · 2</span><span class="sort">Sort: Recently played ▾</span></div>
<div class="found"><span class="tag" style="font-size:13px">FOUND 2 NEW GAMES</span><span class="muted">in D:\\Games\\Roms · checked on this PC, nothing uploaded</span><a class="btn p" style="margin-left:auto;padding:9px 16px;font-size:13px">Add both</a><a class="btn ghost" style="font-size:13px">Review</a></div>
<div class="grid" style="margin-top:22px">
  {gcard("Island Platformer", "", "Played tonight", '<span class="tag">Co-op</span>', "", True)}
  {gcard("Plumber World", "h1", "Played Sunday", '<span class="tag">Co-op</span>')}
  {gcard("Kart Classic", "h4", "Never played", '<span class="tag">Co-op</span>', "NEW")}
  {gcard("Puzzle Towers", "h5", "Never played", '<span class="tag">Co-op</span>', "NEW")}
  {gcard("Dungeon Quest", "h2", "Last month", '<span class="tag n">Solo</span>', "CO-OP IN TESTING")}
  {gcard("Racing Circuit", "h3", "Pick the game file", '<span class="tag a">Needs setup</span>')}
  {gcard("Space Hunter", "h6", "Played last year", '<span class="tag n">Solo</span>')}
  {gcard("Castle Brawl", "h4", "Pick the game file", '<span class="tag a">Needs setup</span>')}
  {gcard("Star Racer", "h5", "Played in March", '<span class="tag n">Solo</span>')}
  <div><div class="cv" style="aspect-ratio:3/4;background:rgba(255,255,255,.03);border:1.5px dashed rgba(255,255,255,.18);display:grid;place-items:center;color:var(--muted);font-weight:700">+ Add game</div></div>
</div>'''
page('2-games', 'games', games, games_css)

# ---------- 3 & 4. Game page and host sheet ----------
game_css = '''
.content{padding:0}
.gh{position:absolute;left:0;top:0;right:0;height:78%;background:url(art.png) 70% 40%/cover;-webkit-mask-image:linear-gradient(180deg,#000 35%,transparent 100%),linear-gradient(90deg,transparent 0%,#000 45%);-webkit-mask-composite:source-in;mask-composite:intersect}
.gi{position:absolute;left:56px;bottom:56px;width:640px}
.back{position:absolute;left:44px;top:32px;font-size:13.5px;color:var(--muted);font-weight:600}
.facts{display:flex;gap:26px;margin:18px 0 30px;font-size:13.5px;color:var(--muted)}
.facts b{display:block;color:var(--text);font-size:15px;margin-bottom:2px}
.acts{display:flex;gap:12px;align-items:center}
.sub{margin-top:16px;font-size:13px;color:var(--faint)}
.more{position:absolute;right:52px;bottom:56px;display:flex;gap:22px;font-size:13.5px;font-weight:600;color:var(--muted)}
'''
game = '''
<div class="gh"></div>
<span class="back">← My Games</span>
<div class="gi">
  <span class="tag">CO-OP READY · 2 PLAYERS</span>
  <h1 style="font-size:64px;margin-top:12px">Island Platformer</h1>
  <div class="facts"><span><b>World 3 · 34 stars</b>Shared save with Jordan</span><span><b>Build 0.3.0</b>Up to date</span><span><b>Xbox controller</b>Connected</span></div>
  <div class="acts"><a class="btn p lg">▶&nbsp; Host co-op</a><a class="btn lg">Play solo</a><a class="btn lg">Join a friend</a></div>
  <div class="sub">Solo plays your own save, with no sync and no room.</div>
</div>
<div class="more"><span>Controls</span><span>Saves</span><span>Mods</span><span>⋯</span></div>'''
page('3-game', 'games', game, game_css)

sheet_css = game_css + '''
.dim{position:absolute;inset:0;background:rgba(4,8,10,.35);z-index:5}
.sheet{position:absolute;z-index:6;right:0;top:0;bottom:0;width:470px;padding:34px 34px 30px;display:flex;flex-direction:column;
  background:rgba(28,38,44,.72);backdrop-filter:blur(34px) saturate(170%);border-left:1px solid rgba(255,255,255,.12);box-shadow:-30px 0 80px rgba(0,0,0,.4)}
.slots{display:flex;gap:14px;margin:22px 0 6px}
.slot{flex:1;display:flex;align-items:center;gap:11px}
.slot b{display:block;font-size:14px}.slot small{font-size:12px;color:var(--muted)}
.empty{width:40px;height:40px;border-radius:50%;border:1.5px dashed rgba(255,255,255,.3);display:grid;place-items:center;color:var(--faint)}
.lh{font-size:11px;font-weight:700;letter-spacing:.1em;text-transform:uppercase;color:var(--faint);margin:26px 0 8px}
.inv{display:flex;align-items:center;gap:13px;padding:11px 0;border-bottom:1px solid var(--line)}
.inv b{display:block;font-size:14.5px}.inv small{font-size:12px;color:var(--muted)}
.inv a{margin-left:auto;padding:8px 16px;border-radius:999px;font-size:12.5px;font-weight:800;background:rgba(255,255,255,.12)}
.inv a.sent{background:transparent;color:var(--mint);padding-right:0}
.opt{display:flex;justify-content:space-between;align-items:center;padding:12px 0;font-size:14px;border-bottom:1px solid var(--line)}
.opt span{color:var(--muted)}
.tg{width:38px;height:22px;border-radius:11px;background:var(--mint);position:relative}.tg::after{content:"";position:absolute;right:3px;top:3px;width:16px;height:16px;border-radius:50%;background:#fff}
'''
sheet = f'''<div class="dim"></div><div class="sheet">
  <div style="display:flex;justify-content:space-between;align-items:center"><h2 style="font-size:24px">Host co-op</h2><span class="faint" style="font-size:20px">✕</span></div>
  <div class="muted" style="font-size:13px;margin-top:6px">Island Platformer · room is open · friends only</div>
  <div class="slots"><div class="slot">{av("P", M, None, "l")}<div><b>You</b><small>P1 · host</small></div></div><div class="slot"><div class="empty">+</div><div><b class="muted">Player 2</b><small>Waiting for invite</small></div></div></div>
  <div class="lh">Invite · one tap</div>
  <div class="inv">{av("J", M, "", "l")}<div><b>Jordan</b><small>Online · shares your save</small></div><a class="sent">✓ Invited</a></div>
  <div class="inv">{av("M", C, "", "l")}<div><b>Mia</b><small>In a game</small></div><a>Invite</a></div>
  <div class="inv">{av("R", S, "a", "l")}<div><b>Riley</b><small>Away</small></div><a>Invite</a></div>
  <div class="inv" style="border:none">{av("K", A, "o", "l")}<div><b>Kai</b><small>Offline · gets a notification</small></div><a>Invite</a></div>
  <div class="lh">Room</div>
  <div class="opt">Save<span>Shared with Jordan · World 3 ▾</span></div>
  <div class="opt">Who can join<span>Friends ▾</span></div>
  <div class="opt" style="border:none">Sync save after playing<div class="tg"></div></div>
  <div style="margin-top:auto;display:flex;gap:10px"><a class="btn p lg" style="flex:1">Start when Jordan joins</a><a class="btn lg">Copy link</a></div>
</div>'''
page('4-host', 'games', game, sheet_css, sheet)
print('ok')
