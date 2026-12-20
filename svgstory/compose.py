"""Assemble one svg-story document: CodeImage + CodeVideo + CodeLanguage + CodeAudio.

Two-pass script runner:
  pass 1 collects every line, VoiceBank synthesizes + Whisper-verifies them,
  pass 2 replays the script with real durations, so every mark is exact.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from html import escape
from pathlib import Path
from typing import Callable

import numpy as np

from . import codeaudio
from .motion import Stage
from .tts import Voice, VoiceBank, tidy

DECODER_JS = Path(__file__).with_name("decoder.js")
RATE = codeaudio.RATE


@dataclass(frozen=True)
class Line:
    who: str
    text: str
    start: float
    end: float
    sig: np.ndarray = field(repr=False, compare=False)
    emotion: str | None = None


@dataclass
class Timeline:
    voices: dict[str, Voice]
    clips: dict[tuple[str, str], np.ndarray] = field(default_factory=dict)
    gap: float = 0.3
    t: float = 0.0
    lines: list[Line] = field(default_factory=list)
    marks: dict[str, float] = field(default_factory=dict)
    pending: list[tuple[str, str]] = field(default_factory=list)

    def mark(self, name: str) -> float:
        if name in self.marks:
            raise ValueError(f"duplicate mark {name!r}")
        self.marks[name] = self.t
        return self.t

    def beat(self, seconds: float, name: str | None = None) -> float:
        if name:
            self.mark(name)
        self.t += seconds
        return self.t

    def say(self, who: str, text: str, emotion: str | None = None, overlap: float = 0.0) -> Line:
        key = (who, text)
        sig = self.clips.get(key)
        if sig is None:
            self.pending.append(key)
            sig = np.zeros(int(RATE * (0.35 + 0.07 * len(text))))
        start = max(0.0, self.t - overlap)
        line = Line(who, text, start, start + len(sig) / RATE, sig, emotion)
        self.lines.append(line)
        self.t = line.end + self.gap
        return line


def run_script(script: Callable[[Timeline], None], voices: dict[str, Voice], cache: Path) -> Timeline:
    probe = Timeline(voices)
    script(probe)
    keys = list(dict.fromkeys(probe.pending))
    bank = VoiceBank(cache)
    paths = bank.render([(text, voices[who]) for who, text in keys])
    clips = {k: tidy(p) for k, p in zip(keys, paths)}
    tl = Timeline(voices, clips)
    script(tl)
    if tl.pending:
        raise RuntimeError(f"unsynthesized lines: {tl.pending}")
    return tl


# ---------------------------------------------------------------- audio mix
class Mixer:
    def __init__(self, total: float):
        n = int(total * RATE) + RATE
        self.tracks = {"speech": np.zeros(n), "music": np.zeros(n), "sound": np.zeros(n)}

    def add(self, track: str, sig: np.ndarray, at: float, gain: float = 1.0) -> None:
        buf = self.tracks[track]
        i = int(at * RATE)
        n = min(len(sig), len(buf) - i)
        if n > 0 and i >= 0:
            buf[i:i + n] += sig[:n] * gain

    def duck(self, lines: list[Line], depth: float = 0.35, ramp: float = 0.25) -> None:
        gain = np.ones(len(self.tracks["music"]))
        for ln in lines:
            gain[int(ln.start * RATE): int(ln.end * RATE)] = depth
        k = int(ramp * RATE)
        self.tracks["music"] *= np.convolve(gain, np.ones(k) / k, mode="same")

    def stream(self, language: str = "en") -> codeaudio.Stream:
        total = sum(self.tracks.values())
        peak = float(np.max(np.abs(total))) or 1.0
        scale = 0.95 / peak if peak > 0.95 else 1.0
        return codeaudio.encode({k: v * scale for k, v in self.tracks.items()}, language=language)


# ---------------------------------------------------------------- language
def subtitles(stage: Stage, lines: list[Line], names: dict[str, str], width: float, y: float) -> str:
    out = []
    for ln in lines:
        who = names.get(ln.who)
        label = f'<tspan fill="#ffd23f">{escape(who)}: </tspan>' if who else ""
        style = stage.show([(ln.start, ln.end + 0.2)], "sub")
        out.append(f'<g style="{style}"><text x="{width / 2}" y="{y}" text-anchor="middle" font-size="27" '
                   f'font-family="\'Chalkboard SE\', \'Comic Sans MS\', sans-serif" font-weight="bold" fill="#fff" '
                   f'stroke="#1a1420" stroke-width="6" paint-order="stroke" stroke-linejoin="round">'
                   f'{label}{escape(ln.text)}</text></g>')
    return f'<g id="subtitles">{"".join(out)}</g>'


# ---------------------------------------------------------------- document
def document(width: int, height: int, stage: Stage, body: str, stream: codeaudio.Stream, title: str,
             extra_css: str = "") -> str:
    overlay = (f'<g id="play-overlay" style="cursor:pointer"><rect width="{width}" height="{height}" fill="#000" opacity="0.35"/>'
               f'<circle cx="{width / 2}" cy="{height / 2}" r="56" fill="#fff" opacity="0.92"/>'
               f'<path d="M{width / 2 - 18},{height / 2 - 30} L{width / 2 + 32},{height / 2} L{width / 2 - 18},{height / 2 + 30} Z" fill="#e8562a"/>'
               f'<text x="{width / 2}" y="{height / 2 + 100}" text-anchor="middle" fill="#fff" font-size="22" '
               f'font-family="sans-serif">click to play with sound</text></g>')
    css = stage.style().replace("</style>", extra_css + "\n</style>")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">\n'
            f'<title>{escape(title)}</title>\n{css}\n{body}\n{codeaudio.to_xml(stream)}\n{overlay}\n'
            f'<script><![CDATA[\n{DECODER_JS.read_text()}\nSVGStory.attachPlayer(document.documentElement);\n]]></script>\n</svg>\n')
