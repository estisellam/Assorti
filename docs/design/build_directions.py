"""Generate the three Phase 3.5-direction design pages in docs/design/.

All three pages share the same markup and synthetic data so they can be compared
like-for-like; only the tokens and a few layout overrides differ per direction.

    python docs/design/build_directions.py

Each page is a standalone static HTML file (fonts from Google Fonts with system
fallbacks). Add ``?view=system|dashboard|wardrobe|review`` to show a single view.
"""

from __future__ import annotations

from pathlib import Path

OUT = Path(__file__).resolve().parent

# --------------------------------------------------------------------------- icons

ICONS = {
    "home": '<path d="M3 10.5 12 4l9 6.5V20a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z"/>',
    "hanger": '<path d="M10 5a2 2 0 1 1 2 2v2l8.6 6.7A1.5 1.5 0 0 1 19.7 18H4.3a1.5 1.5 0 0 1-.9-2.3L12 9"/>',
    "outfits": '<path d="M12 3l1.8 4.7 4.7 1.8-4.7 1.8L12 16l-1.8-4.7-4.7-1.8 4.7-1.8z"/><path d="M19 15l.7 1.8 1.8.7-1.8.7-.7 1.8-.7-1.8-1.8-.7 1.8-.7z"/>',
    "chat": '<path d="M4 5h16v11H9l-5 4z"/>',
    "search": '<circle cx="11" cy="11" r="6"/><path d="M20 20l-4.5-4.5"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "camera": '<path d="M4 8h3l2-3h6l2 3h3v11H4z"/><circle cx="12" cy="13" r="3.5"/>',
    "heart": '<path d="M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10z"/>',
    "arrow": '<path d="M5 12h14M13 6l6 6-6 6"/>',
    "chevron": '<path d="M6 9l6 6 6-6"/>',
    "x": '<path d="M6 6l12 12M18 6 6 18"/>',
    "cloud": '<path d="M7 18h10a4 4 0 0 0 .5-8A6 6 0 0 0 6 11a3.5 3.5 0 0 0 1 7z"/>',
    "shuffle": '<path d="M4 7h3l10 10h3M4 17h3l3-3M14 10l3-3h3M18 4l3 3-3 3M18 14l3 3-3 3"/>',
    "check": '<path d="M5 12l4 4 10-10"/>',
    "sliders": '<path d="M4 7h10M18 7h2M4 17h4M12 17h8"/><circle cx="16" cy="7" r="2"/><circle cx="10" cy="17" r="2"/>',
}


def icon(name: str, cls: str = "i") -> str:
    return (
        f'<svg class="{cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        f'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        f"{ICONS[name]}</svg>"
    )


# ------------------------------------------------------------ garment drawings
# Original flat garment silhouettes (viewBox 0 0 100 120), used instead of photos.

GARMENTS = {
    "coat": (
        "M30 14 L42 10 L50 24 L58 10 L70 14 L84 30 L82 66 L74 64 L74 110 L26 110 L26 64 L18 66 L16 30 Z",
        "M42 10 L46 52 M58 10 L54 52 M50 24 L50 110 M32 80 L42 80 M58 80 L68 80",
    ),
    "blouse": (
        "M32 16 L44 12 Q50 20 56 12 L68 16 L86 40 L78 48 L70 38 L70 94 L30 94 L30 38 L22 48 L14 40 Z",
        "M50 18 L50 94 M44 12 Q50 26 56 12",
    ),
    "skirt": (
        "M36 22 L64 22 L66 30 L80 104 L20 104 L34 30 Z",
        "M34 30 L66 30 M50 30 L50 104 M42 30 L36 104 M58 30 L64 104",
    ),
    "trousers": (
        "M32 12 L68 12 L72 108 L56 108 L50 44 L44 108 L28 108 Z",
        "M32 20 L68 20 M41 20 L40 30 M59 20 L60 30",
    ),
    "knit": (
        "M30 18 L42 14 Q50 22 58 14 L70 18 L88 54 L80 60 L70 42 L70 98 L30 98 L30 42 L20 60 L12 54 Z",
        "M30 90 L70 90 M36 90 L36 98 M44 90 L44 98 M52 90 L52 98 M60 90 L60 98 M42 14 Q50 26 58 14",
    ),
    "loafer": (
        "M12 80 Q12 66 26 64 L46 62 Q62 60 72 70 L88 76 Q94 81 89 87 L17 87 Q12 86 12 80 Z",
        "M40 63 Q48 72 62 66 M17 87 L89 87",
    ),
    "dress": (
        "M41 10 L45 10 L47 22 L53 22 L55 10 L59 10 L62 30 L58 46 L78 110 L22 110 L42 46 L38 30 Z",
        "M42 46 L58 46 M50 46 L48 110",
    ),
    "tote": (
        "M22 46 L78 46 L74 102 L26 102 Z",
        "M36 46 Q36 22 50 22 Q64 22 64 46 M22 56 L78 56",
    ),
}


def garment(kind: str, color: str, cls: str = "g") -> str:
    body, detail = GARMENTS[kind]
    return (
        f'<svg class="{cls}" viewBox="0 0 100 120" aria-hidden="true">'
        f'<path d="{body}" fill="{color}" stroke="rgba(0,0,0,.14)" stroke-width=".8"/>'
        f'<path d="{detail}" fill="none" stroke="rgba(0,0,0,.16)" stroke-width="1.2" '
        f'stroke-linecap="round"/></svg>'
    )


# ---------------------------------------------------------------- synthetic data

ITEMS = [
    # name, category line, kind, fill, flags
    ("Camel wool coat", "Outerwear · Camel", "coat", "#c4a07a", ""),
    ("Ivory silk blouse", "Tops · Ivory", "blouse", "#efe6d6", ""),
    ("Denim A-line midi skirt", "Skirts · Mid blue", "skirt", "#6f88a8", "review"),
    ("Black tailored trousers", "Bottoms · Black", "trousers", "#2b2a29", "fav"),
    ("Navy cashmere knit", "Knitwear · Navy", "knit", "#3a4560", ""),
    ("Brown leather loafers", "Shoes · Chocolate", "loafer", "#5a3a2a", "fav"),
    ("Sage slip dress", "Dresses · Sage", "dress", "#9fae94", ""),
    ("Cognac leather tote", "Bags · Cognac", "tote", "#a5643a", ""),
]
LOOK = [0, 1, 3, 5]  # coat, blouse, trousers, loafers
RECENT = [2, 7, 6, 4, 1, 0]


