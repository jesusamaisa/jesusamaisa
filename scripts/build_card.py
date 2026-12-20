"""Render the Pip-Boy style profile card as an animated, GitHub-safe SVG.

GitHub strips <script> from READMEs, but it shows SVG files through <img>,
and CSS animations inside those SVGs keep running. So everything here is
plain SVG + CSS: no JavaScript, no external fonts, no external images.

The portrait (base pixels, wink frame, four waving-hand frames) is read from
src/avatar.json. Only its colours change per theme; the frames and the
timeline are the same for every theme.

Usage:
    python scripts/build_card.py            # writes every theme
    python scripts/build_card.py green      # just one theme

Output: assets/pipboy/card-<theme>.svg
"""
import json
import os
import sys
from xml.sax.saxutils import escape

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "pipboy")
av = json.load(open(os.path.join(ROOT, "src", "avatar.json"), encoding="utf-8"))
R, C = av["rows"], av["cols"]

# ------------------------------------------------------------------ themes
THEMES = {
    "green": dict(
        ramp=["#0b2a16", "#0f4122", "#115c2d", "#128c45", "#13c05f", "#14F178", "#c9ffdc"],
        screen="#07140C", screen2="#0B1F14", fg="#14F178", hi="#b9ffd2", dim="#0f7a3c",
        faint="#0d4f28", ink="#04110a", bezel1="#2b3026", bezel2="#121510", bolt="#3d4436"),
    "amber": dict(
        ramp=["#2b1a04", "#452a06", "#6d4308", "#a8680a", "#da8c0c", "#FFB000", "#ffe7ad"],
        screen="#120b02", screen2="#1c1204", fg="#FFB000", hi="#ffe2a0", dim="#a26c05",
        faint="#5e3e05", ink="#140c02", bezel1="#2b3026", bezel2="#121510", bolt="#3d4436"),
}

# ------------------------------------------------------------------ layout
W, H = 1180, 780
CELL, BAR = 5, 4            # portrait: 5px cells, 1px scanline gap
SX, SY = 34, 30             # screen origin (inside the bezel)
SW, SH = W - 2 * SX, H - 2 * SY
AX, AY = 70, 150            # portrait origin
TX, TY, LH = 560, 166, 21   # info text origin + line height
CYCLE = 9.0                 # seconds per animation loop
WIDTH = 54                  # characters per info line

# ------------------------------------------------------------------ text
INFO = [
    ("head", "isa@jesusamaisa"),
    ("sel", "Uplink", "VAULT-TEC: ONLINE // RAD-FREE"),
    ("kv", "Name", "İsa Erkan"),
    ("kv", "Build", "Vault Dweller // AI & Systems"),
    ("kv", "Origin", "Turkey (TR)"),
    ("kv", "Faction", "Diagnosticode"),
    ("kv", "Holotape.Log", "R, AI courses"),
    ("kv", "Party.Recruit", "Image Processing, ML"),
    ("kv", "Radio.Freq", "ask me anything ;)"),
    ("sec", "Perks & Schematics"),
    ("kv", "Languages", "Python, C++, C#, R, JavaScript"),
    ("kv", "AI.Schematics", "TensorFlow, OpenCV, Pandas"),
    ("kv", "Dev.Schematics", "Qt, Node.js, HTML, CSS"),
    ("kv", "Databases", "MongoDB, MySQL"),
    ("kv", "Tools", "Linux, Git, Photoshop"),
    ("sec", "Comms"),
    ("kv", "Email", "muhammedisaerkan@gmail.com"),
    ("kv", "LinkedIn", "in/isa-erkan"),
    ("kv", "Kaggle", "jesusbutisa"),
    ("kv", "Medium", "@jesusbutisa"),
    ("kv", "YouTube", "c/jesusbutisa"),
    ("kv", "Links", "linktr.ee/jesusbutisa"),
    ("quote", "// War never changes."),
    ("quote", "// Bad commits do."),
]


# ------------------------------------------------------------------ portrait
def runs_to_paths(cells):
    """(r,c)->level  ->  {level: path d}, horizontal runs merged into bars."""
    rows, by = {}, {}
    for (r, c), v in cells.items():
        rows.setdefault(r, {})[c] = v
    for r, row in rows.items():
        cs = sorted(row)
        i = 0
        while i < len(cs):
            j = i
            while j + 1 < len(cs) and cs[j + 1] == cs[j] + 1 and row[cs[j + 1]] == row[cs[i]]:
                j += 1
            x, y, w = AX + cs[i] * CELL, AY + r * CELL, (j - i + 1) * CELL
            by.setdefault(row[cs[i]], []).append(f"M{x} {y}h{w}v{BAR}h-{w}z")
            i = j + 1
    return {v: "".join(p) for v, p in sorted(by.items())}


