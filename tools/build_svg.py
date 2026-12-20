"""Render the neofetch-style profile card (dark + light) as animated SVG.

Edit INFO below to change the text, then run:  python tools/build_svg.py
avatar.json holds the pixel portrait (base, wink and four waving-hand frames).
"""
import json
import os
import sys
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "assets")
os.makedirs(OUT, exist_ok=True)
av = json.load(open(os.path.join(HERE, "avatar.json")))
R, C = av["rows"], av["cols"]
base = av["base"]

CELL = 6          # px per cell
BAR = 5           # visible bar height (1px scanline gap)
AX, AY = 36, 40   # avatar origin inside the card
W, H = 1180, 712
CYCLE = 9.0       # seconds per animation loop

AV_PAL = ["#1a0f3a", "#2a1f5c", "#2f3f8a", "#2c74b0", "#33b4d6", "#8ee9f5", "#f2fdff"]


def runs_to_path(cells):
    """cells: dict (r,c)->level  ->  {level: path-d} with horizontal runs merged."""
    by = {}
    rows = {}
    for (r, c), v in cells.items():
        rows.setdefault(r, {})[c] = v
    for r, row in rows.items():
        cs = sorted(row)
        i = 0
        while i < len(cs):
            j = i
            while j + 1 < len(cs) and cs[j + 1] == cs[j] + 1 and row[cs[j + 1]] == row[cs[i]]:
                j += 1
            v = row[cs[i]]
            x, y, w = AX + cs[i] * CELL, AY + r * CELL, (j - i + 1) * CELL
            by.setdefault(v, []).append(f"M{x} {y}h{w}v{BAR}h-{w}z")
            i = j + 1
    return {v: "".join(p) for v, p in sorted(by.items())}


def layer(cells, cls=""):
    paths = runs_to_path(cells)
    inner = "".join(f'<path fill="{AV_PAL[v]}" d="{d}"/>' for v, d in paths.items())
    return f'<g class="{cls}">{inner}</g>' if cls else f"<g>{inner}</g>"


base_cells = {(r, c): base[r][c] for r in range(R) for c in range(C) if base[r][c] >= 0}
wink_cells = {(r, c): v for r, c, v in av["wink"]}
hand_cells = [{(r, c): v for r, c, v in h} for h in av["hands"]]


# ------------------------------------------------------------------ timeline
# 0.0-3.2s wave (8 slots of 0.4s: frames 0,1,2,3,0,1,2,3), then rest on frame 1
# wink 4.1-4.8s, second quick wave 6.4-7.6s
def pct(t):
    return round(100 * t / CYCLE, 3)


def visible_windows_hand(k):
    wins = []
    seq1 = [0, 1, 2, 3, 0, 1, 2, 3]
    for i, f in enumerate(seq1):
        if f == k:
            wins.append((i * 0.4, (i + 1) * 0.4))
    seq2 = [2, 3, 0, 1, 2, 3]
    for i, f in enumerate(seq2):
        if f == k:
            wins.append((6.0 + i * 0.3, 6.0 + (i + 1) * 0.3))
    if k == 1:
        wins += [(3.2, 6.0), (7.8, CYCLE)]
    if k == 3:
        pass
    return sorted(wins)


def keyframes(name, wins):
    """opacity keyframes: 1 inside windows, 0 outside (step-end)."""
    pts = {0.0: 0}
    for a, b in wins:
        pts[a] = 1
        if b not in pts or pts.get(b) != 1:
            pts[b] = 0
    # windows that touch: keep 1
    for a, b in wins:
        for a2, _ in wins:
            if abs(a2 - b) < 1e-9:
                pts[b] = 1
    pts[CYCLE] = pts.get(CYCLE, pts[max(k for k in pts if k < CYCLE)])
    body = "".join(f"{pct(t)}%{{opacity:{v}}}" for t, v in sorted(pts.items()))
    return f"@keyframes {name}{{{body}}}"


css_anim = []
for k in range(4):
    css_anim.append(keyframes(f"h{k}", visible_windows_hand(k)))
    css_anim.append(f".h{k}{{opacity:0;animation:h{k} {CYCLE}s step-end infinite}}")
css_anim.append(keyframes("wk", [(4.1, 4.85)]))
css_anim.append(f".wk{{opacity:0;animation:wk {CYCLE}s step-end infinite}}")
css_anim.append(keyframes("bub", [(0.2, 3.4), (6.0, 7.8)]))
css_anim.append(f".bub{{opacity:0;animation:bub {CYCLE}s step-end infinite}}")