def item_card(idx: int) -> str:
    name, sub, kind, fill, flag = ITEMS[idx]
    badge = '<span class="badge">Needs review</span>' if flag == "review" else ""
    fav = " on" if flag == "fav" else ""
    return f"""
      <article class="item">
        <div class="ph">{garment(kind, fill)}{badge}
          <button class="fav{fav}" aria-label="Favorite">{icon("heart")}</button>
        </div>
        <div class="meta"><div class="name">{name}</div><div class="sub">{sub}</div></div>
      </article>"""


# ----------------------------------------------------------------------- chrome

NAV = [("home", "Home"), ("hanger", "Wardrobe"), ("outfits", "Outfits"), ("chat", "Adèle")]


def shell(active: str, inner: str) -> str:
    links = "".join(
        f'<a class="{"on" if label == active else ""}" href="#">{icon(ic)}<span>{label}</span></a>'
        for ic, label in NAV
    )
    return f"""
  <div class="app">
    <aside class="side">
      <div class="brand">Assorté</div>
      <nav class="nav">{links}</nav>
      <a class="me" href="#">
        <span class="avatar">C</span>
        <span class="me-text"><span class="me-name">Claire Martin</span><span class="me-link">View profile</span></span>
      </a>
    </aside>
    <header class="topbar"><div class="brand">Assorté</div><span class="avatar">C</span></header>
    <main class="main">{inner}</main>
    <nav class="tabbar">{links}</nav>
  </div>"""


# ------------------------------------------------------------------------ views

def dashboard() -> str:
    look = "".join(
        f'<div class="look-tile">{garment(ITEMS[i][2], ITEMS[i][3])}<span>{ITEMS[i][0]}</span></div>'
        for i in LOOK
    )
    recent = "".join(item_card(i) for i in RECENT)
    return shell("Home", f"""
      <div class="page-head">
        <div><p class="eyebrow">Sunday 22 November</p><h1 class="title">Good morning, Claire</h1></div>
        <p class="stats">48 pieces <span>·</span> 12 outfits</p>
      </div>
      <div class="dash">
        <section class="card look">
          <div class="card-head">
            <h2 class="section">Today’s look</h2>
            <span class="weather">{icon("cloud")} 11° · light rain</span>
          </div>
          <div class="look-items">{look}</div>
          <p class="note"><span class="note-who">Adèle</span> Layer the camel coat over silk for a soft contrast — the loafers stay comfortable if it keeps raining.</p>
          <div class="actions">
            <button class="btn btn-primary">{icon("check")}Wear today</button>
            <button class="btn btn-secondary">{icon("shuffle")}Another idea</button>
          </div>
        </section>
        <div class="stack">
          <section class="card quick">
            <h2 class="section">Add a piece</h2>
            <div class="drop">
              <span class="drop-icon">{icon("camera")}</span>
              <div><div class="drop-title">Add from a photo</div><div class="drop-sub">We’ll fill in the details for you</div></div>
            </div>
            <a class="link" href="#">Add without a photo</a>
          </section>
          <a class="card todo" href="#">
            <span class="todo-count">3</span>
            <span class="todo-text"><strong>Pieces to review</strong><span>Check the details we suggested</span></span>
            {icon("arrow")}
          </a>
          <section class="card ask">
            <h2 class="section">Ask Adèle</h2>
            <div class="ask-input">What should I wear to…{icon("arrow")}</div>
            <div class="chips"><span class="chip">Dinner on Friday</span><span class="chip">3 days in Rome</span></div>
          </section>
        </div>
        <section class="recent">
          <div class="card-head"><h2 class="section">Recently added</h2><a class="link" href="#">View wardrobe {icon("arrow")}</a></div>
          <div class="recent-row">{recent}</div>
        </section>
      </div>""")


CATEGORIES = ["All", "Tops", "Bottoms", "Skirts", "Dresses", "Knitwear", "Outerwear", "Shoes", "Bags"]


def wardrobe(inner_only: bool = False) -> str:
    tabs = "".join(f'<span class="tab{" on" if c == "All" else ""}">{c}</span>' for c in CATEGORIES)
    cards = "".join(item_card(i) for i in range(len(ITEMS)))
    inner = f"""
      <div class="page-head">
        <div><h1 class="title">Wardrobe</h1><p class="eyebrow">48 pieces</p></div>
        <button class="btn btn-primary">{icon("plus")}Add piece</button>
      </div>
      <div class="toolbar">
        <div class="search">{icon("search")}<span>Search your wardrobe</span></div>
        <button class="btn btn-secondary btn-sm">{icon("sliders")}Filter</button>
        <span class="sort">Recently added {icon("chevron")}</span>
      </div>
      <div class="tabs">{tabs}</div>
      <div class="grid">{cards}</div>"""
    return inner if inner_only else shell("Wardrobe", inner)


def chip_row(values: list[str], on: set[str]) -> str:
    return "".join(
        f'<span class="chip{" on" if v in on else ""}">{icon("check") if v in on else ""}{v}</span>'
        for v in values
    )


