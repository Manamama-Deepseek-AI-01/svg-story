"""Reusable CodeImage scenery: skies, hillside town, street, room, weather.

All functions return SVG strings; ambient motion uses Stage.loop (seekable).
Coordinates assume a 1280x720 frame; wide sets (for camera pans) take `width`.
"""
from __future__ import annotations

import random

from .kids import INK, OUT, THIN, shade
from .motion import Stage, g

W, H = 1280, 720

SKIES = {
    "day": ("#5fb8ff", "#d7f0ff"),
    "rain": ("#6d7f96", "#b9c5d1"),
    "storm": ("#3b4253", "#7a8496"),
    "dusk": ("#38306b", "#ffb36b"),
    "night": ("#0d1636", "#2c3e74"),
}


def defs() -> str:
    grads = "".join(f'<linearGradient id="sky-{k}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{a}"/>'
                    f'<stop offset="1" stop-color="{b}"/></linearGradient>' for k, (a, b) in SKIES.items())
    return ('<defs>' + grads +
            '<linearGradient id="sky-dusk3" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2f2a63"/>'
            '<stop offset="0.5" stop-color="#e86a8a"/><stop offset="1" stop-color="#ffc46b"/></linearGradient>'
            '<radialGradient id="sun-glow"><stop offset="0.45" stop-color="#fff6c2"/><stop offset="1" stop-color="#ffd36b" stop-opacity="0"/></radialGradient>'
            '<radialGradient id="vignette" cx="50%" cy="50%" r="72%"><stop offset="62%" stop-color="#000" stop-opacity="0"/>'
            '<stop offset="100%" stop-color="#000" stop-opacity="0.32"/></radialGradient>'
            '<filter id="grain" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves="2" seed="3"/>'
            '<feColorMatrix values="0 0 0 0 0.25 0 0 0 0 0.2 0 0 0 0 0.15 0 0 0 0.45 0"/></filter>'
            '<pattern id="tiles-red" width="24" height="12" patternUnits="userSpaceOnUse"><rect width="24" height="12" fill="#d4573f"/>'
            '<path d="M0,11 H24 M12,0 V11" stroke="#9e3b2b" stroke-width="2"/></pattern>'
            '<pattern id="tiles-blue" width="24" height="12" patternUnits="userSpaceOnUse"><rect width="24" height="12" fill="#4f74b8"/>'
            '<path d="M0,11 H24 M12,0 V11" stroke="#35548c" stroke-width="2"/></pattern>'
            '<pattern id="tiles-green" width="24" height="12" patternUnits="userSpaceOnUse"><rect width="24" height="12" fill="#4f9a6a"/>'
            '<path d="M0,11 H24 M12,0 V11" stroke="#367250" stroke-width="2"/></pattern>'
            '<pattern id="tiles-brown" width="24" height="12" patternUnits="userSpaceOnUse"><rect width="24" height="12" fill="#8c5a3c"/>'
            '<path d="M0,11 H24 M12,0 V11" stroke="#63402b" stroke-width="2"/></pattern>'
            '<pattern id="wood" width="140" height="36" patternUnits="userSpaceOnUse"><rect width="140" height="36" fill="#c99462"/>'
            '<path d="M0,35 H140 M70,0 V35" stroke="#a97644" stroke-width="2"/></pattern>'
            '<pattern id="wallpaper" width="56" height="56" patternUnits="userSpaceOnUse"><rect width="56" height="56" fill="#f3e6c8"/>'
            '<path d="M14,10 l4,8 l-8,0 Z M42,38 l4,8 l-8,0 Z" fill="#e6d2a6"/></pattern>'
            '<pattern id="asphalt" width="60" height="60" patternUnits="userSpaceOnUse"><rect width="60" height="60" fill="#6b6f78"/>'
            '<circle cx="10" cy="14" r="1.6" fill="#7d818a"/><circle cx="40" cy="44" r="1.4" fill="#5d6169"/></pattern>'
            '</defs>')


def sky(kind: str, width: float = W) -> str:
    return f'<rect width="{width}" height="{H}" fill="url(#sky-{kind})"/>'