base_cells = {(r, c): av["base"][r][c] for r in range(R) for c in range(C) if av["base"][r][c] >= 0}
wink_cells = {(r, c): v for r, c, v in av["wink"]}
hand_cells = [{(r, c): v for r, c, v in h} for h in av["hands"]]


def layer(cells, ramp, cls=""):
    inner = "".join(f'<path fill="{ramp[v]}" d="{d}"/>' for v, d in runs_to_paths(cells).items())
    return f'<g class="{cls}">{inner}</g>' if cls else f"<g>{inner}</g>"


# ------------------------------------------------------------------ timeline
# 0.0-3.2s wave (frames 0,1,2,3 twice, 0.4s each), rest on frame 1,
# wink 4.1-4.85s, quick second wave 6.0-7.8s.
def pct(t):
    return round(100 * t / CYCLE, 3)


def hand_windows(k):
    wins = [(i * 0.4, (i + 1) * 0.4) for i, f in enumerate([0, 1, 2, 3, 0, 1, 2, 3]) if f == k]
    wins += [(6.0 + i * 0.3, 6.0 + (i + 1) * 0.3) for i, f in enumerate([2, 3, 0, 1, 2, 3]) if f == k]
    if k == 1:
        wins += [(3.2, 6.0), (7.8, CYCLE)]
    return sorted(wins)


def keyframes(name, wins):
    """opacity 1 inside the windows, 0 elsewhere (used with step-end)."""
    pts = {0.0: 0}
    for a, b in wins:
        pts[a] = 1
        pts.setdefault(b, 0)
    for a, b in wins:                      # touching windows stay visible
        if any(abs(a2 - b) < 1e-9 for a2, _ in wins):
            pts[b] = 1
    pts.setdefault(CYCLE, pts[max(t for t in pts if t < CYCLE)])
    body = "".join(f"{pct(t)}%{{opacity:{v}}}" for t, v in sorted(pts.items()))
    return f"@keyframes {name}{{{body}}}"


def timeline_css():
    css = []
    for k in range(4):
        css.append(keyframes(f"h{k}", hand_windows(k)))
        css.append(f".h{k}{{opacity:0;animation:h{k} {CYCLE}s step-end infinite}}")
    css.append(keyframes("wk", [(4.1, 4.85)]))
    css.append(f".wk{{opacity:0;animation:wk {CYCLE}s step-end infinite}}")
    css.append(keyframes("bub", [(0.2, 3.4), (6.0, 7.8)]))
    css.append(f".bub{{opacity:0;animation:bub {CYCLE}s step-end infinite}}")
    return css


# ------------------------------------------------------------------ pieces
def info_text(t):
    out = []
    for i, item in enumerate(INFO):
        y = TY + i * LH
        kind = item[0]
        delay = f"{0.35 + i * 0.06:.2f}s"
        if kind == "head":
            user, host = item[1].split("@")
            rule = " " + "═" * (WIDTH - len(item[1]) - 1)
            spans = (f'<tspan fill="{t["hi"]}">{escape(user)}</tspan><tspan fill="{t["dim"]}">@</tspan>'
                     f'<tspan fill="{t["hi"]}">{escape(host)}</tspan><tspan fill="{t["dim"]}">{rule}</tspan>')
        elif kind == "sec":
            lab = f"[ {item[1].upper()} ] "
            spans = (f'<tspan fill="{t["fg"]}">{escape(lab)}</tspan>'
                     f'<tspan fill="{t["dim"]}">{"─" * (WIDTH - len(lab))}</tspan>')
        elif kind == "quote":
            spans = f'<tspan fill="{t["dim"]}">{" " * (WIDTH - len(item[1]))}{escape(item[1])}</tspan>'
        else:
            key, val = item[1], item[2]
            dots = WIDTH - 2 - len(key) - 2 - len(val)
            if kind == "sel":  # selected row: inverted, like a highlighted Pip-Boy entry
                out.append(f'<rect class="ln" x="{TX - 6}" y="{y - 16}" width="{WIDTH * 9.1 + 12:.0f}" height="21" '
                           f'fill="{t["fg"]}" style="animation-delay:{delay}"/>')
                c_dot, c_key, c_val = t["ink"], t["ink"], t["ink"]
                pre = "▶ "
            else:
                c_dot, c_key, c_val = t["dim"], t["fg"], t["hi"]
                pre = "  "
            keyspan = "".join(
                (f'<tspan fill="{c_dot}">.</tspan>' if n else "") + f'<tspan fill="{c_key}">{escape(p.upper())}</tspan>'
                for n, p in enumerate(key.split(".")))
            spans = (f'<tspan fill="{c_key}">{pre}</tspan>{keyspan}<tspan fill="{c_dot}">:'
                     f' {"." * (dots - 2)} </tspan><tspan fill="{c_val}">{escape(val)}</tspan>')
        out.append(f'<text class="ln" x="{TX}" y="{y}" style="animation-delay:{delay}">{spans}</text>')
    yc = TY + len(INFO) * LH + 6
    out.append(f'<text class="ln" x="{TX}" y="{yc}" style="animation-delay:{0.35 + len(INFO) * 0.06:.2f}s">'
               f'<tspan fill="{t["fg"]}">&gt; pipboy --status</tspan>'
               f'<tspan class="cur" fill="{t["fg"]}"> █</tspan></text>')
    return "\n".join(out)