def review() -> str:
    swatches = [("Mid blue", "#6f88a8"), ("Ivory", "#efe6d6"), ("Navy", "#3a4560"), ("Black", "#2b2a29")]
    secondary = "".join(
        f'<span class="chip{" on" if n == "Ivory" else ""}"><span class="swatch" style="background:{c}"></span>{n}</span>'
        for n, c in swatches
    )

    def field(label: str, value: str, hint: str = "", wide: bool = False) -> str:
        h = f'<p class="hint"><span class="dot"></span>{hint}</p>' if hint else ""
        return (
            f'<div class="field{" wide" if wide else ""}"><label>{label}</label>'
            f'<div class="control"><span>{value}</span>{icon("chevron")}</div>{h}</div>'
        )

    return shell("Wardrobe", f"""
      <div class="stage">
        <div class="stage-bg">{wardrobe(inner_only=True)}</div>
        <div class="scrim"></div>
        <div class="modal" role="dialog" aria-label="Review garment">
          <div class="photo">
            <span class="status">{icon("check")}Analysis complete</span>
            {garment("skirt", "#6f88a8", "g big")}
            <button class="btn btn-ghost btn-sm">Replace photo</button>
          </div>
          <div class="form">
            <div class="mhead">
              <div><h2 class="modal-title">Review details</h2>
              <p class="muted">We filled these in from your photo. Change anything that looks off.</p></div>
              <button class="close" aria-label="Close">{icon("x")}</button>
            </div>
            <div class="field wide"><label>Name</label><div class="control input"><span>Denim A-line midi skirt</span></div></div>
            <div class="fields">
              {field("Category", "Skirt")}
              {field("Type", "Midi skirt")}
              {field("Silhouette", "A-line")}
              {field("Material", "Denim", "Not sure — please check")}
              <div class="field"><label>Main color</label><div class="control"><span><span class="swatch" style="background:#6f88a8"></span> Mid blue</span>{icon("chevron")}</div></div>
              {field("Formality", "Casual")}
            </div>
            <div class="field wide"><label>Other colors</label><div class="chips">{secondary}</div></div>
            <div class="field wide"><label>Seasons</label><div class="chips">{chip_row(["Spring", "Summer", "Autumn", "Winter"], {"Spring", "Autumn"})}</div></div>
            <div class="field wide"><label>Occasions</label><div class="chips">{chip_row(["Everyday", "Work", "Weekend", "Evening", "Travel"], {"Everyday", "Weekend"})}</div></div>
          </div>
          <div class="mfoot">
            <button class="btn btn-ghost">Cancel</button>
            <button class="btn btn-primary">Save to wardrobe</button>
          </div>
        </div>
      </div>""")


# ---------------------------------------------------------------- system sheet

def system(d: dict) -> str:
    swatches = "".join(
        f'<div class="sw"><span class="sw-chip" style="background:{hexv}"></span>'
        f'<span class="sw-name">{name}</span><span class="sw-hex">{hexv}</span></div>'
        for name, hexv in d["palette"]
    )
    scale = "".join(
        f'<div class="ts"><span class="ts-meta">{label}<br>{spec}</span><span class="ts-sample {cls}">{sample}</span></div>'
        for label, spec, cls, sample in d["type"]
    )
    spaces = "".join(
        f'<div class="sp"><span class="sp-bar" style="width:{v}px"></span><span>{v}px</span></div>'
        for v in (4, 8, 12, 16, 24, 32, 48, 64)
    )
    return f"""
  <div class="sys">
    <header class="sys-head">
      <p class="eyebrow">Direction {d["letter"]}</p>
      <h1 class="title">{d["name"]}</h1>
      <p class="lede">{d["mood"]}</p>
    </header>
    <section class="sys-block"><h2 class="section">Palette</h2><div class="sws">{swatches}</div></section>
    <section class="sys-block"><h2 class="section">Type scale</h2><p class="muted small">{d["fonts"]}</p><div class="tss">{scale}</div></section>
    <div class="sys-two">
      <section class="sys-block"><h2 class="section">Spacing</h2><div class="sps">{spaces}</div>
        <p class="muted small">{d["shape"]}</p></section>
      <section class="sys-block"><h2 class="section">Components</h2>
        <div class="comp">
          <button class="btn btn-primary">Save to wardrobe</button>
          <button class="btn btn-secondary">Another idea</button>
          <button class="btn btn-ghost">Cancel</button>
          <button class="btn btn-secondary btn-sm">{icon("sliders")}Filter</button>
        </div>
        <div class="comp">
          <div class="field" style="flex:1;min-width:200px"><label>Name</label><div class="control input"><span>Ivory silk blouse</span></div></div>
          <div class="field" style="flex:1;min-width:160px"><label>Category</label><div class="control"><span>Top</span>{icon("chevron")}</div></div>
        </div>
        <div class="comp chips">{chip_row(["Everyday", "Work", "Evening"], {"Work"})}<span class="badge static">Needs review</span></div>
        <div class="toast">{icon("check")}Saved to your wardrobe</div>
      </section>
    </div>
  </div>"""


# --------------------------------------------------------------------- base CSS