def cloud(x: float, y: float, s: float, color: str = "#ffffff") -> str:
    return (f'<g transform="translate({x},{y}) scale({s})" fill="{color}" stroke="{shade(color, 0.85)}" stroke-width="3">'
            '<ellipse cx="-44" cy="8" rx="40" ry="24"/><ellipse cx="44" cy="6" rx="46" ry="26"/>'
            '<ellipse cx="0" cy="-14" rx="48" ry="36"/><ellipse cx="0" cy="12" rx="70" ry="22" stroke="none"/></g>')


def clouds(stage: Stage, specs: list[tuple[float, float, float]], drift: float = 60, color: str = "#fff") -> str:
    out = []
    for i, (x, y, s) in enumerate(specs):
        style = stage.loop("transform", [(0, "translateX(0px)"), (0.5, f"translateX({drift}px)"), (1, "translateX(0px)")],
                           18 + i * 3, "cloud", delay=i * 2.3)
        out.append(g(cloud(x, y, s, color), style))
    return "".join(out)


# ---------------------------------------------------------------- town
def house(x: float, base: float, w: float, h: float, wall: str, roof: str, rnd: random.Random, lit: bool = False) -> str:
    rh = h * 0.55
    win = "#ffe7a3" if lit else "#bfe3f2"
    wins = []
    cols = max(1, int(w // 46))
    for c in range(cols):
        wx = x + (c + 0.5) * w / cols - 12
        wins.append(f'<rect x="{wx}" y="{base - h + 16}" width="24" height="22" rx="2" fill="{win}" {THIN}/>'
                    f'<path d="M{wx + 12},{base - h + 16} V{base - h + 38}" stroke="{INK}" stroke-width="2"/>')
    door = ""
    if w > 70:
        dx = x + w * (0.2 if rnd.random() < 0.5 else 0.66)
        door = (f'<rect x="{dx}" y="{base - 40}" width="22" height="40" rx="2" fill="{shade(wall, 0.6)}" {THIN}/>'
                f'<circle cx="{dx + 17}" cy="{base - 20}" r="2" fill="#ffd23f"/>')
    roof_d = f"M{x - 12},{base - h} L{x + w / 2},{base - h - rh} L{x + w + 12},{base - h} Z"
    if rnd.random() < 0.45:
        roof_d = f"M{x - 12},{base - h} L{x + 14},{base - h - rh} L{x + w - 14},{base - h - rh} L{x + w + 12},{base - h} Z"
    chimney = (f'<rect x="{x + w * 0.7}" y="{base - h - rh * 0.9}" width="12" height="{rh * 0.5}" fill="{shade(wall, 0.75)}" {THIN}/>'
               if rnd.random() < 0.4 else "")
    return (chimney + f'<rect x="{x}" y="{base - h}" width="{w}" height="{h}" fill="{wall}" {THIN}/>'
            f'<rect x="{x + w * 0.62}" y="{base - h}" width="{w * 0.38}" height="{h}" fill="{shade(wall, 0.9)}"/>'
            + "".join(wins) + door +
            f'<path d="{roof_d}" fill="url(#tiles-{roof})" {THIN}/>')


def tree(x: float, base: float, s: float = 1.0, color: str = "#4fa860") -> str:
    return (f'<g transform="translate({x},{base}) scale({s})"><rect x="-7" y="-52" width="14" height="52" fill="#7a4a2a" {THIN}/>'
            f'<circle cx="-22" cy="-62" r="28" fill="{shade(color, 0.85)}" {THIN}/><circle cx="20" cy="-66" r="30" fill="{color}" {THIN}/>'
            f'<circle cx="0" cy="-92" r="32" fill="{color}" {THIN}/><circle cx="8" cy="-100" r="10" fill="#fff" opacity="0.18"/></g>')


def hill_town(seed: int, width: float = W, mood: str = "day", lit: bool = False) -> str:
    rnd = random.Random(seed)
    walls = ["#f6efe0", "#f2d9b5", "#e8f0f2", "#f7e3d3", "#dfe8d0", "#f9f2c9"]
    roofs = ["red", "blue", "green", "brown"]
    fade = {"day": 1.0, "rain": 0.82, "storm": 0.7, "dusk": 0.85, "night": 0.55}[mood]
    hill = shade("#7cc576", fade)
    far = shade("#a6d9a0", fade)
    out = [f'<path d="M0,400 Q{width * 0.2},300 {width * 0.45},360 T{width},330 V{H} H0 Z" fill="{far}"/>']
    for row, (base, sc) in enumerate(((392, 0.55), (452, 0.75), (520, 0.95))):
        x = -40 + rnd.random() * 40
        row_svg = []
        while x < width + 40:
            w = (70 + rnd.random() * 70) * sc
            h = (52 + rnd.random() * 46) * sc
            row_svg.append(house(x, base + rnd.random() * 10, w, h, shade(rnd.choice(walls), fade),
                                 rnd.choice(roofs), rnd, lit))
            if rnd.random() < 0.35:
                row_svg.append(tree(x + w + 14 * sc, base + 8, 0.6 * sc, shade("#4fa860", fade)))
            x += w + (16 + rnd.random() * 26) * sc
        out.append(f'<g opacity="{0.75 + row * 0.12:.2f}">' + "".join(row_svg) + "</g>")
        if row == 1:
            out.append(f'<path d="M0,470 Q{width * 0.3},430 {width * 0.6},460 T{width},450 V{H} H0 Z" fill="{hill}" opacity="0.6"/>')
    return "".join(out)


def power_lines(width: float, y: float = 250, gap: float = 420) -> str:
    poles, wires = [], []
    xs = [60 + i * gap for i in range(int(width // gap) + 2)]
    for x in xs:
        poles.append(f'<rect x="{x - 7}" y="{y}" width="14" height="{H - y}" fill="#8a7a6a" {THIN}/>'
                     f'<rect x="{x - 40}" y="{y + 18}" width="80" height="8" fill="#6e6255" {THIN}/>')
    for a, b in zip(xs, xs[1:]):
        for dy in (20, 26):
            wires.append(f'<path d="M{a - 36},{y + dy} Q{(a + b) / 2},{y + dy + 40} {b - 36},{y + dy}" fill="none" stroke="#2b2b30" stroke-width="2"/>'
                         f'<path d="M{a + 36},{y + dy} Q{(a + b) / 2},{y + dy + 40} {b + 36},{y + dy}" fill="none" stroke="#2b2b30" stroke-width="2"/>')
    return "".join(wires) + "".join(poles)


def street(width: float = W, y: float = 600, mood: str = "day") -> str:
    k = {"day": 1.0, "rain": 0.85, "storm": 0.75, "dusk": 0.9, "night": 0.6}[mood]
    wet = mood in ("rain", "storm")
    fence = "".join(f'<rect x="{x}" y="{y - 92}" width="16" height="70" rx="3" fill="{shade("#f4efe6", k)}" {THIN}/>'
                    for x in range(0, int(width), 26))
    out = (f'<rect x="0" y="{y - 70}" width="{width}" height="12" fill="{shade("#ddd3c2", k)}" {THIN}/>{fence}'
           f'<rect x="0" y="{y - 24}" width="{width}" height="30" fill="{shade("#cfc6b8", k)}"/>'
           f'<path d="M0,{y - 24} H{width}" stroke="{INK}" stroke-width="3"/>'
           f'<rect x="0" y="{y + 6}" width="{width}" height="{H - y}" fill="url(#asphalt)"/>'
           f'<rect x="0" y="{y + 6}" width="{width}" height="{H - y}" fill="#000" opacity="{1 - k:.2f}"/>'
           f'<path d="M0,{y + 6} H{width}" stroke="{INK}" stroke-width="4"/>'
           f'<path d="M0,{y + 70} H{width}" stroke="#f2f2f2" stroke-width="6" stroke-dasharray="60 40"/>')
    if wet:
        out += "".join(f'<ellipse cx="{x}" cy="{y + 40 + (x % 3) * 12}" rx="{40 + x % 30}" ry="7" fill="#9fb3c9" opacity="0.6"/>'
                       for x in range(80, int(width), 230))
    return out


# ---------------------------------------------------------------- weather
def rain(stage: Stage, width: float = W, height: float = H, density: int = 90, color: str = "#dbe9ff",
         speed: float = 0.55, seed: int = 1, slant: float = -6) -> str:
    rnd = random.Random(seed)
    drops = "".join(
        f'<path d="M{rnd.random() * (width + 100):.0f},{rnd.random() * height:.0f} l{slant},22" stroke="{color}" '
        f'stroke-width="{2 + rnd.random() * 1.5:.1f}" stroke-linecap="round" opacity="{0.45 + rnd.random() * 0.45:.2f}"/>'
        for _ in range(density))
    sheet = f"<g>{drops}</g><g transform='translate(0,{-height})'>{drops}</g>"
    style = stage.loop("transform", [(0, "translate(0px,0px)"), (1, f"translate({-slant * height / 22:.0f}px,{height}px)")],
                       speed, "rain", ease="linear")
    return g(sheet, style)


def personal_cloud(stage: Stage, kind: str) -> str:
    """Small weather cloud drawn around (0,0): sun | rain | storm | snow | rainbow."""
    if kind == "sun":
        rays = "".join(f'<path d="M0,-46 L0,-62" transform="rotate({a})" stroke="#ffcf3f" stroke-width="7" stroke-linecap="round"/>' for a in range(0, 360, 30))
        spin = stage.loop("transform", [(0, "rotate(0deg)"), (1, "rotate(360deg)")], 9, "sun", ease="linear")
        return g(rays, spin) + f'<circle r="38" fill="#ffd94a" {OUT}/><circle r="28" fill="#ffe98a"/>'
    base = cloud(0, 0, 0.62, "#8d97a8" if kind != "snow" else "#e8eef6")
    if kind == "rain" or kind == "storm":
        drops = "".join(f'<path d="M{x},34 l-3,16" stroke="#8cc4ff" stroke-width="4" stroke-linecap="round"/>' for x in range(-36, 40, 14))
        fall = stage.loop("transform", [(0, "translateY(0px)"), (1, "translateY(28px)")], 0.35, "drip", ease="linear")
        out = base + g(drops, fall)
        if kind == "storm":
            bolt = f'<path d="M4,24 L-10,58 L4,58 L-6,92 L22,46 L8,46 L18,24 Z" fill="#ffe14a" {THIN}/>'
            out += g(bolt, stage.loop("opacity", [(0, "0"), (0.45, "0"), (0.5, "1"), (0.62, "1"), (0.66, "0"), (1, "0")], 1.3, "bolt", ease="steps(1,end)"))
        return out
    if kind == "snow":
        flakes = "".join(f'<circle cx="{x}" cy="{40 + (x % 3) * 9}" r="4" fill="#fff" {THIN}/>' for x in range(-34, 40, 17))
        fall = stage.loop("transform", [(0, "translateY(0px)"), (1, "translateY(26px)")], 0.9, "snow", ease="linear")
        return base + g(flakes, fall)
    raise ValueError(kind)


def rainbow(cx: float, cy: float, r: float, width: float = 18) -> str:
    colors = ["#ff4d4d", "#ff9f40", "#ffe04a", "#5fd068", "#4aa8ff", "#7a5cff"]
    return "".join(f'<path d="M{cx - r + i * width},{cy} A{r - i * width},{r - i * width} 0 0 1 {cx + r - i * width},{cy}" '
                   f'fill="none" stroke="{c}" stroke-width="{width + 1}" opacity="0.85"/>' for i, c in enumerate(colors))


def sun(x: float, y: float, r: float = 70) -> str:
    return f'<circle cx="{x}" cy="{y}" r="{r * 1.8}" fill="url(#sun-glow)"/><circle cx="{x}" cy="{y}" r="{r}" fill="#fff1a8"/>'


# ---------------------------------------------------------------- interiors
def room(window_sky: str, stage: Stage, weather: str = "", floor_y: float = 560) -> str:
    """Bedroom: wallpaper, window with weather, desk, shelf, bed, rug."""
    win_x, win_y, ww, wh = 470, 110, 300, 210
    inside = sky(window_sky, ww)
    if weather == "rain":
        inside += rain(stage, ww, wh, 26, "#e6f0ff", 0.5, seed=7)
    window = (f'<g transform="translate({win_x},{win_y})"><clipPath id="winclip"><rect width="{ww}" height="{wh}"/></clipPath>'
              f'<g clip-path="url(#winclip)">{inside}<path d="M0,{wh - 40} Q80,{wh - 80} 160,{wh - 50} T{ww},{wh - 60} V{wh} H0 Z" fill="#7d9c86" opacity="0.6"/></g>'
              f'<rect width="{ww}" height="{wh}" fill="none" stroke="#8a5a33" stroke-width="14"/>'
              f'<path d="M{ww / 2},0 V{wh} M0,{wh / 2} H{ww}" stroke="#8a5a33" stroke-width="9"/>'
              f'<path d="M-20,-14 H{ww + 20}" stroke="#6b4426" stroke-width="10" stroke-linecap="round"/>'
              f'<path d="M-10,-10 Q20,{wh * 0.5} -6,{wh + 20} L-30,{wh + 20} L-34,-10 Z" fill="#e8705a" {THIN}/>'
              f'<path d="M{ww + 10},-10 Q{ww - 20},{wh * 0.5} {ww + 6},{wh + 20} L{ww + 30},{wh + 20} L{ww + 34},-10 Z" fill="#e8705a" {THIN}/></g>')
    desk = (f'<g transform="translate(880,{floor_y})"><rect x="0" y="-120" width="240" height="18" fill="#a8703f" {OUT}/>'
            f'<rect x="12" y="-102" width="18" height="102" fill="#8a5a33" {THIN}/><rect x="200" y="-102" width="30" height="102" fill="#8a5a33" {THIN}/>'
            f'<path d="M40,-120 L52,-168 L76,-168" fill="none" stroke="#3b3b45" stroke-width="6"/><path d="M64,-178 L96,-168 L84,-150 Z" fill="#ffcf3f" {THIN}/>'
            f'<rect x="120" y="-150" width="60" height="30" rx="3" fill="#4f74b8" {THIN}/><rect x="126" y="-162" width="48" height="12" fill="#e5483b" {THIN}/></g>')
    shelf = ('<g transform="translate(120,150)"><rect width="200" height="12" fill="#8a5a33" stroke="#231a1f" stroke-width="3"/>'
             + "".join(f'<rect x="{10 + i * 26}" y="{-60 + (i % 3) * 8}" width="22" height="{60 - (i % 3) * 8}" fill="{c}" stroke="#231a1f" stroke-width="2.5"/>'
                       for i, c in enumerate(["#e5483b", "#3fae74", "#4f74b8", "#ffd23f", "#b48cff", "#ff9f43", "#5fc8d8"])) + "</g>")
    bed = (f'<g transform="translate(40,{floor_y})"><rect x="0" y="-110" width="330" height="80" rx="16" fill="#4f74b8" {OUT}/>'
           f'<rect x="-14" y="-170" width="36" height="170" rx="10" fill="#8a5a33" {OUT}/>'
           f'<ellipse cx="80" cy="-110" rx="60" ry="22" fill="#fff" {OUT}/>'
           f'<path d="M120,-118 Q220,-140 330,-118 L330,-60 L120,-60 Z" fill="#ffd23f" {OUT}/></g>')
    rug = f'<ellipse cx="640" cy="{floor_y + 70}" rx="260" ry="40" fill="#e8705a" {THIN}/><ellipse cx="640" cy="{floor_y + 70}" rx="200" ry="28" fill="none" stroke="#ffd9a0" stroke-width="5"/>'
    return (f'<rect width="{W}" height="{floor_y}" fill="url(#wallpaper)"/>'
            f'<rect y="{floor_y}" width="{W}" height="{H - floor_y}" fill="url(#wood)"/>'
            f'<rect y="{floor_y - 10}" width="{W}" height="14" fill="#8a5a33" {THIN}/>'
            + window + shelf + desk + bed + rug)


def overlay() -> str:
    return (f'<rect width="{W}" height="{H}" fill="url(#vignette)" pointer-events="none"/>'
            f'<rect width="{W}" height="{H}" filter="url(#grain)" opacity="0.10" pointer-events="none"/>')
