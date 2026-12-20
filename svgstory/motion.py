"""CodeVideo motion as CSS @keyframes (the Qwen-SVG CodeVideo convention).

Every timeline animation spans the whole piece (duration = total, percent
stops), so one clock drives everything and the file is seekable with the Web
Animations API (decoder.js `seek`). Discrete switches (poses, mouth shapes,
scene cuts) use steps(1,end). Ambient cycles (blink, walk swing, flame) are
short infinite animations - also seekable.

Rule: one animated property per element. Nest <g>s to combine translate /
rotate / scale; a parent <g transform="translate(px,py)"> sets the pivot.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

Stop = tuple[float, str]


def _pct(t: float, total: float) -> str:
    return f"{min(100.0, max(0.0, 100.0 * t / total)):.4f}".rstrip("0").rstrip(".") + "%"


@dataclass
class Stage:
    total: float
    css: list[str] = field(default_factory=list)
    count: int = 0

    def _name(self, hint: str) -> str:
        self.count += 1
        # CSS identifiers cannot contain '|' or spaces (rig passes "wide|happy"
        # as a mouth layer name); an invalid @keyframes rule is dropped whole,
        # which silently leaves the element at opacity 1. Slugify instead.
        slug = re.sub(r"[^A-Za-z0-9_-]+", "_", hint).strip("_") or "a"
        return f"kf_{slug}_{self.count}"

    def track(self, prop: str, stops: list[tuple[float, str]], hint: str = "a",
              discrete: bool = False, ease: str = "linear") -> str:
        """Timeline animation of one CSS property. Returns a style attribute value."""
        stops = sorted(stops, key=lambda s: s[0])
        if not stops:
            return ""
        merged: dict[str, str] = {}
        if stops[0][0] > 0:
            merged["0%"] = stops[0][1]
        for t, v in stops:
            merged[_pct(t, self.total)] = v
        if stops[-1][0] < self.total:
            merged["100%"] = stops[-1][1]
        name = self._name(hint)
        body = " ".join(f"{p}{{{prop}:{v}}}" for p, v in merged.items())
        self.css.append(f"@keyframes {name}{{{body}}}")
        timing = "steps(1,end)" if discrete else ease
        return f"animation:{name} {self.total:.3f}s {timing} 0s 1 both"

    def loop(self, prop: str, frames: list[tuple[float, str]], period: float,
             hint: str = "loop", ease: str = "ease-in-out", delay: float = 0.0) -> str:
        """Infinite cycle; frames use fractions 0..1 of the period."""
        name = self._name(hint)
        body = " ".join(f"{f * 100:.2f}%{{{prop}:{v}}}" for f, v in frames)
        self.css.append(f"@keyframes {name}{{{body}}}")
        return f"animation:{name} {period:.3f}s {ease} {-delay:.3f}s infinite both"

    # ------------------------------------------------------------ helpers
    def show(self, spans: list[tuple[float, float]], hint: str = "vis") -> str:
        """Visible (opacity 1) only inside spans."""
        stops: list[tuple[float, str]] = [(0.0, "0")]
        for a, b in spans:
            stops += [(a, "1"), (b, "0")]
        return self.track("opacity", stops, hint, discrete=True)

    def translate(self, keys: list[tuple[float, float, float]], hint: str = "pos", ease: str = "linear") -> str:
        return self.track("transform", [(t, f"translate({x:.1f}px,{y:.1f}px)") for t, x, y in keys], hint, ease=ease)

    def rotate(self, keys: list[tuple[float, float]], hint: str = "rot", ease: str = "ease-in-out",
               discrete: bool = False) -> str:
        return self.track("transform", [(t, f"rotate({a:.1f}deg)") for t, a in keys], hint, discrete, ease)

    def scale(self, keys: list[tuple[float, float, float]], hint: str = "scl", ease: str = "ease-in-out",
              discrete: bool = False) -> str:
        return self.track("transform", [(t, f"scale({sx:.3f},{sy:.3f})") for t, sx, sy in keys], hint, discrete, ease)

    def style(self) -> str:
        return "<style>\n" + "\n".join(self.css) + "\n</style>"


def g(inner: str, style: str = "", transform: str = "", extra: str = "") -> str:
    attrs = ""
    if transform:
        attrs += f' transform="{transform}"'
    if style:
        attrs += f' style="{style}"'
    if extra:
        attrs += f" {extra}"
    return f"<g{attrs}>{inner}</g>"