BASE_CSS = """
*{box-sizing:border-box;margin:0;padding:0}
html{-webkit-text-size-adjust:100%}
body{background:var(--bg);color:var(--text);font:400 15px/1.55 var(--font-body);-webkit-font-smoothing:antialiased;text-rendering:optimizeLegibility}
a{color:inherit;text-decoration:none}
button{font:inherit;color:inherit;background:none;border:0;cursor:pointer}
.i{width:18px;height:18px;flex:none}
.muted{color:var(--muted)} .small{font-size:13px}
.eyebrow{font-size:13px;color:var(--muted)}
.title{font-family:var(--font-display);font-weight:var(--display-weight);font-size:var(--fs-title);line-height:1.15;letter-spacing:var(--display-tracking)}
.section{font-family:var(--font-section);font-weight:var(--section-weight);font-size:var(--fs-section);line-height:1.3;letter-spacing:var(--section-tracking)}

/* buttons */
.btn{height:40px;padding:0 18px;border-radius:var(--r-control);font-size:14px;font-weight:500;display:inline-flex;align-items:center;justify-content:center;gap:8px;border:1px solid transparent;white-space:nowrap;transition:background .15s,border-color .15s}
.btn .i{width:16px;height:16px}
.btn-primary{background:var(--primary-bg);color:var(--primary-ink)}
.btn-secondary{border-color:var(--line-strong);color:var(--text);background:var(--secondary-bg)}
.btn-ghost{color:var(--muted)}
.btn-sm{height:34px;padding:0 12px;font-size:13px}
.link{display:inline-flex;align-items:center;gap:6px;font-size:14px;color:var(--link)}
.link .i{width:15px;height:15px}

/* card */
.card{background:var(--surface);border:1px solid var(--card-line);border-radius:var(--r-card);box-shadow:var(--shadow-card)}
.card-head{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:18px}

/* app shell */
.app{display:grid;grid-template-columns:232px minmax(0,1fr);min-height:100vh}
.side{grid-row:1/span 2;position:relative;align-self:stretch;min-height:100vh;display:flex;flex-direction:column;gap:32px;padding:28px 18px 24px;border-right:1px solid var(--line);background:var(--side-bg)}
.brand{font-family:var(--font-display);font-weight:var(--brand-weight);font-size:22px;letter-spacing:var(--display-tracking);padding:0 10px}
.nav{display:flex;flex-direction:column;gap:2px}
.nav a{display:flex;align-items:center;gap:12px;padding:9px 10px;border-radius:var(--r-control);font-size:14px;color:var(--muted)}
.nav a.on{background:var(--nav-on-bg);color:var(--text)}
.me{margin-top:auto;display:flex;align-items:center;gap:12px;padding:8px 10px;border-radius:var(--r-control)}
.avatar{width:34px;height:34px;flex:none;border-radius:50%;display:grid;place-items:center;background:var(--accent-soft);color:var(--accent-ink-soft);font-size:14px;font-weight:500}
.me-text{display:flex;flex-direction:column;min-width:0;line-height:1.3}
.me-name{font-size:14px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.me-link{font-size:12px;color:var(--muted)}
.topbar,.tabbar{display:none}
.main{padding:44px 48px 72px;width:100%;max-width:1200px}
.page-head{display:flex;align-items:flex-end;justify-content:space-between;gap:16px;margin-bottom:28px}
.page-head .eyebrow{margin-bottom:4px}
.page-head .title + .eyebrow{margin:4px 0 0}
.stats{font-size:14px;color:var(--muted)} .stats span{margin:0 6px;color:var(--faint)}

/* dashboard */
.dash{display:grid;grid-template-columns:minmax(0,1.65fr) minmax(280px,1fr);gap:24px;align-items:start}
.look{padding:28px}
.weather{display:inline-flex;align-items:center;gap:6px;font-size:13px;color:var(--muted)}
.weather .i{width:16px;height:16px}
.look-items{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}
.look-tile{display:flex;flex-direction:column;gap:8px;font-size:12.5px;color:var(--muted)}
.look-tile svg{display:block;width:100%;aspect-ratio:4/5;padding:18%;background:var(--tile);border-radius:var(--r-tile)}
.note{margin:22px 0 22px;padding:14px 16px;border-radius:var(--r-control);background:var(--note-bg);font-size:14px;color:var(--text-soft);line-height:1.55}
.note-who{display:block;font-size:12.5px;color:var(--accent-text);margin-bottom:2px;font-weight:500}
.actions{display:flex;gap:10px;flex-wrap:wrap}
.stack{display:flex;flex-direction:column;gap:16px}
.quick{padding:22px}
.quick .section{margin-bottom:14px}
.drop{display:flex;align-items:center;gap:14px;padding:16px;border:1px dashed var(--line-strong);border-radius:var(--r-control);background:var(--drop-bg);margin-bottom:12px}
.drop-icon{width:40px;height:40px;border-radius:50%;display:grid;place-items:center;background:var(--accent-soft);color:var(--accent-ink-soft)}
.drop-title{font-size:14px;font-weight:500} .drop-sub{font-size:13px;color:var(--muted)}
.todo{display:flex;align-items:center;gap:14px;padding:16px 20px}
.todo-count{width:32px;height:32px;border-radius:50%;display:grid;place-items:center;background:var(--accent-soft);color:var(--accent-ink-soft);font-size:14px;font-weight:600}
.todo-text{display:flex;flex-direction:column;flex:1;font-size:13px;color:var(--muted)} .todo-text strong{font-size:14px;font-weight:500;color:var(--text)}
.todo > .i{color:var(--faint)}
.ask{padding:22px}
.ask .section{margin-bottom:12px}
.ask-input{display:flex;justify-content:space-between;align-items:center;height:40px;padding:0 12px;border:1px solid var(--line-strong);border-radius:var(--r-control);background:var(--input-bg);font-size:14px;color:var(--faint);margin-bottom:10px}
.recent{grid-column:1/-1;margin-top:12px}
.recent-row{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:16px}

/* chips & badges */
.chips{display:flex;flex-wrap:wrap;gap:6px}
.chip{height:30px;padding:0 12px;border:1px solid var(--line-strong);border-radius:var(--r-pill);font-size:13px;display:inline-flex;align-items:center;gap:6px;color:var(--text-soft);background:var(--chip-bg)}
.chip .i{width:14px;height:14px}
.chip.on{background:var(--chip-on-bg);color:var(--chip-on-ink);border-color:var(--chip-on-bg)}
.badge{position:absolute;left:10px;bottom:10px;font-size:12px;padding:3px 9px;border-radius:var(--r-pill);background:var(--badge-bg);color:var(--badge-ink);font-weight:500}
.badge.static{position:static}
.swatch{display:inline-block;width:12px;height:12px;border-radius:50%;box-shadow:inset 0 0 0 1px rgba(0,0,0,.12);vertical-align:-1px}

/* wardrobe */
.toolbar{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:16px}
.search{display:flex;align-items:center;gap:8px;flex:1;min-width:200px;max-width:340px;height:40px;padding:0 12px;border:1px solid var(--line-strong);border-radius:var(--r-control);background:var(--input-bg);font-size:14px;color:var(--faint)}
.search .i{width:16px;height:16px}
.sort{margin-left:auto;display:inline-flex;align-items:center;gap:4px;font-size:13px;color:var(--muted)} .sort .i{width:15px;height:15px}
.tabs{display:flex;gap:4px;overflow-x:auto;scrollbar-width:none;margin-bottom:24px;padding-bottom:2px}
.tab{padding:6px 12px;border-radius:var(--r-pill);font-size:13.5px;color:var(--muted);white-space:nowrap}
.tab.on{background:var(--tab-on-bg);color:var(--tab-on-ink)}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(196px,1fr));gap:28px 20px}
.item .ph{position:relative;aspect-ratio:4/5;border-radius:var(--r-tile);background:var(--tile);display:grid;place-items:center;overflow:hidden;border:1px solid var(--tile-line)}
.item .g{width:58%;height:auto}
.g > path:first-child,.look-tile svg > path:first-child{stroke:var(--garment-edge)}
.fav{position:absolute;top:10px;right:10px;width:30px;height:30px;border-radius:50%;display:grid;place-items:center;background:var(--fav-bg);color:var(--muted)}
.fav .i{width:15px;height:15px}
.fav.on{color:var(--accent)} .fav.on path{fill:currentColor}
.item .meta{padding:10px 2px 0}
.item .name{font-size:14px;font-weight:500;line-height:1.35}
.item .sub{font-size:13px;color:var(--muted)}

/* review modal */
.stage{position:relative;min-height:880px;margin:-44px -48px -72px;padding:44px 48px;overflow:hidden}
.stage-bg{opacity:.9;pointer-events:none}
.scrim{position:absolute;inset:0;background:var(--scrim);backdrop-filter:blur(2px)}
.modal{position:absolute;left:50%;top:48px;transform:translateX(-50%);width:min(920px,calc(100% - 64px));display:grid;grid-template-columns:320px minmax(0,1fr);grid-template-rows:1fr auto;background:var(--modal-bg);border:1px solid var(--modal-line);border-radius:var(--r-modal);box-shadow:var(--shadow-modal);overflow:hidden}
.photo{grid-row:1/span 2;position:relative;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:20px;padding:56px 24px 24px;background:var(--tile)}
.photo .big{width:72%}
.status{position:absolute;top:16px;left:16px;display:inline-flex;align-items:center;gap:6px;padding:4px 10px;border-radius:var(--r-pill);font-size:12.5px;background:var(--status-bg);color:var(--status-ink)}
.status .i{width:14px;height:14px}
.form{padding:26px 30px 8px;display:flex;flex-direction:column;gap:16px;max-height:680px;overflow:auto}
.mhead{display:flex;justify-content:space-between;gap:16px;align-items:flex-start}
.modal-title{font-family:var(--font-display);font-weight:var(--display-weight);font-size:var(--fs-modal);letter-spacing:var(--display-tracking);line-height:1.2;margin-bottom:4px}
.mhead .muted{font-size:14px}
.close{width:32px;height:32px;border-radius:50%;display:grid;place-items:center;color:var(--muted);flex:none}
.fields{display:grid;grid-template-columns:1fr 1fr;gap:14px 16px}
.field label{display:block;font-size:13px;color:var(--muted);margin-bottom:6px}
.control{display:flex;align-items:center;justify-content:space-between;gap:8px;height:40px;padding:0 12px;border:1px solid var(--line-strong);border-radius:var(--r-control);background:var(--input-bg);font-size:14px}
.control .i{width:16px;height:16px;color:var(--faint)}
.hint{display:flex;align-items:center;gap:6px;margin-top:6px;font-size:12.5px;color:var(--warn-text)}
.dot{width:6px;height:6px;border-radius:50%;background:var(--warn)}
.mfoot{display:flex;justify-content:flex-end;gap:10px;padding:16px 30px;border-top:1px solid var(--line)}

/* system sheet */
.sys{max-width:1200px;margin:0 auto;padding:56px 48px 40px}
.sys-head{max-width:720px;margin-bottom:40px}
.sys-head .eyebrow{margin-bottom:6px}
.lede{margin-top:12px;font-size:16px;color:var(--text-soft);line-height:1.6}
.sys-block{margin-bottom:40px}
.sys-block > .section{margin-bottom:16px}
.sws{display:grid;grid-template-columns:repeat(auto-fill,minmax(130px,1fr));gap:14px}
.sw{display:flex;flex-direction:column;gap:2px;font-size:13px}
.sw-chip{height:64px;border-radius:var(--r-control);border:1px solid var(--line);margin-bottom:8px}
.sw-hex{color:var(--muted);font-variant-numeric:tabular-nums}
.tss{display:flex;flex-direction:column;border-top:1px solid var(--line);margin-top:12px}
.ts{display:grid;grid-template-columns:150px 1fr;gap:20px;align-items:baseline;padding:14px 0;border-bottom:1px solid var(--line)}
.ts-meta{font-size:12px;color:var(--muted);line-height:1.4}
.t-display{font-family:var(--font-display);font-weight:var(--display-weight);font-size:var(--fs-title);letter-spacing:var(--display-tracking)}
.t-modal{font-family:var(--font-display);font-weight:var(--display-weight);font-size:var(--fs-modal);letter-spacing:var(--display-tracking)}
.t-section{font-family:var(--font-section);font-weight:var(--section-weight);font-size:var(--fs-section);letter-spacing:var(--section-tracking)}
.t-body{font-size:15px} .t-small{font-size:13px;color:var(--muted)} .t-label{font-size:12.5px;font-weight:500}
.sys-two{display:grid;grid-template-columns:1fr 1.4fr;gap:48px}
.sps{display:flex;flex-direction:column;gap:8px;margin-bottom:16px}
.sp{display:flex;align-items:center;gap:12px;font-size:12px;color:var(--muted)}
.sp-bar{height:10px;border-radius:2px;background:var(--accent-soft-strong)}
.comp{display:flex;flex-wrap:wrap;gap:10px;align-items:flex-end;margin-bottom:16px}
.toast{display:inline-flex;align-items:center;gap:8px;padding:10px 16px;border-radius:var(--r-control);background:var(--toast-bg);color:var(--toast-ink);font-size:14px;box-shadow:var(--shadow-modal)}
.toast .i{width:16px;height:16px}

/* single-view mode (?view=...) and stacked doc mode */
.view{display:block}
.view + .view{border-top:1px solid var(--line)}
.view-label{display:block;padding:14px 48px;font-size:12.5px;color:var(--muted);background:var(--side-bg);border-bottom:1px solid var(--line)}
body.single .view{display:none} body.single .view.active{display:block} body.single .view-label{display:none}
body.single .view + .view{border-top:0}
/* full-page captures: dock the phone tab bar at the end instead of mid-image */
body.single .tabbar{position:static}
/* the modal scrim also dims the app chrome */
[data-view=review] .side::after,[data-view=review] .topbar::after{content:"";position:absolute;inset:0;background:var(--scrim);backdrop-filter:blur(2px)}
[data-view=review] .topbar{position:relative}

/* tablet */
@media (max-width:1100px){
  .dash{grid-template-columns:minmax(0,1fr)}
  .recent-row{grid-template-columns:repeat(3,minmax(0,1fr))}
  .sys-two{grid-template-columns:1fr}
}

/* phone */
@media (max-width:760px){
  body{font-size:15px}
  .app{grid-template-columns:minmax(0,1fr)}
  .side{display:none}
  .topbar{display:flex;align-items:center;justify-content:space-between;padding:12px 16px;border-bottom:1px solid var(--line);background:var(--bg);position:sticky;top:0;z-index:5}
  .topbar .brand{padding:0;font-size:20px}
  .tabbar{display:flex;justify-content:space-around;position:sticky;bottom:0;z-index:5;padding:8px 8px 14px;background:var(--tabbar-bg);border-top:1px solid var(--line);backdrop-filter:blur(12px)}
  .tabbar a{display:flex;flex-direction:column;align-items:center;gap:3px;font-size:11.5px;color:var(--muted);padding:4px 10px}
  .tabbar a.on{color:var(--text)}
  .tabbar .i{width:20px;height:20px}
  .main{padding:20px 16px 32px}
  .page-head{flex-wrap:wrap;align-items:flex-end;margin-bottom:20px}
  .title{font-size:var(--fs-title-phone)}
  .look{padding:20px}
  .look-items{grid-template-columns:repeat(4,minmax(0,1fr));gap:8px}
  .look-tile{font-size:11.5px}
  .look-tile span{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .card-head{margin-bottom:14px}
  .recent-row{display:flex;overflow-x:auto;gap:12px;scrollbar-width:none;margin-right:-16px;padding-right:16px}
  .recent-row .item{flex:0 0 132px}
  .grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:20px 12px}
  .search{max-width:none;flex-basis:100%}
  .sort{margin-left:auto}
  .tabs{margin-right:-16px;padding-right:16px}
  .stage{margin:-20px -16px -32px;padding:20px 16px;min-height:1340px}
  .modal{top:24px;left:0;transform:none;width:100%;grid-template-columns:1fr;grid-template-rows:auto;border-radius:var(--r-modal) var(--r-modal) 0 0;border-bottom:0}
  .photo{grid-row:auto;padding:52px 24px 16px;flex-direction:row;justify-content:center}
  .photo .big{width:132px}
  .photo .btn{position:absolute;right:12px;bottom:12px}
  .form{padding:20px 16px 8px;max-height:none}
  .fields{grid-template-columns:1fr 1fr;gap:12px}
  .mfoot{padding:14px 16px;position:sticky;bottom:0;background:var(--modal-bg)}
  .mfoot .btn-primary{flex:1}
  .sys{padding:32px 16px}
  .ts{grid-template-columns:1fr;gap:4px}
  .view-label{padding:12px 16px}
}
"""

