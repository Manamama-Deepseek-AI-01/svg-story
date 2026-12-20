"""Robot parts for rig.Actor: screen faces (expressions drawn as light shapes).

Kumo  - mint cloud-shaped head, navy screen face, tummy drawer, hover pads.
Pico  - Kumo's tiny pink sister, round head, two antenna bows.
Pip   - cream shell hover-bot with orange trim and twin jets (episode 1).
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import count

from .kids import INK, OUT, THIN, shade
from .rig import Dims, Parts

_ids = count(1)
GLOW = "#7ff6e6"


def _flame(x: float, y: float, s: float = 1.0) -> str:
    return (f'<g transform="translate({x},{y}) scale({s})">'
            f'<ellipse cx="0" cy="10" rx="9" ry="15" fill="#ffb238" opacity="0.9" '
            f'style="animation:flicker 0.18s ease-in-out infinite alternate;transform-box:fill-box;transform-origin:50% 0%"/>'
            f'<ellipse cx="0" cy="6" rx="4" ry="7" fill="#fff6c9"/></g>')


FLAME_CSS = "@keyframes flicker{0%{transform:scaleY(0.75)}100%{transform:scaleY(1.2)}}"


@dataclass(frozen=True)
class ScreenFace:
    """Expression set drawn as light on a dark screen centred at (0, cy)."""
    cy: float
    dx: float
    color: str = GLOW

    def eyes(self, emotion: str, look: str) -> str:
        c, cy, out = self.color, self.cy, []
        for s in (-1, 1):
            x = s * self.dx
            if emotion == "happy":
                out.append(f'<path d="M{x - 10},{cy + 3} Q{x},{cy - 11} {x + 10},{cy + 3}" fill="none" stroke="{c}" stroke-width="6" stroke-linecap="round"/>')
            elif emotion == "sad":
                out.append(f'<g style="{look}"><path d="M{x - 9},{cy - 2 + s * 3} L{x + 9},{cy - 2 - s * 3} L{x + 8},{cy + 9} L{x - 8},{cy + 9} Z" fill="{c}"/></g>')
            elif emotion == "angry":
                out.append(f'<g style="{look}"><path d="M{x - 10},{cy - 6 - s * 5} L{x + 10},{cy - 6 + s * 5} L{x + 9},{cy + 9} L{x - 9},{cy + 9} Z" fill="{c}"/></g>')
            elif emotion == "surprised":
                out.append(f'<g style="{look}"><circle cx="{x}" cy="{cy}" r="12" fill="none" stroke="{c}" stroke-width="5"/>'
                           f'<circle cx="{x}" cy="{cy}" r="4" fill="{c}"/></g>')
            elif emotion == "smug":
                out.append(f'<g style="{look}"><rect x="{x - 10}" y="{cy}" width="20" height="9" rx="4" fill="{c}"/></g>')
            else:
                out.append(f'<g style="{look}"><rect x="{x - 9}" y="{cy - 11}" width="18" height="22" rx="8" fill="{c}"/>'
                           f'<rect x="{x - 4}" y="{cy - 8}" width="5" height="7" rx="2" fill="#fff" opacity="0.8"/></g>')
        return "".join(out)

    def mouth(self, shape: str, emotion: str, my: float) -> str:
        c = self.color
        if shape == "closed":
            if emotion == "sad":
                return f'<path d="M-11,{my + 5} Q0,{my - 4} 11,{my + 5}" fill="none" stroke="{c}" stroke-width="4" stroke-linecap="round"/>'
            if emotion in ("happy", "smug"):
                return f'<path d="M-13,{my - 2} Q0,{my + 10} 13,{my - 2}" fill="none" stroke="{c}" stroke-width="4" stroke-linecap="round"/>'
            if emotion == "surprised":
                return f'<circle cx="0" cy="{my + 2}" r="5" fill="none" stroke="{c}" stroke-width="4"/>'
            return f'<path d="M-10,{my + 1} L10,{my + 1}" stroke="{c}" stroke-width="4" stroke-linecap="round"/>'
        if shape == "small":
            return f'<rect x="-10" y="{my - 3}" width="20" height="9" rx="4.5" fill="{c}"/>'
        if shape == "o":
            return f'<ellipse cx="0" cy="{my + 2}" rx="7" ry="9" fill="{c}"/>'
        return f'<path d="M-14,{my - 4} L14,{my - 4} Q14,{my + 12} 0,{my + 12} Q-14,{my + 12} -14,{my - 4} Z" fill="{c}"/>'


def _cloud_path(r: float, cy: float) -> str:
    """Cloud-shaped head outline: five bumps on top, flat-rounded chin."""
    w = r * 1.15
    return (f"M{-w},{cy + r * 0.35} "
            f"C{-w - r * 0.35},{cy - r * 0.1} {-w * 0.85},{cy - r * 0.75} {-w * 0.55},{cy - r * 0.62} "
            f"C{-w * 0.55},{cy - r * 1.12} {-w * 0.05},{cy - r * 1.15} {0},{cy - r * 0.86} "
            f"C{w * 0.12},{cy - r * 1.2} {w * 0.68},{cy - r * 1.1} {w * 0.58},{cy - r * 0.6} "
            f"C{w * 0.9},{cy - r * 0.78} {w + r * 0.35},{cy - r * 0.1} {w},{cy + r * 0.35} "
            f"C{w * 0.95},{cy + r * 0.95} {-w * 0.95},{cy + r * 0.95} {-w},{cy + r * 0.35} Z")


class Kumo(Parts):
    BODY = "#8fe0c4"

    def __init__(self, body: str = BODY, accent: str = "#ff9f43", small: bool = False):
        self.c, self.accent, self.small = body, accent, small
        self.uid = f"r{next(_ids)}"
        self.r = 60
        self.cy = -48
        self.face = ScreenFace(cy=self.cy - 2, dx=22)
        self.dims = Dims(hip_y=-34, leg_x=20, shoulder_x=44, shoulder_y=-96, neck_y=-104,
                         eye_y=self.cy - 2, eye_dx=22, hover=True)

    def back(self) -> str:
        glow = "".join(f'<ellipse cx="{x}" cy="8" rx="20" ry="6" fill="{GLOW}" opacity="0.55" '
                       f'style="animation:flicker 0.5s ease-in-out infinite alternate;transform-box:fill-box;transform-origin:50% 50%"/>'
                       for x in (-20, 20))
        return f'<ellipse cx="0" cy="26" rx="46" ry="8" fill="#000" opacity="0.13"/>{glow}'

    def leg(self, side: int) -> str:
        return (f'<rect x="-13" y="-6" width="26" height="30" rx="12" fill="{self.c}" {OUT}/>'
                f'<ellipse cx="0" cy="26" rx="19" ry="8" fill="#e9f7f3" {OUT}/>'
                f'<ellipse cx="0" cy="27" rx="11" ry="3.5" fill="{GLOW}"/>')

    def torso(self) -> str:
        c, cid = self.c, f"{self.uid}b"
        body = "M-50,-100 Q0,-122 50,-100 Q62,-60 46,-30 Q0,-14 -46,-30 Q-62,-60 -50,-100 Z"
        return (f'<clipPath id="{cid}"><path d="{body}"/></clipPath>'
                f'<path d="{body}" fill="{c}" {OUT}/>'
                f'<g clip-path="url(#{cid})"><ellipse cx="44" cy="-60" rx="26" ry="60" fill="{shade(c, 0.87)}"/></g>'
                f'<path d="M-34,-92 Q0,-104 34,-92 Q42,-62 32,-40 Q0,-30 -32,-40 Q-42,-62 -34,-92 Z" fill="#f4fbf8" {THIN}/>'
                f'<rect x="-26" y="-74" width="52" height="24" rx="7" fill="{self.accent}" {OUT}/>'
                f'<rect x="-9" y="-66" width="18" height="7" rx="3.5" fill="#fff3dd" {THIN}/>'
                f'<circle cx="-30" cy="-82" r="3" fill="{shade(c, 0.6)}"/><circle cx="30" cy="-82" r="3" fill="{shade(c, 0.6)}"/>')

    def arm(self, side: int) -> str:
        return (f'<rect x="-11" y="-6" width="22" height="40" rx="11" fill="{self.c}" {OUT}/>'
                f'<circle cx="0" cy="40" r="14" fill="#f4fbf8" {OUT}/>')

    def head(self) -> str:
        c, cy, r, cid = self.c, self.cy, self.r, f"{self.uid}h"
        d = _cloud_path(r, cy)
        vents = "".join(f'<rect x="{s * (r * 1.15 + 2) - 6}" y="{cy - 8}" width="12" height="30" rx="6" fill="{self.accent}" {OUT}/>'
                        for s in (-1, 1))
        return (vents + f'<clipPath id="{cid}"><path d="{d}"/></clipPath>'
                f'<path d="{d}" fill="{c}" {OUT}/>'
                f'<g clip-path="url(#{cid})"><ellipse cx="{r}" cy="{cy}" rx="{r * 0.5}" ry="{r * 1.3}" fill="{shade(c, 0.88)}"/>'
                f'<ellipse cx="{-r * 0.45}" cy="{cy - r * 0.75}" rx="{r * 0.3}" ry="{r * 0.12}" fill="#fff" opacity="0.5"/></g>'
                f'<rect x="-50" y="{cy - 32}" width="100" height="70" rx="24" fill="#1c2a45" {OUT}/>'
                f'<rect x="-42" y="{cy - 26}" width="30" height="8" rx="4" fill="#fff" opacity="0.12"/>')

    def eyes(self, emotion: str, look: str) -> str:
        return self.face.eyes(emotion, look)

    def mouth(self, shape: str, emotion: str) -> str:
        return self.face.mouth(shape, emotion, self.cy + 24)


class Pico(Kumo):
    BODY = "#ffa6cf"

    def __init__(self):
        super().__init__(body=self.BODY, accent="#b48cff")

    def head(self) -> str:
        c, cy, cid = self.c, self.cy, f"{self.uid}h"
        bows = "".join(
            f'<line x1="{s * 26}" y1="{cy - 52}" x2="{s * 36}" y2="{cy - 86}" stroke="{INK}" stroke-width="4"/>'
            f'<g transform="translate({s * 36},{cy - 90})"><path d="M0,0 L-16,-10 L-16,10 Z M0,0 L16,-10 L16,10 Z" fill="#ff5d8f" {THIN}/>'
            f'<circle r="5" fill="#ffd166" {THIN}/></g>' for s in (-1, 1))
        return (bows + f'<clipPath id="{cid}"><ellipse cx="0" cy="{cy}" rx="64" ry="58"/></clipPath>'
                f'<ellipse cx="0" cy="{cy}" rx="64" ry="58" fill="{c}" {OUT}/>'
                f'<g clip-path="url(#{cid})"><ellipse cx="60" cy="{cy}" rx="30" ry="70" fill="{shade(c, 0.88)}"/></g>'
                f'<rect x="-48" y="{cy - 30}" width="96" height="66" rx="26" fill="#3a1f3d" {OUT}/>')


class Pip(Parts):
    """Episode-1 hover-bot: one shell (screen head on a jet body)."""

    def __init__(self):
        self.uid = f"p{next(_ids)}"
        self.face = ScreenFace(cy=-36, dx=21)
        self.dims = Dims(hip_y=-30, leg_x=30, shoulder_x=58, shoulder_y=-70, neck_y=-74,
                         eye_y=-36, eye_dx=21, hover=True)

    def back(self) -> str:
        return '<ellipse cx="0" cy="34" rx="42" ry="7" fill="#000" opacity="0.13"/>'

    def leg(self, side: int) -> str:
        return (f'{_flame(0, 6)}<rect x="-13" y="-10" width="26" height="18" rx="6" fill="#9aa4b1" {OUT}/>')

    def torso(self) -> str:
        return (f'<path d="M-60,-72 L60,-72 L60,-44 Q60,-20 32,-20 L-32,-20 Q-60,-20 -60,-44 Z" fill="#f08a24" {OUT}/>'
                f'<rect x="-30" y="-62" width="60" height="22" rx="6" fill="#ffb35c" {THIN}/>'
                f'<rect x="-10" y="-55" width="20" height="7" rx="3.5" fill="#fff1d6" {THIN}/>')

    def arm(self, side: int) -> str:
        return (f'<path d="M0,0 Q{side * 10},18 {side * 6},36" fill="none" stroke="#9aa4b1" stroke-width="8" stroke-linecap="round"/>'
                f'<path d="M0,0 Q{side * 10},18 {side * 6},36" fill="none" stroke="{INK}" stroke-width="2" stroke-linecap="round" opacity="0.4"/>'
                f'<circle cx="{side * 6}" cy="40" r="10" fill="#f08a24" {OUT}/>')

    def head(self) -> str:
        cid = f"{self.uid}h"
        shell = "M-62,4 L-62,-70 Q-62,-102 -30,-102 L30,-102 Q62,-102 62,-70 L62,4 Z"
        return (f'<line x1="0" y1="-102" x2="0" y2="-132" stroke="{INK}" stroke-width="4"/>'
                f'<circle cx="0" cy="-138" r="9" fill="#ff4d4d" {THIN}/>'
                f'<clipPath id="{cid}"><path d="{shell}"/></clipPath>'
                f'<path d="{shell}" fill="#f4e6c8" {OUT}/>'
                f'<g clip-path="url(#{cid})"><rect x="34" y="-110" width="40" height="120" fill="{shade("#f4e6c8", 0.9)}"/></g>'
                f'<rect x="-46" y="-80" width="92" height="64" rx="18" fill="#17233b" {OUT}/>')

    def eyes(self, emotion: str, look: str) -> str:
        return self.face.eyes(emotion, look)

    def mouth(self, shape: str, emotion: str) -> str:
        return self.face.mouth(shape, emotion, -16)