# ------------------------------------------------------------------ info text
INFO = [
    ("head", "isa@jesusamaisa"),
    ("kv", "Status", "● Online // jacked in", "ok"),
    ("kv", "Name", "İsa Erkan"),
    ("kv", "Class", "Netrunner // AI Engineer"),
    ("kv", "Origin", "Turkey (TR)"),
    ("kv", "Current.Gig", "Diagnosticode"),
    ("kv", "Uploading", "R, AI courses"),
    ("kv", "Crew.Wanted", "Image Processing, ML"),
    ("kv", "Ask.Me.About", "anything ;)"),
    ("kv", "Languages", "Python, C++, C#, R, JavaScript"),
    ("kv", "AI.Stack", "TensorFlow, OpenCV, Pandas"),
    ("kv", "Dev.Stack", "Qt, Node.js, HTML, CSS"),
    ("kv", "Databases", "MongoDB, MySQL"),
    ("kv", "Tools", "Linux, Git, Photoshop"),
    ("sec", "Contact"),
    ("kv", "Email", "muhammedisaerkan@gmail.com"),
    ("kv", "LinkedIn", "in/isa-erkan"),
    ("kv", "Kaggle", "jesusbutisa"),
    ("kv", "Medium", "@jesusbutisa"),
    ("kv", "YouTube", "c/jesusbutisa"),
    ("kv", "Links", "linktr.ee/jesusbutisa"),
    ("rule",),
    ("quote", "// Wake up, choom."),
    ("quote", "// We got code to ship."),
]
WIDTH = 56  # characters per line


def info_svg(theme):
    t = THEMES[theme]
    x0, y0, lh = 612, 74, 25
    out = []
    delay = 0.25
    for i, item in enumerate(INFO):
        y = y0 + i * lh
        kind = item[0]
        d = f"{delay + i * 0.07:.2f}s"
        if kind == "head":
            user, host = item[1].split("@")
            rule = " " + "─" * (WIDTH - len(item[1]) - 4) + "-—-"
            spans = (f'<tspan fill="{t["key"]}">{escape(user)}</tspan><tspan fill="{t["val"]}">@</tspan>'
                     f'<tspan fill="{t["key"]}">{escape(host)}</tspan><tspan fill="{t["rule"]}">{rule}</tspan>')
        elif kind == "sec":
            lab = f"- {item[1]} "
            rule = "─" * (WIDTH - len(lab) - 3) + "-—-"
            spans = f'<tspan fill="{t["val"]}">{escape(lab)}</tspan><tspan fill="{t["rule"]}">{rule}</tspan>'
        elif kind == "rule":
            spans = f'<tspan fill="{t["rule"]}">{"  " + "─" * (WIDTH - 5) + "-—-"}</tspan>'
        elif kind == "quote":
            pad = WIDTH - len(item[1])
            spans = f'<tspan fill="{t["dim"]}">{" " * pad}{escape(item[1])}</tspan>'
        else:
            key, val = item[1], item[2]
            parts = key.split(".")
            keyspan = f'<tspan fill="{t["key"]}">{escape(parts[0])}</tspan>'
            for p in parts[1:]:
                keyspan += f'<tspan fill="{t["val"]}">.</tspan><tspan fill="{t["key"]}">{escape(p)}</tspan>'
            dots = WIDTH - 2 - len(key) - 2 - len(val) - 1
            valcol = t["ok"] if len(item) > 3 else t["val"]
            spans = (f'<tspan fill="{t["dim"]}">. </tspan>{keyspan}<tspan fill="{t["val"]}">:</tspan>'
                     f'<tspan fill="{t["dim"]}"> {"." * (dots - 1)} </tspan>'
                     f'<tspan fill="{valcol}">{escape(val)}</tspan>')
        out.append(f'<text class="ln" x="{x0}" y="{y}" style="animation-delay:{d}">{spans}</text>')
    # blinking cursor after last line
    yc = y0 + len(INFO) * lh
    out.append(f'<text class="ln" x="{x0}" y="{yc}" style="animation-delay:{delay + len(INFO) * 0.07:.2f}s">'
               f'<tspan fill="{t["key"]}">❯</tspan><tspan fill="{t["val"]}"> whoami --wink</tspan>'
               f'<tspan class="cur" fill="{t["key"]}"> █</tspan></text>')
    return "\n".join(out)


THEMES = {
    "dark": dict(bg="#0D0221", border="#2a1b4d", key="#FCEE0A", val="#E6E6F0", dim="#6b5a92",
                 rule="#4a3a72", ok="#00F0FF", screen="#07010f", glow="#00F0FF", accent="#FF003C"),
    "light": dict(bg="#fbf9f1", border="#d9d3c0", key="#b0003a", val="#1d1640", dim="#9a93a8",
                  rule="#c9c2d6", ok="#0077a8", screen="#0D0221", glow="#00b8d4", accent="#FF003C"),
}


