import Image from "next/image";

const games = [
  { id: "island", number: "01", name: "Yoshi’s Island", subtitle: "Two Yoshis · experimental co-op port", color: "island-art", status: "In development" },
  { id: "world", number: "02", name: "Super Mario World", subtitle: "Two players · native co-op port", color: "world-art", status: "In development" },
];

function Mark({ small = false }: { small?: boolean }) {
  return <span className={small ? "brand-mark small" : "brand-mark"}><Image src="/splitsync-mark.svg" alt="" fill sizes={small ? "34px" : "44px"} /></span>;
}

export default function Home() {
  return (
    <div className="site-shell">
      <div className="site-frame">
        <aside className="rail" aria-label="Primary navigation">
          <a className="rail-brand" href="#top" aria-label="SplitSync home"><Mark small /></a>
          <div className="rail-links">
            <a className="rail-link active" href="#top" aria-label="Home" title="Home"><span aria-hidden>⌂</span></a>
            <a className="rail-link" href="#games" aria-label="Games" title="Games"><span aria-hidden>▦</span></a>
            <a className="rail-link" href="#how" aria-label="How it works" title="How it works"><span aria-hidden>⌘</span></a>
          </div>
          <a className="rail-link rail-account" href="/account" aria-label="Account" title="Account"><span aria-hidden>◉</span></a>
        </aside>
        <main id="top">
          <header className="topbar">
            <div className="wordmark"><Mark small /><span>Split<span>Sync</span></span></div>
            <nav aria-label="Site navigation"><a href="#games">Games</a><a href="#how">How it works</a><a href="https://github.com/LemonSPY/yoshis-island-coop-online" target="_blank" rel="noreferrer">GitHub</a></nav>
            <a className="account-pill" href="/account"><span className="account-dot" /> Account</a>
          </header>

          <section className="hero" aria-labelledby="hero-title">
            <div className="hero-glow hero-glow-a" /><div className="hero-glow hero-glow-b" />
            <div className="hero-art" aria-hidden="true"><div className="art-orbit orbit-one"/><div className="art-orbit orbit-two"/><div className="art-core"><div className="art-cut art-cut-left"/><div className="art-cut art-cut-right"/></div><span className="art-star star-one">✦</span><span className="art-star star-two">✦</span><span className="art-star star-three">✦</span></div>
            <div className="hero-content">
              <div className="eyebrow"><span className="live-spark"/> BY LEMONSPY <span className="eyebrow-line"/> CO-OP, TOGETHER</div>
              <h1 id="hero-title">Two screens.<br/><em>One adventure.</em></h1>
              <p>SplitSync brings supported co-op game ports, rooms, saves, and updates into one place. Play on your own PC while your friend plays on theirs.</p>
              <div className="hero-actions"><a className="primary-button" href="#games"><span aria-hidden>▶</span> Explore games</a><a className="quiet-button" href="/account">Create account</a></div>
              <div className="hero-foot"><span className="foot-rule"/> PORTABLE CLIENT <span className="foot-separator">·</span> GAME PORTS IN DEVELOPMENT</div>
            </div>
            <div className="hero-side-note"><span>01 / 02</span><span className="vertical-rule"/> <span>PLAY YOUR WAY</span></div>
          </section>

          <section className="games-section" id="games">
            <div className="section-heading"><div><span className="section-kicker">THE LIBRARY</span><h2>Choose your world.</h2></div><p>Each title has its own co-op adapter and playtest status. Bring your own game files.</p></div>
            <div className="game-grid">{games.map((game) => <article className={`game-card ${game.color}`} key={game.id}>
              <div className="card-art" aria-hidden="true"><div className="card-sun"/><div className="card-hill hill-a"/><div className="card-hill hill-b"/></div>
              <div className="card-top"><span>{game.number} / GAME</span><span className="status-chip">{game.status}</span></div>
              <div className="card-bottom"><div><h3>{game.name}</h3><p>{game.subtitle}</p></div><span className="card-symbol" aria-hidden>↗</span></div>
            </article>)}</div>
            <p className="rom-note">SplitSync does not include ROMs or game assets. Online gameplay and cross-platform native builds are still being tested.</p>
          </section>

          <section className="flow-section" id="how"><div className="section-heading"><div><span className="section-kicker">THE IDEA</span><h2>Built for the whole session.</h2></div></div><div className="flow-grid"><div><span className="flow-icon">01</span><h3>Pick a game</h3><p>See supported ports, setup requirements, and what has actually been playtested.</p></div><div><span className="flow-icon">02</span><h3>Meet in a room</h3><p>Use compatible builds and distinct controls on each player’s PC.</p></div><div><span className="flow-icon">03</span><h3>Keep your progress</h3><p>Portable and Documents backups are planned, with account-based shared saves following service integration.</p></div></div></section>
          <footer><div className="wordmark"><Mark small/><span>Split<span>Sync</span></span></div><p>By LemonSPY · An independent co-op project. No games or ROMs are included.</p><a href="/privacy">Privacy</a><a href="https://github.com/LemonSPY/yoshis-island-coop-online" target="_blank" rel="noreferrer">Source on GitHub</a></footer>
        </main>
      </div>
    </div>
  );
}
