"""README cards: real app screenshots + the example vault in docs/spec, rendered as 1600x900 images.

Usage: python3 docs/ui/cards/build.py docs/spec/v0.1/examples/vault /tmp/cards docs/ui
       node docs/ui/cards/shoot.cjs /tmp/cards docs/ui/tour   (then move vault-* to docs/ui/vault)
"""
import html, json, math, random, re, sys
from pathlib import Path

VAULT = Path(sys.argv[1])
OUT = Path(sys.argv[2]); OUT.mkdir(exist_ok=True)
IMG = Path(sys.argv[3]).resolve().as_uri()  # folder with the app screenshots

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&family=JetBrains+Mono:wght@500&display=block');
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:1600px;height:900px;overflow:hidden}
body{font-family:Inter,system-ui,sans-serif;color:#e8eaf2;background:#0b0d15;position:relative;
 background-image:radial-gradient(900px 600px at 78% 45%,rgba(124,92,255,.20),transparent 70%),
 radial-gradient(700px 500px at 10% 100%,rgba(70,140,255,.10),transparent 70%),
 linear-gradient(rgba(255,255,255,.025) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,.025) 1px,transparent 1px);
 background-size:auto,auto,48px 48px,48px 48px}
.left{position:absolute;left:90px;top:0;bottom:0;width:560px;display:flex;flex-direction:column;justify-content:center}
.pill{align-self:flex-start;display:flex;align-items:center;gap:12px;border:1px solid rgba(255,255,255,.16);border-radius:999px;
 padding:10px 20px;font:500 15px 'JetBrains Mono',monospace;letter-spacing:.28em;color:#c9cde0;background:rgba(255,255,255,.03)}
.pill i{width:9px;height:9px;border-radius:50%;background:#3ddc84;box-shadow:0 0 10px #3ddc84}
h1{font-weight:800;font-size:68px;line-height:1.04;letter-spacing:-.035em;margin:30px 0 26px;color:#fff}
h1 b{background:linear-gradient(90deg,#7fb6ff,#b79bff);-webkit-background-clip:text;color:transparent}
p.cap{font-size:23px;line-height:1.5;color:#9aa2b8}
p.cap strong{color:#e8eaf2;font-weight:600}
.chips{display:flex;flex-wrap:wrap;gap:12px;margin-top:34px}
.chip{border:1px solid rgba(255,255,255,.14);background:rgba(255,255,255,.04);border-radius:10px;padding:10px 16px;font-size:17px;color:#d5d8e6}
.chip strong{color:#fff;font-weight:600}
.right{position:absolute;left:700px;right:60px;top:0;bottom:0;display:flex;align-items:center;justify-content:center}
.win{border-radius:16px;overflow:hidden;border:1px solid rgba(255,255,255,.14);
 box-shadow:0 40px 100px rgba(0,0,0,.6),0 0 0 1px rgba(0,0,0,.4),0 0 80px rgba(124,92,255,.18);background:#111}
.bar{height:34px;background:#1b1d26;display:flex;align-items:center;gap:8px;padding:0 14px;border-bottom:1px solid rgba(255,255,255,.07)}
.bar i{width:12px;height:12px;border-radius:50%;background:#ff5f57}.bar i:nth-child(2){background:#febc2e}.bar i:nth-child(3){background:#28c840}
.bar span{margin-left:14px;font-size:13px;color:#8d92a6}
.shot{display:block;width:840px}
.badge{position:absolute;font-size:16px;line-height:1.45;background:rgba(18,20,30,.92);border:1px solid rgba(255,255,255,.14);border-radius:14px;
 padding:14px 18px;box-shadow:0 20px 50px rgba(0,0,0,.5);color:#e8eaf2;backdrop-filter:blur(8px)}
.badge .k{font:500 12px 'JetBrains Mono',monospace;letter-spacing:.22em;color:#8e94aa;margin-bottom:6px;text-transform:uppercase}
.badge .k.g{color:#3ddc84}
/* obsidian-like window */
.ob{width:860px;height:640px;display:flex;background:#1e1e1e;font-size:15px;color:#dadada}
.ob .side{width:250px;background:#262626;border-right:1px solid #333;padding:14px 8px;font-size:14px;overflow:hidden}
.ob .vname{font-weight:600;color:#dadada;padding:4px 10px 12px;font-size:14px;display:flex;justify-content:space-between}
.ob .vname em{font-style:normal;color:#7a7a7a;font-size:12px}
.ob .it{padding:4px 10px;border-radius:5px;color:#bdbdbd;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ob .it.d{color:#dadada}.ob .it.d:before{content:'▾ ';color:#777;font-size:11px}
.ob .it.dc:before{content:'▸ ';color:#777;font-size:11px}
.ob .it.on{background:#3a3550;color:#fff}
.ob .main{flex:1;display:flex;flex-direction:column;min-width:0}
.ob .tabs{height:38px;background:#262626;display:flex;align-items:flex-end;padding:0 8px;border-bottom:1px solid #333}
.ob .tab{background:#1e1e1e;padding:9px 16px;border-radius:8px 8px 0 0;font-size:13px;color:#dadada;max-width:420px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ob .tab.off{background:transparent;color:#8a8a8a}
.ob .note{padding:22px 40px;overflow:hidden;flex:1;line-height:1.6}
.ob .title{font-size:26px;font-weight:700;color:#fff;margin-bottom:12px;letter-spacing:-.01em}
.ob .props{border-bottom:1px solid #333;padding-bottom:10px;margin-bottom:14px;font-size:13.5px}
.ob .props .h{color:#8a8a8a;font-size:12.5px;margin-bottom:4px}
.ob .props .r{display:flex;padding:2px 0}.ob .props .r>span:first-child{width:120px;color:#8a8a8a}
.ob .tag{display:inline-block;background:#3a3550;color:#b9a6ff;border-radius:10px;padding:0 8px;margin-right:4px;font-size:12.5px}
.ob h2{font-size:19px;color:#fff;margin:14px 0 4px}.ob h3{font-size:17px;color:#fff;margin:12px 0 2px}.ob h4{font-size:15px;color:#e0e0e0;margin:10px 0 0}
.ob ul{padding-left:20px;margin:2px 0}.ob li{margin:2px 0}
.ob blockquote{border-left:3px solid #7c5cff;padding:2px 12px;color:#bdbdbd;margin:6px 0;background:rgba(124,92,255,.06)}
.ob a{color:#a88bfa;text-decoration:none}.ob a.ext{color:#7fb6ff}
.ob strong{color:#fff}.ob code{background:#2c2c2c;padding:1px 5px;border-radius:4px;font-size:13px}
.ob .hl{background:rgba(255,206,84,.18);border-radius:3px}
"""

def page(name, body, extra=""):
    (OUT / f"{name}.html").write_text(f"<!doctype html><html><head><meta charset=utf-8><style>{CSS}{extra}</style></head><body>{body}</body></html>")

def left(pill, title, cap, chips):
    c = "".join(f'<div class="chip">{x}</div>' for x in chips)
    return f'<div class="left"><div class="pill"><i></i>{pill}</div><h1>{title}</h1><p class="cap">{cap}</p><div class="chips">{c}</div></div>'

def shot(img, label="localhost:8765", w=840):
    return f'<div class="win"><div class="bar"><i></i><i></i><i></i><span>{label}</span></div><img class="shot" style="width:{w}px" src="{IMG}/{img}"></div>'

# ---------- markdown subset -> obsidian-ish html ----------
def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r"\[\[([^\]|]+)\|([^\]]+)\]\]", r'<a>\2</a>', s)
    s = re.sub(r"\[\[([^\]]+)\]\]", r'<a>\1</a>', s)
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a class="ext">\1</a>', s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![*\w])\*(?!\s)(.+?)\*", r"<em>\1</em>", s)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = s.replace("(to verify)", '<span class="hl">(to verify)</span>')
    return s

def note_html(path, show_props=("type", "tags", "date", "report", "scenario", "pitch_secs")):
    t = path.read_text()
    props = {}
    if t.startswith("---"):
        fm, t = t[3:].split("\n---", 1)
        for line in fm.strip().splitlines():
            if ":" in line:
                k, v = line.split(":", 1); props[k.strip()] = v.strip().strip('"')
    out = []
    rows = []
    for k in show_props:
        if k in props and props[k]:
            v = props[k]
            if k == "tags":
                v = "".join(f'<span class="tag">#{x.strip()}</span>' for x in v.strip("[]").split(","))
            else:
                v = inline(v)
            rows.append(f'<div class="r"><span>{k}</span><span>{v}</span></div>')
    if rows:
        out.append(f'<div class="props"><div class="h">Properties</div>{"".join(rows)}</div>')
    inlist = False; quote = []
    def flushq():
        if quote: out.append("<blockquote>" + "<br>".join(quote) + "</blockquote>"); quote.clear()
    for line in t.strip().splitlines():
        if line.startswith(">"):
            body = line[1:].strip()
            if body: quote.append(inline(body))
            continue
        flushq()
        if line.startswith("- "):
            if not inlist: out.append("<ul>"); inlist = True
            out.append(f"<li>{inline(line[2:])}</li>"); continue
        if inlist: out.append("</ul>"); inlist = False
        m = re.match(r"(#{1,4}) (.*)", line)
        if m:
            n = len(m.group(1))
            out.append(f'<div class="title">{inline(m.group(2))}</div>' if n == 1 else f"<h{n}>{inline(m.group(2))}</h{n}>")
        elif line.strip():
            out.append(f"<p>{inline(line)}</p>")
    flushq()
    if inlist: out.append("</ul>")
    return "".join(out)

TREE = [("Stanley", None), ]
def tree(active, open_dirs):
    items = []
    def f(name, depth, on=False): items.append(f'<div class="it{" on" if on else ""}" style="padding-left:{10+depth*16}px">{name}</div>')
    def d(name, depth, op): items.append(f'<div class="it {"d" if op else "dc"}" style="padding-left:{10+depth*16}px">{name}</div>')
    for folder in ["Daily", "People", "Personas", "Pitch", "Reading"]:
        op = folder in open_dirs
        d(folder, 0, op)
        if not op: continue
        p = VAULT / folder
        for c in sorted(p.iterdir()):
            if c.is_dir():
                d(c.name, 1, False)
        for c in sorted(p.iterdir()):
            if c.suffix == ".md":
                f(c.stem, 1, c.stem == active)
    for top in ["Stanley Index", "Welcome to Stanley"]:
        f(top, 0, top == active)
    return "".join(items)

def obsidian(rel, open_dirs, other_tab=None, note_style=""):
    p = VAULT / rel
    tabs = f'<div class="tab">{html.escape(p.stem)}</div>' + (f'<div class="tab off">{html.escape(other_tab)}</div>' if other_tab else "")
    return (f'<div class="win"><div class="bar"><i></i><i></i><i></i><span>Obsidian · Stanley vault</span></div>'
            f'<div class="ob"><div class="side"><div class="vname">Stanley <em>vault</em></div>{tree(p.stem, open_dirs)}</div>'
            f'<div class="main"><div class="tabs">{tabs}</div><div class="note" style="{note_style}">{note_html(p)}</div></div></div></div>')

# ---------- product tour ----------
page("tour-1-talk", left("01 · TALK",
    "Talk it through.<br>It <b>remembers</b>.",
    "Hold <strong>Space</strong> and think out loud. Your twin answers in its own voice and brings back what you said last week.",
    ["🎙 Speech-to-text <strong>on your Mac</strong>", "🗣 Your own <strong>voice</strong>", "🧠 Memory in <strong>Obsidian</strong>"])
    + f'<div class="right">{shot("conversation.jpg")}</div>')

page("tour-2-read", left("02 · READ",
    "Say your take.<br>Get a <b>one-pager</b>.",
    "Read a report out loud. Stanley keeps <strong>your judgment</strong> apart from the source, flags what to verify, and writes the brief when you say <strong>Done reading</strong>.",
    ["✍️ <strong>My take</strong> vs. source", "⚠️ <strong>(to verify)</strong> flags", "📄 One-pager in <strong>one click</strong>"])
    + f'<div class="right">{shot("one-pager.jpg")}</div>')

page("tour-3-panel", left("03 · ASK THE PANEL",
    "Five views on<br><b>one question</b>.",
    "Policy, Capital, Academia, Worker and Student build on each other's view, so you see what a single answer hides. Say a name to pick who answers.",
    ["👥 <strong>5 personas</strong> built in", "➕ Add <strong>your own</strong>", "🔊 Each with <strong>its own voice</strong>"])
    + f'<div class="right">{shot("panel.jpg")}</div>')

page("tour-4-practice", left("04 · PRACTICE",
    "Pitch it before<br>the <b>meeting</b>.",
    "Present what you read to a simulated <strong>boss, client, interviewer or investor</strong>. Get your timing, your pace and one thing to change next time.",
    ["⏱ Pitch <strong>timing &amp; pace</strong>", "💬 Real <strong>follow-up questions</strong>", "📝 Feedback <strong>saved as a note</strong>"])
    + f'<div class="right">{obsidian("Pitch/2026-12-14 0836 Boss · Agentic Payments in SEA.md", ["Pitch", "Reading"])}</div>')

page("tour-5-yours", left("05 · MAKE IT YOURS",
    "Your character,<br>voice and <b>AI</b>.",
    "Drop any <strong>.vrm</strong> file on the page. Pick a voice per language. Run <strong>Claude</strong>, a local model through <strong>Ollama</strong>, or any OpenAI-compatible API.",
    ["🧍 Any <strong>VRM</strong> character", "🎙 phonon · Kokoro · <strong>yours</strong>", "🧠 Claude · Ollama · <strong>any API</strong>"])
    + f'<div class="right">{shot("characters.jpg")}</div>')

phone = """
.phone{position:relative;width:330px;height:714px;border-radius:46px;padding:12px;background:#05060a;border:2px solid #2a2d3a;
 box-shadow:0 40px 100px rgba(0,0,0,.65),0 0 90px rgba(124,92,255,.25)}
.phone img{width:100%;height:100%;object-fit:cover;object-position:top;border-radius:36px;display:block}
.phone:after{content:'';position:absolute;top:22px;left:50%;transform:translateX(-50%);width:96px;height:26px;border-radius:14px;background:#05060a}
"""
page("tour-6-phone", left("06 · ON THE GO",
    "The same twin,<br>on your <b>phone</b>.",
    "Open Stanley from your phone through <strong>a server you own</strong>. Your notes and recordings stay on your Mac. Nothing goes through ours.",
    ["📱 Works in the <strong>phone browser</strong>", "🔒 Your <strong>own server</strong>", "💻 Brain stays on <strong>your Mac</strong>"])
    + '<div class="right" style="gap:40px">'
      '<div class="phone"><img src="'+IMG+'/mobile.jpg"></div>'
      '<div style="display:flex;flex-direction:column;gap:18px;width:330px">'
      '<div class="badge" style="position:static"><div class="k g">● Phone</div>Hold to talk, read the reply, open the panel.</div>'
      '<div class="badge" style="position:static"><div class="k">Your server</div>A small droplet or Pi forwards to your Mac over an encrypted tunnel.</div>'
      '<div class="badge" style="position:static"><div class="k">Your Mac</div>Speech, voices, memory and the vault. Same notes as on the desktop.</div>'
      '</div></div>', phone)

# ---------- vault ----------
page("vault-1-reading", left("YOUR VAULT · READING",
    "Every read becomes<br><b>linked notes</b>.",
    "The report, your spoken notes, your takes and the panel's views, the one-pager and your practice: <strong>plain markdown</strong> in your own Obsidian vault.",
    ["📂 <strong>Reading/</strong> one folder per habit", "🔗 Everything <strong>[[linked]]</strong>", "🔍 Searched <strong>locally</strong> with qmd"])
    + f'<div class="right">{obsidian("Reading/Agentic Payments in SEA.md", ["Reading"], "Agentic Payments in SEA · One-pager", "font-size:14.5px")}</div>')

page("vault-2-spoken", left("YOUR VAULT · SPOKEN NOTES",
    "What you said,<br><b>organized</b>.",
    "Stanley sorts what you read aloud by the report's own sections and pulls <strong>your takes</strong> out on their own, with the time you said them.",
    ["🗂 By <strong>report section</strong>", "💡 <strong>My takes</strong> kept apart", "❓ Open <strong>questions to verify</strong>"])
    + f'<div class="right">{obsidian("Reading/Agentic Payments in SEA · Spoken notes.md", ["Reading"], None, "font-size:14.5px")}</div>')

page("vault-3-daily", left("YOUR VAULT · DAILY LOG",
    "One log a day.<br><b>Every word</b> kept.",
    "Each day gets a note with everything you said and heard, linked to what you were reading. A short <strong>day summary</strong> sits next to it.",
    ["📅 <strong>Daily/</strong> with prev / next", "🎙 Voice and typed, <strong>timestamped</strong>", "🧾 Audio deleted <strong>after 7 days</strong>"])
    + f'<div class="right">{obsidian("Daily/2026-12-14.md", ["Daily"], "2026-12-14 Day summary", "font-size:14px")}</div>')

# ---------- graph ----------
notes = {}
for p in VAULT.rglob("*.md"):
    if "_sources" in p.parts or "Personas" in p.parts or p.name == "README.md": continue
    notes[p.stem] = (p.relative_to(VAULT).parts[0] if len(p.relative_to(VAULT).parts) > 1 else "root", p.read_text())
nodes = {k: (v[0], k) for k, v in notes.items()}
edges = set()
for k, (folder, txt) in notes.items():
    for m in re.findall(r"\[\[([^\]|]+)", txt):
        if m in nodes and m != k: edges.add(tuple(sorted((k, m))))
SHORT = {"Agentic Payments in SEA · One-pager": "One-pager", "Agentic Payments in SEA · Spoken notes": "Spoken notes",
         "2026-12-14 Day summary": "Day summary", "2026-12-14 0836 Boss · Agentic Payments in SEA": "Practice · Boss",
         "Agentic Payments in SEA": "Agentic Payments in SEA"}
nodes = {k: (v[0], SHORT.get(k, k)) for k, v in nodes.items()}
names = list(nodes)
def layout(seed):
    global pos, deg
    random.seed(seed)
    pos = {n: [random.uniform(-1, 1), random.uniform(-1, 1)] for n in names}
    deg = {n: 0 for n in names}
    for a, b in edges: deg[a] += 1; deg[b] += 1
    for it in range(600):
        f = {n: [0.0, 0.0] for n in names}
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                dx = pos[a][0] - pos[b][0]; dy = pos[a][1] - pos[b][1]; d2 = dx * dx + dy * dy + 1e-4
                r = 0.05 / d2
                f[a][0] += dx * r; f[a][1] += dy * r; f[b][0] -= dx * r; f[b][1] -= dy * r
        for a, b in edges:
            dx = pos[a][0] - pos[b][0]; dy = pos[a][1] - pos[b][1]; d = math.hypot(dx, dy) + 1e-6
            k = (d - 0.55) * 0.08
            f[a][0] -= dx / d * k; f[a][1] -= dy / d * k; f[b][0] += dx / d * k; f[b][1] += dy / d * k
        for n in names:
            f[n][0] -= pos[n][0] * 0.01; f[n][1] -= pos[n][1] * 0.01
            step = 0.9 * (1 - it / 700)
            pos[n][0] += max(-.05, min(.05, f[n][0] * step)); pos[n][1] += max(-.05, min(.05, f[n][1] * step))
    return pos
best=None
for sd in range(40):
    P = layout(sd)
    xs_ = [p[0] for p in P.values()]; ys_ = [p[1] for p in P.values()]
    sx = max(xs_) - min(xs_); sy = max(ys_) - min(ys_)
    md = min(math.hypot((P[a][0]-P[b][0])/sx*1.4, (P[a][1]-P[b][1])/sy*1.7) for i,a in enumerate(names) for b in names[i+1:])
    if best is None or md > best[0]: best = (md, sd)
pos = layout(best[1])
MANUAL = {"Agentic Payments in SEA": (0.0, 0.0), "Agentic Payments in SEA · One-pager": (0.75, -0.55),
  "Agentic Payments in SEA · Spoken notes": (-0.8, -0.5), "2026-12-14 0836 Boss · Agentic Payments in SEA": (0.8, 0.35),
  "2026-12-14": (0.0, 0.9), "2026-12-14 Day summary": (-0.75, 0.55), "2026-12-13": (-0.2, 1.75),
  "Me": (0.55, 1.45), "Stanley": (0.6, 2.25), "Stanley Index": (-0.15, 2.75), "Welcome to Stanley": (-0.95, 2.95)}
if set(MANUAL) == set(pos): pos = {k: list(MANUAL[k]) for k in pos}
else: print("manual layout skipped", set(pos) ^ set(MANUAL))
xs = [p[0] for p in pos.values()]; ys = [p[1] for p in pos.values()]
W, H, pad = 840, 600, 90
def X(n): return pad + (pos[n][0] - min(xs)) / (max(xs) - min(xs)) * (W - 2 * pad)
def Y(n): return pad + (pos[n][1] - min(ys)) / (max(ys) - min(ys)) * (H - 2 * pad)
COL = {"Daily": "#3ddc84", "Reading": "#a88bfa", "Pitch": "#ff9b5e", "People": "#f5c451", "root": "#9aa0b4"}
svg = [f'<svg width="{W}" height="{H}" xmlns="http://www.w3.org/2000/svg" style="display:block;background:#1e1e1e">']
for a, b in edges:
    svg.append(f'<line x1="{X(a):.1f}" y1="{Y(a):.1f}" x2="{X(b):.1f}" y2="{Y(b):.1f}" stroke="#5b5b66" stroke-width="1.3"/>')
for n in names:
    folder, label = nodes[n]; r = 8 + 3.2 * math.sqrt(deg[n])
    c = COL.get(folder, "#9aa0b4")
    svg.append(f'<circle cx="{X(n):.1f}" cy="{Y(n):.1f}" r="{r:.1f}" fill="{c}" style="filter:drop-shadow(0 0 6px {c}88)"/>')
    svg.append(f'<text x="{X(n):.1f}" y="{Y(n) + r + 19:.1f}" fill="#c9c9c9" font-size="15" font-family="Inter" text-anchor="middle">{html.escape(label)}</text>')
svg.append("</svg>")
legend = "".join(f'<span style="display:inline-flex;align-items:center;gap:6px;margin-right:16px"><i style="width:10px;height:10px;border-radius:50%;background:{c};display:inline-block"></i>{k if k != "root" else "Index"}</span>' for k, c in COL.items())
page("vault-4-graph", left("YOUR VAULT · GRAPH",
    "Your thinking,<br><b>connected</b>.",
    "Days link to reports, reports link to your takes, one-pagers and practice. Open <strong>Graph view</strong> and see how one idea led to the next.",
    ["🕸 Works with <strong>Graph view</strong>", "🧩 Open format: <strong>Stanley Vault v0.1</strong>", "🔌 Plugins via <strong>hooks</strong>"])
    + f'<div class="right"><div class="win"><div class="bar"><i></i><i></i><i></i><span>Obsidian · Graph view</span></div>{"".join(svg)}'
      f'<div style="background:#262626;border-top:1px solid #333;padding:10px 16px;font-size:13px;color:#bdbdbd">{legend}</div></div></div>')

print("pages:", sorted(p.name for p in OUT.glob("*.html")))
print("graph nodes", len(names), "edges", len(edges))