# ------------------------------------------------------------------ directions

DIRECTIONS = [
    {
        "file": "direction-a-quiet-luxury.html",
        "letter": "A",
        "name": "Quiet luxury light",
        "mood": "Warm ivory paper, near-black ink and a single bronze accent. Serif headlines "
        "kept small and light, generous margins, soft tonal tiles instead of heavy cards — "
        "the calm of a well-run atelier.",
        "fonts_link": "family=Cormorant+Garamond:wght@500;600&family=Inter:wght@400;500;600",
        "fonts": "Headlines: Cormorant Garamond 500–600. Interface: Inter 400/500. Sentence case throughout.",
        "shape": "Radii: 8px controls, 14px cards, 10px image tiles, pill chips. Hairline borders, "
        "very soft shadows; elevation mostly from tone.",
        "palette": [
            ("Ivory (page)", "#F7F3EC"), ("Paper (cards)", "#FFFDF9"), ("Linen (tiles)", "#EFE8DC"),
            ("Hairline", "#E4DBCD"), ("Ink (text)", "#1D1B18"), ("Stone (muted)", "#6F675C"),
            ("Bronze (accent)", "#8A6642"), ("Bronze tint", "#F1E7D9"), ("Moss (success)", "#5E6B4E"),
            ("Clay (error)", "#A24A3C"),
        ],
        "type": [
            ("Page title", "Cormorant 34/1.15 · 600", "t-display", "Good morning, Claire"),
            ("Modal title", "Cormorant 26 · 600", "t-modal", "Review details"),
            ("Section", "Inter 16 · 500", "t-section", "Today’s look"),
            ("Body", "Inter 15/1.55 · 400", "t-body", "Layer the camel coat over silk for a soft contrast."),
            ("Label", "Inter 12.5 · 500", "t-label", "Main color"),
            ("Small / meta", "Inter 13 · 400", "t-small", "Outerwear · Camel"),
        ],
        "css": """
:root{
  --font-display:"Cormorant Garamond",Georgia,"Times New Roman",serif;
  --font-body:Inter,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;
  --font-section:var(--font-body);
  --display-weight:600;--brand-weight:600;--display-tracking:0;--section-weight:500;--section-tracking:-.005em;
  --fs-title:34px;--fs-title-phone:28px;--fs-modal:26px;--fs-section:16px;
  --bg:#F7F3EC;--surface:#FFFDF9;--tile:#EFE8DC;--garment-edge:rgba(29,27,24,.14);--tile-line:transparent;--line:#E9E1D4;--line-strong:#DDD3C3;
  --text:#1D1B18;--text-soft:#3A362F;--muted:#6F675C;--faint:#9C9385;
  --accent:#8A6642;--accent-text:#8A6642;--accent-soft:#F1E7D9;--accent-soft-strong:#D9C4A7;--accent-ink-soft:#6E5032;
  --link:#6E5032;
  --primary-bg:#1D1B18;--primary-ink:#FFFDF9;--secondary-bg:transparent;
  --card-line:#ECE4D7;--shadow-card:0 1px 2px rgba(29,27,24,.03),0 6px 24px rgba(29,27,24,.04);
  --r-control:8px;--r-card:14px;--r-tile:10px;--r-modal:16px;--r-pill:999px;
  --side-bg:#F3EEE5;--nav-on-bg:#E9E1D3;
  --chip-bg:transparent;--chip-on-bg:#1D1B18;--chip-on-ink:#FFFDF9;
  --tab-on-bg:#1D1B18;--tab-on-ink:#FFFDF9;
  --badge-bg:#FFFDF9;--badge-ink:#8A6642;--fav-bg:rgba(255,253,249,.9);
  --note-bg:#F6F0E6;--drop-bg:#FBF8F2;--input-bg:#FFFDF9;
  --scrim:rgba(29,27,24,.32);--modal-bg:#FFFDF9;--modal-line:transparent;
  --shadow-modal:0 24px 80px rgba(29,27,24,.18);
  --status-bg:#FFFDF9;--status-ink:#5E6B4E;--warn:#B8873B;--warn-text:#8A6326;
  --tabbar-bg:rgba(247,243,236,.92);--toast-bg:#1D1B18;--toast-ink:#FFFDF9;
}
""",
    },
    {
        "file": "direction-b-refined-dark.html",
        "letter": "B",
        "name": "Refined dark",
        "mood": "Soft charcoal rather than black, with three clear elevation steps so cards and "
        "modals read instantly. Warm greige text, one champagne accent used sparingly — an "
        "evening boutique, not a void.",
        "fonts_link": "family=Newsreader:opsz,wght@6..72,400;6..72,500&family=Manrope:wght@400;500;600",
        "fonts": "Headlines: Newsreader 400–500 (optical sizing). Interface: Manrope 400/500. Sentence case throughout.",
        "shape": "Radii: 10px controls, 16px cards, 12px image tiles, pill chips. Elevation by surface "
        "lightness + a 1px top highlight; shadows only on modal and toast.",
        "palette": [
            ("Charcoal (page)", "#1B1A19"), ("Surface 1 (cards)", "#242321"), ("Surface 2 (tiles)", "#47433E"),
            ("Surface 3 (modal)", "#2A2826"), ("Hairline", "#3A3733"), ("Parchment (text)", "#F1ECE4"),
            ("Greige (muted)", "#B0A79B"), ("Champagne (accent)", "#D2B47C"), ("Sage (success)", "#9DB08C"),
            ("Rose clay (error)", "#D9846F"),
        ],
        "type": [
            ("Page title", "Newsreader 32/1.15 · 400", "t-display", "Good morning, Claire"),
            ("Modal title", "Newsreader 24 · 400", "t-modal", "Review details"),
            ("Section", "Manrope 15.5 · 600", "t-section", "Today’s look"),
            ("Body", "Manrope 15/1.55 · 400", "t-body", "Layer the camel coat over silk for a soft contrast."),
            ("Label", "Manrope 12.5 · 500", "t-label", "Main color"),
            ("Small / meta", "Manrope 13 · 400", "t-small", "Outerwear · Camel"),
        ],
        "css": """
:root{
  --font-display:Newsreader,Georgia,"Times New Roman",serif;
  --font-body:Manrope,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;
  --font-section:var(--font-body);
  --display-weight:400;--brand-weight:500;--display-tracking:-.01em;--section-weight:600;--section-tracking:0;
  --fs-title:32px;--fs-title-phone:27px;--fs-modal:24px;--fs-section:15.5px;
  --bg:#1B1A19;--surface:#242321;--tile:#47433E;--garment-edge:rgba(255,248,235,.22);--tile-line:rgba(255,248,235,.04);--line:#33302D;--line-strong:#45413C;
  --text:#F1ECE4;--text-soft:#DAD3C8;--muted:#B0A79B;--faint:#857D72;
  --accent:#D2B47C;--accent-text:#D2B47C;--accent-soft:rgba(210,180,124,.14);--accent-soft-strong:rgba(210,180,124,.45);--accent-ink-soft:#E3CA9B;
  --link:#E3CA9B;
  --primary-bg:#D2B47C;--primary-ink:#1B1A19;--secondary-bg:rgba(255,248,235,.03);
  --card-line:rgba(255,248,235,.06);--shadow-card:inset 0 1px 0 rgba(255,248,235,.04),0 1px 2px rgba(0,0,0,.2);
  --r-control:10px;--r-card:16px;--r-tile:12px;--r-modal:18px;--r-pill:999px;
  --side-bg:#201F1D;--nav-on-bg:#2E2C29;
  --chip-bg:transparent;--chip-on-bg:#F1ECE4;--chip-on-ink:#1B1A19;
  --tab-on-bg:#F1ECE4;--tab-on-ink:#1B1A19;
  --badge-bg:rgba(27,26,25,.82);--badge-ink:#E3CA9B;--fav-bg:rgba(27,26,25,.6);
  --note-bg:#2B2926;--drop-bg:rgba(255,248,235,.02);--input-bg:#1F1E1C;
  --scrim:rgba(10,9,8,.6);--modal-bg:#2A2826;--modal-line:rgba(255,248,235,.07);
  --shadow-modal:0 30px 90px rgba(0,0,0,.55);
  --status-bg:rgba(27,26,25,.75);--status-ink:#9DB08C;--warn:#D9A955;--warn-text:#E2BF80;
  --tabbar-bg:rgba(32,31,29,.92);--toast-bg:#F1ECE4;--toast-ink:#1B1A19;
}
""",
    },
    {
        "file": "direction-c-atelier-editorial.html",
        "letter": "C",
        "name": "Atelier editorial",
        "mood": "Gallery white and soft stone, a single deep bordeaux accent, crisp sans-serif "
        "type and near-square corners. Navigation moves to a slim top bar so the clothes get "
        "the full width — closer to a fashion magazine or a modern flagship store's site.",
        "fonts_link": "family=Inter+Tight:wght@500;600&family=Inter:wght@400;500;600",
        "fonts": "Headlines: Inter Tight 500–600, slightly tight tracking. Interface: Inter 400/500. Sentence case throughout.",
        "shape": "Radii: 4px controls and cards, 2px image tiles, 4px chips. No shadows on cards; "
        "structure from hairlines and whitespace. Top navigation on laptop.",
        "palette": [
            ("White (page)", "#FFFFFF"), ("Stone (tiles)", "#F3F2EF"), ("Mist (panels)", "#F8F7F5"),
            ("Hairline", "#E6E4E0"), ("Ink (text)", "#141414"), ("Graphite (muted)", "#5E5D5A"),
            ("Bordeaux (accent)", "#6E2637"), ("Bordeaux tint", "#F5EBED"), ("Forest (success)", "#3F6150"),
            ("Signal (error)", "#B23A3A"),
        ],
        "type": [
            ("Page title", "Inter Tight 30/1.15 · 600", "t-display", "Good morning, Claire"),
            ("Modal title", "Inter Tight 22 · 600", "t-modal", "Review details"),
            ("Section", "Inter Tight 16 · 600", "t-section", "Today’s look"),
            ("Body", "Inter 15/1.55 · 400", "t-body", "Layer the camel coat over silk for a soft contrast."),
            ("Label", "Inter 12.5 · 500", "t-label", "Main color"),
            ("Small / meta", "Inter 13 · 400", "t-small", "Outerwear · Camel"),
        ],
        "css": """
:root{
  --font-display:"Inter Tight",Inter,-apple-system,BlinkMacSystemFont,sans-serif;
  --font-body:Inter,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;
  --font-section:var(--font-display);
  --display-weight:600;--brand-weight:600;--display-tracking:-.02em;--section-weight:600;--section-tracking:-.01em;
  --fs-title:30px;--fs-title-phone:25px;--fs-modal:22px;--fs-section:16px;
  --bg:#FFFFFF;--surface:#FFFFFF;--tile:#F3F2EF;--garment-edge:rgba(20,20,20,.14);--tile-line:transparent;--line:#ECEAE6;--line-strong:#DEDBD6;
  --text:#141414;--text-soft:#2E2E2D;--muted:#5E5D5A;--faint:#8F8D89;
  --accent:#6E2637;--accent-text:#6E2637;--accent-soft:#F5EBED;--accent-soft-strong:#D7B3BB;--accent-ink-soft:#6E2637;
  --link:#141414;
  --primary-bg:#141414;--primary-ink:#FFFFFF;--secondary-bg:#FFFFFF;
  --card-line:#E6E4E0;--shadow-card:none;
  --r-control:4px;--r-card:4px;--r-tile:2px;--r-modal:6px;--r-pill:4px;
  --side-bg:#FFFFFF;--nav-on-bg:transparent;
  --chip-bg:#FFFFFF;--chip-on-bg:#141414;--chip-on-ink:#FFFFFF;
  --tab-on-bg:transparent;--tab-on-ink:#141414;
  --badge-bg:#6E2637;--badge-ink:#FFFFFF;--fav-bg:rgba(255,255,255,.92);
  --note-bg:#F8F7F5;--drop-bg:#F8F7F5;--input-bg:#FFFFFF;
  --scrim:rgba(20,20,20,.38);--modal-bg:#FFFFFF;--modal-line:transparent;
  --shadow-modal:0 20px 60px rgba(20,20,20,.16);
  --status-bg:#FFFFFF;--status-ink:#3F6150;--warn:#B07A2A;--warn-text:#8A5F1E;
  --tabbar-bg:rgba(255,255,255,.94);--toast-bg:#141414;--toast-ink:#FFFFFF;
}
/* top navigation instead of a sidebar */
@media (min-width:761px){
  .app{grid-template-columns:minmax(0,1fr)}
  .side{grid-row:auto;position:sticky;top:0;z-index:5;min-height:0;align-self:start;flex-direction:row;align-items:center;gap:40px;padding:0 48px;height:64px;border-right:0;border-bottom:1px solid var(--line)}
  .brand{padding:0;font-size:19px}
  .nav{flex-direction:row;gap:28px;height:100%}
  .nav a{padding:0;border-radius:0;height:100%;border-bottom:2px solid transparent;gap:8px}
  .nav a .i{display:none}
  .nav a.on{border-bottom-color:var(--text)}
  .me{margin:0 0 0 auto;padding:0}
  .main{margin:0 auto;max-width:1240px}
  .stage{margin-top:-44px}
}
.tab{border-radius:0;padding:6px 2px;margin-right:16px;border-bottom:1.5px solid transparent}
.tab.on{border-bottom-color:var(--text);font-weight:500}
.look{border:0;padding:0;background:transparent}
.look-items{gap:4px}
.look-tile svg{border-radius:0}
.look-tile span{padding:0 2px}
.dash .stack .card{background:var(--note-bg);border-color:transparent}
.item .meta{padding-top:12px}
.recent{border-top:1px solid var(--line);padding-top:28px;margin-top:20px}
""",
    },
]