def card(theme):
    t = THEMES[theme]
    sw, sh = C * CELL, R * CELL
    px, py = AX - 14, AY - 14
    bubble_x, bubble_y = AX + 6, AY + 168
    s = []
    s.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
             f'role="img" aria-label="İsa Erkan - pixel avatar waving and winking, with profile info">')
    s.append("<title>İsa Erkan // jesusamaisa</title>")
    s.append("<style>")
    s.append("text{font-family:'JetBrains Mono','Cascadia Code','Fira Code',Consolas,'DejaVu Sans Mono',"
             "'Liberation Mono',Menlo,monospace;font-size:15.5px;white-space:pre}")
    s.append(".ln{animation:fade .5s ease-out both}")
    s.append("@keyframes fade{from{opacity:0;transform:translateX(-6px)}to{opacity:1;transform:none}}")
    s.append(".cur{animation:blink 1s step-end infinite}@keyframes blink{50%{opacity:0}}")
    s.append(".scan{animation:scan 4.5s linear infinite}@keyframes scan{from{transform:translateY(0)}to{transform:translateY(%dpx)}}" % (sh + 28))
    s.append(".pulse{animation:pulse 2.4s ease-in-out infinite}@keyframes pulse{50%{opacity:.35}}")
    s.append(".boot{animation:boot .9s steps(6) both}@keyframes boot{0%{opacity:0}30%{opacity:.6}45%{opacity:.1}100%{opacity:1}}")
    s.extend(css_anim)
    s.append("</style>")
    s.append("<defs>")
    s.append('<pattern id="sl" width="4" height="4" patternUnits="userSpaceOnUse">'
             '<rect width="4" height="1" fill="#ffffff" opacity=".035"/></pattern>')
    s.append(f'<linearGradient id="sb" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="{t["glow"]}" stop-opacity="0"/>'
             f'<stop offset=".5" stop-color="{t["glow"]}" stop-opacity=".16"/><stop offset="1" stop-color="{t["glow"]}" stop-opacity="0"/></linearGradient>')
    s.append(f'<clipPath id="scr"><rect x="{px}" y="{py}" width="{sw + 28}" height="{sh + 28}" rx="14"/></clipPath>')
    s.append("</defs>")
    # card
    s.append(f'<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="16" fill="{t["bg"]}" stroke="{t["border"]}" stroke-width="2"/>')
    # screen
    s.append(f'<rect x="{px}" y="{py}" width="{sw + 28}" height="{sh + 28}" rx="14" fill="{t["screen"]}"/>')
    s.append('<g clip-path="url(#scr)" class="boot">')
    s.append(layer(base_cells))
    s.append(layer(wink_cells, "wk"))
    for k, hc in enumerate(hand_cells):
        s.append(layer(hc, f"h{k}"))
    s.append(f'<rect x="{px}" y="{py}" width="{sw + 28}" height="{sh + 28}" fill="url(#sl)"/>')
    s.append(f'<rect class="scan" x="{px}" y="{py - 60}" width="{sw + 28}" height="60" fill="url(#sb)"/>')
    s.append("</g>")
    # speech bubble near the waving hand
    s.append(f'<g class="bub"><rect x="{bubble_x}" y="{bubble_y}" width="118" height="34" rx="6" fill="{t["key"] if theme == "dark" else "#FCEE0A"}"/>'
             f'<path d="M{bubble_x + 40} {bubble_y + 34}l8 10l6 -10z" fill="{t["key"] if theme == "dark" else "#FCEE0A"}"/>'
             f'<text x="{bubble_x + 59}" y="{bubble_y + 23}" text-anchor="middle" fill="#0D0221" '
             f'style="font-weight:700;font-size:16px">selam! 👋</text></g>')
    # screen chrome: corner labels
    s.append(f'<text x="{px + 16}" y="{py + sh + 18}" fill="{t["glow"]}" opacity=".75" style="font-size:11px">'
             f'REC <tspan class="pulse" fill="{t["accent"]}">●</tspan>  NEURAL_LINK://isa.erkan</text>')
    s.append(info_svg(theme))
    s.append("</svg>")
    return "\n".join(s)


for th in THEMES:
    p = os.path.join(OUT, f"card-{th}.svg")
    open(p, "w", encoding="utf-8").write(card(th))
    print(p, os.path.getsize(p) // 1024, "KB")