def tab_bar(t):
    """Top menu (STAT active) and the sub-menu under it."""
    y = SY + 58
    tabs = ["STAT", "INV", "DATA", "MAP", "RADIO"]
    x0, x1 = SX + 40, SX + SW - 40
    step = (x1 - x0) / len(tabs)
    parts = []
    for i, name in enumerate(tabs):
        cx = x0 + step * (i + 0.5)
        parts.append(f'<text x="{cx:.0f}" y="{y - 8}" text-anchor="middle" fill="{t["fg"] if i == 0 else t["dim"]}" '
                     f'style="font-size:21px;letter-spacing:2px">{name}</text>')
    # the line runs under every tab except the active one, which it frames
    a = x0 + step * 0.5 - 44
    b = x0 + step * 0.5 + 44
    parts.append(f'<path d="M{x0} {y}H{a}V{y - 30}h10M{b - 10} {y - 30}h10V{y}H{x1}" fill="none" '
                 f'stroke="{t["fg"]}" stroke-width="2"/>')
    parts.append(f'<path d="M{x0} {y}v8M{x1} {y}v8" stroke="{t["fg"]}" stroke-width="2"/>')
    sub = [("STATUS", True), ("SPECIAL", False), ("PERKS", False)]
    sx = SX + 70
    for name, on in sub:
        parts.append(f'<text x="{sx}" y="{y + 30}" fill="{t["fg"] if on else t["faint"]}" '
                     f'style="font-size:16px;letter-spacing:1px">{name}</text>')
        sx += len(name) * 10 + 34
    return "\n".join(parts)


def bottom_bar(t):
    y = SY + SH - 52
    x0, x1 = SX + 40, SX + SW - 40
    cells = [("UPLINK ● ONLINE", 0.30), ("jesusamaisa", 0.40), ("RAD-FREE ☢", 0.30)]
    parts, x = [], x0
    for label, frac in cells:
        w = (x1 - x0) * frac - 6
        parts.append(f'<rect x="{x:.0f}" y="{y}" width="{w:.0f}" height="28" fill="{t["faint"]}" opacity=".55"/>')
        parts.append(f'<text x="{x + w / 2:.0f}" y="{y + 20}" text-anchor="middle" fill="{t["fg"]}" '
                     f'style="font-size:16px;letter-spacing:1px">{escape(label)}</text>')
        x += w + 9
    return "\n".join(parts)


def bezel(t):
    """Metal frame with screws around the screen."""
    p = [f'<rect x="2" y="2" width="{W - 4}" height="{H - 4}" rx="34" fill="url(#metal)" stroke="#060705" stroke-width="3"/>',
         f'<rect x="{SX - 10}" y="{SY - 10}" width="{SW + 20}" height="{SH + 20}" rx="40" fill="#050604"/>']
    for x, y in [(16, 16), (W - 16, 16), (16, H - 16), (W - 16, H - 16)]:
        p.append(f'<circle cx="{x}" cy="{y}" r="6" fill="{t["bolt"]}" stroke="#0a0b09" stroke-width="2"/>'
                 f'<path d="M{x - 4} {y}h8" stroke="#0a0b09" stroke-width="2"/>')
    return "\n".join(p)