def page(d: dict) -> str:
    views = [
        ("system", "Design system", system(d)),
        ("dashboard", "Dashboard", dashboard()),
        ("wardrobe", "Wardrobe", wardrobe()),
        ("review", "Garment review", review()),
    ]
    body = "".join(
        f'<section class="view" data-view="{key}"><span class="view-label">{d["letter"]} · {label}</span>{html}</section>'
        for key, label, html in views
    )
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Assorti — Direction {d["letter"]}: {d["name"]}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?{d["fonts_link"]}&display=swap" rel="stylesheet">
<!-- Generated by docs/design/build_directions.py — edit that file, not this one. Synthetic data only. -->
<style>{BASE_CSS}{d["css"]}</style>
</head>
<body>
{body}
<script>
  const view = new URLSearchParams(location.search).get("view");
  if (view) {{
    document.body.classList.add("single");
    document.querySelector(`[data-view="${{view}}"]`)?.classList.add("active");
  }}
</script>
</body>
</html>
"""


def index() -> str:
    links = "".join(
        f'<li><a href="{d["file"]}">Direction {d["letter"]} — {d["name"]}</a></li>' for d in DIRECTIONS
    )
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Assorti design directions</title>
<style>body{{font:16px/1.6 -apple-system,BlinkMacSystemFont,sans-serif;max-width:640px;margin:64px auto;padding:0 16px;color:#1d1b18;background:#faf8f4}}a{{color:#6e5032}}</style>
</head><body><h1>Assorti design directions</h1><p>Phase 3.5-direction. See DIRECTIONS.md for the comparison.</p><ul>{links}</ul>
<p>Append <code>?view=system</code>, <code>dashboard</code>, <code>wardrobe</code> or <code>review</code> to show one view.</p></body></html>
"""


if __name__ == "__main__":
    for d in DIRECTIONS:
        (OUT / d["file"]).write_text(page(d), encoding="utf-8")
    (OUT / "index.html").write_text(index(), encoding="utf-8")
    print("wrote", ", ".join(d["file"] for d in DIRECTIONS), "+ index.html")
