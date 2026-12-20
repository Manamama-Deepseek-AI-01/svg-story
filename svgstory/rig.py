"""Puppet rig: jointed characters animated with CSS keyframes on one clock.

Skeleton (feet at 0,0, y up is negative):
    pos(translate) > scale > flip > lean(rotate @feet) > bob(translateY)
        legs  : pivot at hips     (rotate)
        torso
        arms  : pivot at shoulders(rotate; "raise" degrees, 0 = hanging, 90 = sideways, 170 = up)
        head  : pivot at neck     (tilt) > turn(translateX of face) > eyes/brows/mouth layers
A `Parts` object draws the pieces; Actor turns high-level actions into tracks.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from . import codeaudio
from .motion import Stage, g

EMOTIONS = ("neutral", "happy", "sad", "angry", "surprised", "smug")
MOUTHS = ("closed", "small", "wide", "o")
LIP_FPS = 15
GAITS = {  # period (s), leg swing (deg), arm swing (deg), bob (px), lean (deg)
    "walk": (0.56, 22, 14, 5, 0),
    "run": (0.34, 42, 48, 9, 7),
    "tiptoe": (0.7, 10, 6, 3, 0),
}


@dataclass(frozen=True)
class Dims:
    hip_y: float
    leg_x: float
    shoulder_x: float
    shoulder_y: float
    neck_y: float
    eye_y: float            # relative to head pivot (neck)
    eye_dx: float
    hover: bool = False


class Parts:
    """Interface every character implements (see kids.py / robots.py)."""
    dims: Dims

    def back(self) -> str: return ""
    def leg(self, side: int) -> str: raise NotImplementedError
    def torso(self) -> str: raise NotImplementedError
    def arm(self, side: int) -> str: raise NotImplementedError
    def head(self) -> str: raise NotImplementedError
    def face_static(self) -> str: return ""
    def eyes(self, emotion: str, look: str) -> str: raise NotImplementedError
    def mouth(self, shape: str, emotion: str) -> str: raise NotImplementedError
    def head_front(self) -> str: return ""
    def front(self) -> str: return ""


def envelope(sig: np.ndarray, fps: int = LIP_FPS) -> np.ndarray:
    hop = codeaudio.RATE // fps
    n = len(sig) // hop
    return np.sqrt(np.mean(sig[: n * hop].reshape(n, hop) ** 2, axis=1)) if n else np.zeros(0)


@dataclass
class Actor:
    stage: Stage
    parts: Parts
    name: str
    x: float
    y: float
    scale: float = 1.0
    facing: int = 1
    pos: list = field(default_factory=list)
    flip: list = field(default_factory=list)
    lean: list = field(default_factory=list)
    bob: list = field(default_factory=list)
    legs: dict = field(default_factory=lambda: {-1: [], 1: []})
    arms: dict = field(default_factory=lambda: {-1: [], 1: []})
    tilt: list = field(default_factory=list)
    turn: list = field(default_factory=list)
    look: list = field(default_factory=list)
    mood: list = field(default_factory=list)
    mouth_keys: list = field(default_factory=list)
    busy: list = field(default_factory=list)       # (t0, t1) when arms are scripted
    props: list = field(default_factory=list)      # (svg, dx, dy, spans, behind)

    def __post_init__(self) -> None:
        self.pos.append((0.0, self.x, self.y))
        self.flip.append((0.0, self.facing))
        self.mood.append((0.0, "neutral"))
        for side in (-1, 1):
            self.arms[side].append((0.0, 6))
            self.legs[side].append((0.0, 0))

    # ------------------------------------------------------------ placement
    def where(self, t: float) -> tuple[float, float]:
        keys = sorted(self.pos)
        ts = [k[0] for k in keys]
        return float(np.interp(t, ts, [k[1] for k in keys])), float(np.interp(t, ts, [k[2] for k in keys]))

    def place(self, t: float, x: float, y: float | None = None) -> "Actor":
        _, cy = self.where(t)
        self.pos.append((t, x, cy if y is None else y))
        return self

    def face(self, t: float, direction: int) -> "Actor":
        self.flip.append((t, direction))
        return self

    def emote(self, t: float, emotion: str) -> "Actor":
        if emotion not in EMOTIONS:
            raise ValueError(emotion)
        self.mood.append((t, emotion))
        return self

    def gaze(self, t: float, dx: float, dy: float = 0.0) -> "Actor":
        """Pupils (-1..1) and a little head turn."""
        self.look.append((t, dx, dy))
        self.turn.append((t, dx * 6))
        return self

    def attach(self, svg: str, dx: float, dy: float, spans: list[tuple[float, float]] | None = None,
               behind: bool = False) -> "Actor":
        """Carry a prop at (dx, dy) from the feet; visible only inside spans (None = always)."""
        self.props.append((svg, dx, dy, spans, behind))
        return self

    # ------------------------------------------------------------ locomotion
    def move(self, t0: float, t1: float, x1: float, y1: float | None = None, gait: str = "walk") -> "Actor":
        x0, y0 = self.where(t0)
        y1 = y0 if y1 is None else y1
        self.pos += [(t0, x0, y0), (t1, x1, y1)]
        if x1 != x0:
            self.face(t0, 1 if x1 > x0 else -1)
        if gait == "glide" or self.parts.dims.hover:
            self.lean += [(t0, 0), (t0 + 0.2, 8 * (1 if x1 > x0 else -1)), (t1 - 0.15, 8 * (1 if x1 > x0 else -1)), (t1, 0)]
            return self
        period, leg, arm, bob, lean = GAITS[gait]
        steps = max(2, int(round((t1 - t0) / (period / 2))))
        for i in range(steps + 1):
            t = t0 + (t1 - t0) * i / steps
            ph = 0 if i in (0, steps) else (1 if i % 2 else -1)
            self.legs[-1].append((t, leg * ph))
            self.legs[1].append((t, leg * ph))
            self.bob.append((t, 0 if ph == 0 else -bob))
            if not self._arms_busy(t):
                self.arms[-1].append((t, 6 + arm * max(ph, 0) * 0.8 + (4 if ph else 0)))
                self.arms[1].append((t, 6 + arm * max(-ph, 0) * 0.8 + (4 if ph else 0)))
            if i < steps:
                tm = t + (t1 - t0) / steps / 2
                self.bob.append((tm, 0))
        if lean:
            d = 1 if x1 >= x0 else -1
            self.lean += [(t0, 0), (t0 + 0.15, lean * d), (t1 - 0.1, lean * d), (t1, 0)]
        return self

    def hop(self, t: float, height: float = 80, dur: float = 0.55, dx: float = 0) -> "Actor":
        x0, y0 = self.where(t)
        self.pos += [(t, x0, y0), (t + dur / 2, x0 + dx / 2, y0 - height), (t + dur, x0 + dx, y0)]
        for side in (-1, 1):
            self.legs[side] += [(t, 0), (t + dur * 0.3, -14 * side), (t + dur * 0.8, -14 * side), (t + dur, 0)]
        return self

    def fly(self, t0: float, t1: float, path: list[tuple[float, float, float]]) -> "Actor":
        """Path keys (t, x, y). Arms out like wings, legs trailing, gentle sway."""
        self.pos += path
        self.gesture(t0, t1, 75, 75, ease_in=0.35)
        for side in (-1, 1):
            self.legs[side] += [(t0, 0), (t0 + 0.3, 12 * side), (t1 - 0.3, 12 * side), (t1, 0)]
        tt = t0
        while tt < t1:
            self.lean.append((tt, 4 if int((tt - t0) / 0.9) % 2 else -4))
            tt += 0.9
        self.lean.append((t1, 0))
        return self

    def fall(self, t: float, direction: int = 1, dur: float = 0.35) -> "Actor":
        self.lean += [(t, 0), (t + dur, 86 * direction)]
        self.gesture(t, t + dur + 0.1, 120, 120, ease_in=dur)
        self.emote(t, "surprised")
        return self

    def get_up(self, t: float, dur: float = 0.5) -> "Actor":
        self.lean += [(t, self._last(self.lean)), (t + dur, 0)]
        return self

    # ------------------------------------------------------------ arms
    def _arms_busy(self, t: float) -> bool:
        return any(a <= t <= b for a, b in self.busy)

    def gesture(self, t0: float, t1: float, left: float, right: float, ease_in: float = 0.25) -> "Actor":
        """Hold raise angles (screen-left arm, screen-right arm) from t0 to t1."""
        self.busy.append((t0, t1 + ease_in))
        for side, ang in ((-1, left), (1, right)):
            prev = self._last(self.arms[side], before=t0)
            self.arms[side] += [(t0, prev), (t0 + ease_in, ang), (t1, ang), (t1 + ease_in, 6)]
        return self

    def wave(self, t: float, dur: float = 1.4, side: int = 1) -> "Actor":
        self.busy.append((t, t + dur + 0.2))
        keys = [(t, 6)]
        n = int(dur / 0.25)
        for i in range(n):
            keys.append((t + 0.2 + i * 0.25, 150 if i % 2 else 125))
        keys.append((t + dur + 0.2, 6))
        self.arms[side] += keys
        return self

    def point(self, t: float, dur: float = 1.2, side: int = 1) -> "Actor":
        other = 6
        return self.gesture(t, t + dur, *((95, other) if side == -1 else (other, 95)))

    def cheer(self, t: float, dur: float = 1.5) -> "Actor":
        self.busy.append((t, t + dur + 0.25))
        for side in (-1, 1):
            keys = [(t, 6)]
            for i in range(int(dur / 0.3)):
                keys.append((t + 0.2 + i * 0.3, 165 if i % 2 else 140))
            keys.append((t + dur + 0.25, 6))
            self.arms[side] += keys
        for i in range(int(dur / 0.6)):
            x, y = self.where(t)
            self.hop(t + i * 0.6, 30, 0.5)
        return self

    def shrug(self, t: float, dur: float = 1.0) -> "Actor":
        return self.gesture(t, t + dur, 55, 55, 0.2)

    # ------------------------------------------------------------ speech
    def speak(self, start: float, sig: np.ndarray, emotion: str | None = None,
              gesture: bool = True) -> "Actor":
        """Mouth shapes from the line's loudness + head nods + one hand gesture."""
        env = envelope(sig)
        if len(env) == 0:
            return self
        peak = float(np.max(env)) or 1.0
        prev = None
        for i, e in enumerate(env):
            r = e / peak
            shape = "closed" if r < 0.18 else "small" if r < 0.45 else ("o" if i % 7 == 3 else "wide")
            if shape != prev:
                self.mouth_keys.append((start + i / LIP_FPS, shape))
                prev = shape
        end = start + len(env) / LIP_FPS
        self.mouth_keys.append((end, "closed"))
        if emotion:
            self.emote(start, emotion)
        dur = end - start
        nods = max(1, int(dur / 0.8))
        for i in range(nods):
            tt = start + i * dur / nods
            self.tilt += [(tt, 0), (tt + 0.2, -5 if i % 2 else 4), (tt + 0.45, 0)]
        if gesture and dur > 1.0 and not self._arms_busy(start + 0.3):
            side = 1 if int(start * 10) % 2 else -1
            ang = 60 + (int(start * 7) % 3) * 15
            l, r = (ang, 6) if side < 0 else (6, ang)
            self.gesture(start + 0.15, start + min(dur - 0.25, 1.6), l, r, 0.25)
        return self

    # ------------------------------------------------------------ render
    @staticmethod
    def _last(keys: list, before: float | None = None):
        ks = sorted(keys, key=lambda k: k[0])
        if before is not None:
            ks = [k for k in ks if k[0] <= before] or ks[:1]
        return ks[-1][1] if ks else 0

    def _rot_track(self, keys: list, sign: float = 1.0, hint: str = "j") -> str:
        clean = self._dedupe(keys)
        return self.stage.rotate([(t, a * sign) for t, a in clean], hint)

    @staticmethod
    def _dedupe(keys: list) -> list:
        out: dict[float, object] = {}
        for k in sorted(keys, key=lambda k: k[0]):
            out[round(k[0], 3)] = k[1] if len(k) == 2 else k[1:]
        return sorted(out.items())

    def _layers(self, spans_keys: list[tuple[float, str]], names: tuple, render) -> str:
        spans = self._dedupe(spans_keys)
        out = []
        for name in names:
            stops = [(t, "1" if v == name else "0") for t, v in spans]
            if not any(v == name for _, v in spans):
                continue
            out.append(g(render(name), self.stage.track("opacity", stops, f"{self.name}_{name}", discrete=True)))
        return "".join(out)

    def render(self) -> str:
        st, p, d = self.stage, self.parts, self.parts.dims
        pos = st.translate([(t, x, y) for t, (x, y) in self._dedupe(self.pos)], f"{self.name}_pos")
        flip = st.scale([(t, f, 1) for t, f in self._dedupe(self.flip)], f"{self.name}_flip", discrete=True)
        lean = self._rot_track(self.lean or [(0, 0)], 1, f"{self.name}_lean")
        bob = st.translate([(t, 0, b) for t, b in self._dedupe(self.bob or [(0, 0)])], f"{self.name}_bob", ease="ease-in-out")
        idle = st.loop("transform", [(0, "translateY(0px)"), (0.5, "translateY(-3px)"), (1, "translateY(0px)")],
                       2.2 if not d.hover else 1.6, f"{self.name}_idle", delay=(hash(self.name) % 10) / 7)

        legs = "".join(g(g(p.leg(s), self._rot_track(self.legs[s], -s, f"{self.name}_leg")),
                         transform=f"translate({s * d.leg_x},{d.hip_y})") for s in (-1, 1))
        arms = "".join(g(g(p.arm(s), self._rot_track(self.arms[s], -s, f"{self.name}_arm")),
                         transform=f"translate({s * d.shoulder_x},{d.shoulder_y})") for s in (-1, 1))

        look_keys = self._dedupe(self.look or [(0, 0, 0)])
        look_style = st.translate([(t, v[0] * 5, v[1] * 4) for t, v in look_keys], f"{self.name}_look")
        eyes = self._layers(self.mood, EMOTIONS, lambda e: p.eyes(e, look_style))
        blink = st.loop("transform", [(0, "scaleY(1)"), (0.93, "scaleY(1)"), (0.965, "scaleY(0.1)"), (1, "scaleY(1)")],
                        3.2 + (hash(self.name) % 17) / 10, f"{self.name}_blink", ease="linear")
        eyes = g(g(g(eyes, transform=f"translate(0,{-d.eye_y})"), blink), transform=f"translate(0,{d.eye_y})")

        mood_at = self._dedupe(self.mood)
        mouth_keys = self.mouth_keys or [(0.0, "closed")]
        combined = sorted({t for t, _ in mood_at} | {t for t, _ in self._dedupe(mouth_keys)})

        def state(t: float) -> str:
            m = [v for tt, v in self._dedupe(mouth_keys) if tt <= t]
            e = [v for tt, v in mood_at if tt <= t]
            return f"{m[-1] if m else 'closed'}|{e[-1] if e else 'neutral'}"

        mouth_states = [(t, state(t)) for t in combined]
        names = tuple(sorted({s for _, s in mouth_states}))
        mouths = self._layers(mouth_states, names, lambda s: p.mouth(*s.split("|")))
        turn = st.translate([(t, v, 0) for t, v in self._dedupe(self.turn or [(0, 0)])], f"{self.name}_turn")
        face = g(p.face_static() + eyes + mouths, turn)
        tilt = self._rot_track(self.tilt or [(0, 0)], 1, f"{self.name}_tilt")
        head = g(g(p.head() + face + p.head_front(), tilt), transform=f"translate(0,{d.neck_y})")

        body = p.back() + legs + p.torso() + arms + head + p.front()
        inner = g(g(g(g(body, idle), bob), lean), flip)
        back, front = [], []
        for svg, dx, dy, spans, behind in self.props:
            el = g(svg, transform=f"translate({dx},{dy})")
            if spans is not None:
                el = g(el, st.show(spans, f"{self.name}_prop"))
            (back if behind else front).append(el)
        return g(g("".join(back) + inner + "".join(front), transform=f"scale({self.scale})"), pos)


def arc(cx: float, cy: float, r: float, a0: float, a1: float) -> str:
    """SVG arc path segment points helper (degrees, 0 = right, clockwise)."""
    p0 = (cx + r * math.cos(math.radians(a0)), cy + r * math.sin(math.radians(a0)))
    p1 = (cx + r * math.cos(math.radians(a1)), cy + r * math.sin(math.radians(a1)))
    large = 1 if (a1 - a0) % 360 > 180 else 0
    return f"M{p0[0]:.1f},{p0[1]:.1f} A{r},{r} 0 {large} 1 {p1[0]:.1f},{p1[1]:.1f}"