# ------------------------------------------------------------------ card
def card(name):
    t = THEMES[name]
    ramp = t["ramp"]
    pw, ph = C * CELL, R * CELL
    bx, by = AX + 4, AY + 150          # speech bubble, above the waving hand
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" '
         f'aria-label="İsa Erkan: pixel portrait that waves and winks, on a Pip-Boy style status screen">',
         "<title>İsa Erkan // jesusamaisa // Pip-Boy status</title>",
         "<style>",
         "text{font-family:'Share Tech Mono','VT323','JetBrains Mono','Cascadia Code',Consolas,'DejaVu Sans Mono',"
         "'Liberation Mono',Menlo,monospace;font-size:15px;white-space:pre}",
         ".ln{animation:fade .45s steps(3) both}@keyframes fade{from{opacity:0}to{opacity:1}}",
         ".cur{animation:blink 1s step-end infinite}@keyframes blink{50%{opacity:0}}",
         f".roll{{animation:roll 6s linear infinite}}@keyframes roll{{from{{transform:translateY(0)}}to{{transform:translateY({SH + 140}px)}}}}",
         ".flick{animation:flick 7s steps(1) infinite}@keyframes flick{0%{opacity:1}61%{opacity:.93}62%{opacity:1}88%{opacity:.96}89%{opacity:1}}",
         ".boot{animation:boot 1.1s steps(7) both}@keyframes boot{0%{opacity:0}25%{opacity:.7}40%{opacity:.15}100%{opacity:1}}",
         *timeline_css(),
         "</style>",
         "<defs>",
         f'<linearGradient id="metal" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{t["bezel1"]}"/>'
         f'<stop offset=".5" stop-color="{t["bezel2"]}"/><stop offset="1" stop-color="{t["bezel1"]}"/></linearGradient>',
         f'<radialGradient id="scr" cx=".5" cy=".5" r=".75"><stop offset="0" stop-color="{t["screen2"]}"/>'
         f'<stop offset="1" stop-color="{t["screen"]}"/></radialGradient>',
         '<radialGradient id="vig" cx=".5" cy=".5" r=".72"><stop offset=".62" stop-color="#000" stop-opacity="0"/>'
         '<stop offset="1" stop-color="#000" stop-opacity=".62"/></radialGradient>',
         '<linearGradient id="glare" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".07"/>'
         '<stop offset=".35" stop-color="#fff" stop-opacity="0"/></linearGradient>',
         f'<linearGradient id="band" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{t["fg"]}" stop-opacity="0"/>'
         f'<stop offset=".5" stop-color="{t["fg"]}" stop-opacity=".07"/><stop offset="1" stop-color="{t["fg"]}" stop-opacity="0"/></linearGradient>',
         '<pattern id="sl" width="3" height="3" patternUnits="userSpaceOnUse"><rect width="3" height="1" fill="#000" opacity=".28"/></pattern>',
         '<filter id="glow" x="-5%" y="-5%" width="110%" height="110%"><feGaussianBlur stdDeviation="2.4" result="b"/>'
         '<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>',
         f'<clipPath id="screen"><rect x="{SX}" y="{SY}" width="{SW}" height="{SH}" rx="34"/></clipPath>',
         "</defs>",
         bezel(t),
         f'<rect x="{SX}" y="{SY}" width="{SW}" height="{SH}" rx="34" fill="url(#scr)"/>',
         '<g clip-path="url(#screen)"><g class="flick"><g class="boot" filter="url(#glow)">',
         tab_bar(t),
         # portrait frame
         f'<rect x="{AX - 12}" y="{AY - 12}" width="{pw + 24}" height="{ph + 24}" fill="none" stroke="{t["faint"]}" stroke-width="2"/>',
         layer(base_cells, ramp),
         layer(wink_cells, ramp, "wk"),
         *[layer(h, ramp, f"h{k}") for k, h in enumerate(hand_cells)],
         f'<g class="bub"><rect x="{bx}" y="{by}" width="98" height="30" fill="{t["fg"]}"/>'
         f'<path d="M{bx + 30} {by + 30}l8 10l6 -10z" fill="{t["fg"]}"/>'
         f'<text x="{bx + 49}" y="{by + 21}" text-anchor="middle" fill="{t["ink"]}" style="font-size:17px">selam!</text></g>',
         info_text(t),
         bottom_bar(t),
         "</g></g>",
         f'<rect x="{SX}" y="{SY}" width="{SW}" height="{SH}" fill="url(#sl)"/>',
         f'<rect class="roll" x="{SX}" y="{SY - 140}" width="{SW}" height="140" fill="url(#band)"/>',
         f'<rect x="{SX}" y="{SY}" width="{SW}" height="{SH}" fill="url(#vig)"/>',
         f'<rect x="{SX}" y="{SY}" width="{SW}" height="{SH}" fill="url(#glare)"/>',
         "</g>",
         f'<rect x="{SX}" y="{SY}" width="{SW}" height="{SH}" rx="34" fill="none" stroke="#000" stroke-opacity=".7" stroke-width="6"/>',
         "</svg>"]
    return "\n".join(s)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for name in sys.argv[1:] or THEMES:
        path = os.path.join(OUT, f"card-{name}.svg")
        with open(path, "w", encoding="utf-8") as f:
            f.write(card(name))
        print(os.path.relpath(path, ROOT), os.path.getsize(path) // 1024, "KB")
