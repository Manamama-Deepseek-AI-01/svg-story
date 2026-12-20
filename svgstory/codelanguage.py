"""CodeLanguage: text as editable <text> or as drawn ink <path>s.

- typeset(): plain <text> (editable, selectable, any language the font covers).
- ink(): converts a string to glyph outline paths with fontTools ("ink" paths),
  optional write-on animation (outline traced, then filled).
- hanzi(): CJK calligraphy using Make Me a Hanzi data: each stroke has an ink
  outline + a "median" (the brush path in writing order). The median is drawn
  as a thick dashed stroke clipped by the outline, so strokes appear in the
  real stroke order. Data: data/graphics.txt (scripts/fetch_hanzi.sh).
"""
from __future__ import annotations

import json
from functools import lru_cache
from html import escape
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

from .motion import Stage

HANZI_DATA = Path(__file__).resolve().parents[1] / "data" / "graphics.txt"


def typeset(text: str, x: float, y: float, size: float, fill: str = "#222",
            family: str = "'Chalkboard SE', 'Comic Sans MS', sans-serif",
            anchor: str = "middle", extra: str = "") -> str:
    return (f'<text x="{x}" y="{y}" font-size="{size}" font-family="{family}" '
            f'text-anchor="{anchor}" fill="{fill}" {extra}>{escape(text)}</text>')


@lru_cache(maxsize=8)
def _font(path: str, number: int) -> TTFont:
    return TTFont(path, fontNumber=number)


def ink_path(text: str, font_path: str, size: float, x: float, y: float,
             font_number: int = 0, anchor: str = "middle") -> str:
    """Return the `d` of all glyph outlines for `text` (baseline at y)."""
    font = _font(font_path, font_number)
    glyphs, cmap = font.getGlyphSet(), font.getBestCmap()
    scale = size / font["head"].unitsPerEm
    names = [cmap.get(ord(ch), ".notdef") for ch in text]
    width = sum(glyphs[n].width for n in names) * scale
    cursor = x - {"start": 0, "middle": width / 2, "end": width}[anchor]
    pen = SVGPathPen(glyphs)
    for name in names:
        glyphs[name].draw(TransformPen(pen, (scale, 0, 0, -scale, cursor, y)))
        cursor += glyphs[name].width * scale
    return pen.getCommands()


def ink(stage: Stage, text: str, font_path: str, size: float, x: float, y: float, fill: str,
        begin: float, dur: float = 1.5, stroke: str = "#1b1b1b", font_number: int = 0) -> str:
    """Glyph outlines that trace themselves (stroke), then fill in."""
    d = ink_path(text, font_path, size, x, y, font_number)
    trace = stage.track("stroke-dashoffset", [(begin, "1"), (begin + dur * 0.7, "0")], "ink")
    fill_in = stage.track("fill-opacity", [(begin + dur * 0.55, "0"), (begin + dur, "1")], "inkfill")
    return (f'<path d="{d}" fill="{fill}" style="{fill_in}"/>'
            f'<path d="{d}" fill="none" stroke="{stroke}" stroke-width="{max(1.5, size / 40):.1f}" '
            f'pathLength="1" stroke-dasharray="1 1" style="{trace}"/>')


@lru_cache(maxsize=1)
def _hanzi_table() -> dict[str, dict]:
    if not HANZI_DATA.exists():
        raise FileNotFoundError(f"{HANZI_DATA} missing - run scripts/fetch_hanzi.sh")
    table = {}
    with HANZI_DATA.open(encoding="utf-8") as fh:
        for line in fh:
            entry = json.loads(line)
            table[entry["character"]] = entry
    return table


def hanzi(stage: Stage, chars: str, x: float, y: float, size: float, begin: float,
          per_stroke: float = 0.22, color: str = "#111", uid: str = "hz") -> str:
    """Write CJK characters stroke by stroke in true stroke order.

    Each stroke = ink outline (clip) + median (brush path, writing order) drawn as a
    thick dashed stroke whose dashoffset animates 1 -> 0.
    """
    table = _hanzi_table()
    scale = size / 1024
    out, t = [], begin
    for ci, ch in enumerate(chars):
        data = table.get(ch)
        if data is None:
            raise KeyError(f"no stroke data for {ch!r}")
        gx = x + ci * size
        parts = [f'<g transform="translate({gx:.1f},{y:.1f}) scale({scale:.5f},{-scale:.5f}) translate(0,-900)">']
        for si, (outline, median) in enumerate(zip(data["strokes"], data["medians"])):
            cid = f"{uid}-{ci}-{si}"
            pts = " ".join(f"{px},{py}" for px, py in median)
            draw = stage.track("stroke-dashoffset", [(t, "1"), (t + per_stroke, "0")], "brush")
            parts.append(
                f'<clipPath id="{cid}"><path d="{outline}"/></clipPath>'
                f'<polyline points="{pts}" clip-path="url(#{cid})" fill="none" stroke="{color}" '
                f'stroke-width="140" stroke-linecap="round" stroke-linejoin="round" pathLength="1" '
                f'stroke-dasharray="1 1" style="{draw}"/>')
            t += per_stroke
        parts.append("</g>")
        out.append("".join(parts))
        t += per_stroke
    return "\n".join(out)
