"""Humanoid parts kit (cartoon kids/adults) for rig.Actor.

Style: chunky 4px ink outline, flat fills + one cel-shade tone clipped to the
shape, big glossy eyes, blush. A character = a `Look` (colours + hair/outfit
SVG snippets) passed to `Kid`.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import count

from .rig import Dims, Parts

INK = "#231a1f"
OUT = f'stroke="{INK}" stroke-width="4" stroke-linejoin="round" stroke-linecap="round"'
THIN = f'stroke="{INK}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"'
_ids = count(1)


def shade(color: str, amount: float = 0.82) -> str:
    c = color.lstrip("#")
    c = "".join(ch * 2 for ch in c) if len(c) == 3 else c
    r, g_, b = (int(c[i:i + 2], 16) for i in (0, 2, 4))
    return "#{:02x}{:02x}{:02x}".format(*(int(v * amount) for v in (r, g_, b)))


@dataclass(frozen=True)
class Look:
    skin: str
    hair: str
    shirt: str
    bottom: str                 # shorts / trousers / skirt colour
    shoes: str
    socks: str = "#ffffff"
    bottom_kind: str = "shorts"   # shorts | pants | skirt | dress | overalls
    hair_back: str = ""           # SVG, head centre at (0,0), radius ~ head_r
    hair_front: str = ""
    torso_extra: str = ""         # drawn over the shirt (pockets, straps, logos)
    head_extra: str = ""          # glasses, caps (drawn last on head)
    torso_w: float = 74
    head_r: float = 58
    leg_len: float = 62
    eye_style: str = "round"      # round | lash | smug | small
    brow: str = ""                # brow colour (defaults to hair)
    brow_w: float = 4
    nose: bool = True


class Kid(Parts):
    def __init__(self, look: Look):
        self.k = look
        self.uid = f"k{next(_ids)}"
        hip = -(look.leg_len + 2)
        self.torso_h = 78
        top = hip - self.torso_h
        self.top = top
        self.head_cy = -(look.head_r * 0.78)
        self.dims = Dims(hip_y=hip + 6, leg_x=look.torso_w * 0.2, shoulder_x=look.torso_w / 2 - 6,
                         shoulder_y=top + 12, neck_y=top + 4, eye_y=self.head_cy + 4, eye_dx=look.head_r * 0.36)

    # ------------------------------------------------------------ body
    def leg(self, side: int) -> str:
        k = self.k
        n = k.leg_len
        upper = k.bottom if k.bottom_kind in ("pants", "overalls") else k.skin
        sock_h = 14 if k.bottom_kind != "pants" else 0
        leg = (f'<rect x="-10" y="-4" width="20" height="{n - 6}" rx="9" fill="{upper}" {OUT}/>'
               f'<rect x="-6" y="2" width="6" height="{n - 18}" rx="3" fill="{shade(upper, 0.88)}"/>')
        if sock_h:
            leg += f'<rect x="-10" y="{n - 6 - sock_h}" width="20" height="{sock_h}" rx="5" fill="{k.socks}" {OUT}/>'
        shoe = (f'<path d="M-14,{n - 10} Q-14,{n - 22} 2,{n - 20} Q{20},{n - 18} {22},{n - 4} '
                f'L{22},{n} L-14,{n} Z" fill="{k.shoes}" {OUT}/>'
                f'<path d="M-12,{n - 2} L20,{n - 2}" stroke="{shade(k.shoes, 0.6)}" stroke-width="4"/>')
        return leg + (shoe if side > 0 else f'<g transform="scale(-1,1)">{shoe}</g>')

    def torso(self) -> str:
        k, h, w, top = self.k, self.torso_h, self.k.torso_w, self.top
        cid = f"{self.uid}t"
        bottom_y = top + h
        if k.bottom_kind in ("dress",):
            shape = f"M{-w / 2 + 6},{top + 4} Q0,{top - 6} {w / 2 - 6},{top + 4} L{w / 2 + 12},{bottom_y + 6} Q0,{bottom_y + 14} {-w / 2 - 12},{bottom_y + 6} Z"
        else:
            shape = f"M{-w / 2 + 4},{top + 6} Q0,{top - 6} {w / 2 - 4},{top + 6} L{w / 2},{bottom_y - 4} Q0,{bottom_y + 4} {-w / 2},{bottom_y - 4} Z"
        out = (f'<clipPath id="{cid}"><path d="{shape}"/></clipPath>'
               f'<path d="{shape}" fill="{k.shirt}" {OUT}/>'
               f'<g clip-path="url(#{cid})"><ellipse cx="{w * 0.55}" cy="{top + h * 0.6}" rx="{w * 0.35}" ry="{h}" fill="{shade(k.shirt)}"/></g>')
        if k.bottom_kind in ("shorts", "pants", "skirt", "overalls"):
            flare = 10 if k.bottom_kind == "skirt" else 2
            bh = 24 if k.bottom_kind != "overalls" else 52
            by = bottom_y - bh + 6
            out += (f'<path d="M{-w / 2 + 1},{by} L{w / 2 - 1},{by} L{w / 2 + flare},{bottom_y + 6} Q0,{bottom_y + 12} '
                    f'{-w / 2 - flare},{bottom_y + 6} Z" fill="{k.bottom}" {OUT}/>')
            if k.bottom_kind == "overalls":
                out += (f'<path d="M{-w / 2 + 12},{top + 6} L{-w / 2 + 16},{by + 2} M{w / 2 - 12},{top + 6} L{w / 2 - 16},{by + 2}" '
                        f'stroke="{k.bottom}" stroke-width="10"/>'
                        f'<circle cx="{-w / 2 + 16}" cy="{by + 4}" r="4" fill="#f2c14e" {THIN}/>'
                        f'<circle cx="{w / 2 - 16}" cy="{by + 4}" r="4" fill="#f2c14e" {THIN}/>')
        return out + k.torso_extra

    def arm(self, side: int) -> str:
        k = self.k
        sleeve = (f'<path d="M-11,-6 Q0,-12 11,-6 L10,30 Q0,36 -10,30 Z" fill="{k.shirt}" {OUT}/>'
                  f'<rect x="-8" y="26" width="16" height="26" rx="8" fill="{k.skin}" {OUT}/>')
        hand = (f'<circle cx="0" cy="58" r="11" fill="{k.skin}" {OUT}/>'
                f'<path d="M{-9 * side},52 q{-6 * side},-2 {-6 * side},6" fill="none" {THIN}/>')
        return sleeve + hand

    # ------------------------------------------------------------ head
    def head(self) -> str:
        k, r, cy = self.k, self.k.head_r, self.head_cy
        cid = f"{self.uid}h"
        ears = "".join(f'<ellipse cx="{s * r * 0.98}" cy="{cy + 6}" rx="11" ry="14" fill="{k.skin}" {OUT}/>'
                       f'<path d="M{s * r * 0.98},{cy} q{s * 4},6 0,12" fill="none" stroke="{shade(k.skin, 0.75)}" stroke-width="3"/>'
                       for s in (-1, 1))
        face = (f'<clipPath id="{cid}"><ellipse cx="0" cy="{cy}" rx="{r}" ry="{r * 0.96}"/></clipPath>'
                f'<ellipse cx="0" cy="{cy}" rx="{r}" ry="{r * 0.96}" fill="{k.skin}" {OUT}/>'
                f'<g clip-path="url(#{cid})"><ellipse cx="{r * 0.95}" cy="{cy + r * 0.3}" rx="{r * 0.5}" ry="{r * 1.1}" '
                f'fill="{shade(k.skin, 0.9)}"/></g>')
        back = f'<g transform="translate(0,{cy})">{k.hair_back}</g>' if k.hair_back else ""
        return back + ears + face

    def face_static(self) -> str:
        k, cy, r = self.k, self.head_cy, self.k.head_r
        blush = "".join(f'<ellipse cx="{s * r * 0.55}" cy="{cy + r * 0.32}" rx="11" ry="6" fill="#ff7a8a" opacity="0.35"/>'
                        for s in (-1, 1))
        nose = (f'<path d="M-3,{cy + r * 0.2} q4,4 7,0" fill="none" stroke="{shade(k.skin, 0.6)}" stroke-width="3" stroke-linecap="round"/>'
                if k.nose else "")
        return blush + nose

    def head_front(self) -> str:
        k, cy = self.k, self.head_cy
        hair = f'<g transform="translate(0,{cy})">{k.hair_front}</g>' if k.hair_front else ""
        extra = f'<g transform="translate(0,{cy})">{k.head_extra}</g>' if k.head_extra else ""
        return hair + extra

    def eyes(self, emotion: str, look: str) -> str:
        k, cy, dx = self.k, self.dims.eye_y, self.dims.eye_dx
        brow_c = k.brow or k.hair
        out = []
        for s in (-1, 1):
            x = s * dx
            if emotion == "happy":
                out.append(f'<path d="M{x - 11},{cy + 2} Q{x},{cy - 12} {x + 11},{cy + 2}" fill="none" stroke="{INK}" stroke-width="5" stroke-linecap="round"/>')
            else:
                ry = {"surprised": 15, "smug": 8, "sad": 12}.get(emotion, 13)
                rx = 11 if emotion != "surprised" else 12
                pupil_r = 7 if emotion != "surprised" else 5
                eye = (f'<ellipse cx="{x}" cy="{cy}" rx="{rx}" ry="{ry}" fill="#fff" stroke="{INK}" stroke-width="3.5"/>'
                       f'<g style="{look}"><circle cx="{x + 1}" cy="{cy + 2}" r="{pupil_r}" fill="{INK}"/>'
                       f'<circle cx="{x + 4}" cy="{cy - 2}" r="2.6" fill="#fff"/><circle cx="{x - 1}" cy="{cy + 5}" r="1.3" fill="#fff"/></g>')
                if emotion == "smug" or k.eye_style == "smug":
                    eye += f'<path d="M{x - 12},{cy - 3} L{x + 12},{cy - 5}" stroke="{INK}" stroke-width="4" stroke-linecap="round"/>'
                if k.eye_style == "lash":
                    eye += f'<path d="M{x + s * 9},{cy - 9} l{s * 6},-5 M{x + s * 11},{cy - 4} l{s * 7},-2" stroke="{INK}" stroke-width="3" stroke-linecap="round"/>'
                out.append(eye)
            by = cy - 22
            tilt = {"angry": 7, "sad": -6, "surprised": 0, "smug": 3}.get(emotion, 0)
            lift = {"surprised": -6, "sad": 2}.get(emotion, 0)
            inner, outer = by + lift + tilt, by + lift - tilt   # inner end = nearer the nose
            left_y, right_y = (outer, inner) if s < 0 else (inner, outer)
            out.append(f'<path d="M{x - 11},{left_y} Q{x},{by + lift - 5} {x + 11},{right_y}" fill="none" '
                       f'stroke="{brow_c}" stroke-width="{k.brow_w}" stroke-linecap="round"/>')
        return "".join(out)

    def mouth(self, shape: str, emotion: str) -> str:
        cy = self.head_cy + self.k.head_r * 0.48
        if shape == "closed":
            if emotion in ("sad",):
                return f'<path d="M-10,{cy + 4} Q0,{cy - 5} 10,{cy + 4}" fill="none" {THIN}/>'
            if emotion == "angry":
                return f'<path d="M-11,{cy + 2} Q0,{cy - 2} 11,{cy + 2}" fill="none" {THIN}/>'
            if emotion == "surprised":
                return f'<ellipse cx="0" cy="{cy}" rx="6" ry="7" fill="#7b2131" {THIN}/>'
            if emotion in ("happy", "smug"):
                return (f'<path d="M-14,{cy - 3} Q0,{cy + 12} 14,{cy - 3} Z" fill="#7b2131" {THIN}/>'
                        f'<path d="M-9,{cy - 1} L9,{cy - 1}" stroke="#fff" stroke-width="3"/>') if emotion == "happy" else \
                    f'<path d="M-12,{cy} Q2,{cy + 6} 13,{cy - 5}" fill="none" {THIN}/>'
            return f'<path d="M-11,{cy - 1} Q0,{cy + 8} 11,{cy - 1}" fill="none" {THIN}/>'
        if shape == "small":
            return (f'<path d="M-10,{cy - 3} Q0,{cy + 10} 10,{cy - 3} Q0,{cy - 1} -10,{cy - 3} Z" fill="#7b2131" {THIN}/>')
        if shape == "o":
            return f'<ellipse cx="0" cy="{cy + 2}" rx="7" ry="9" fill="#7b2131" {THIN}/>'
        return (f'<path d="M-15,{cy - 5} Q0,{cy + 20} 15,{cy - 5} Q0,{cy - 1} -15,{cy - 5} Z" fill="#7b2131" {THIN}/>'
                f'<ellipse cx="0" cy="{cy + 8}" rx="7" ry="4" fill="#ff8a95"/>')
