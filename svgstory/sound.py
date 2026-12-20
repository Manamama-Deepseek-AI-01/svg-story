"""Procedural sound effects and music (numpy), at codeaudio.RATE."""
from __future__ import annotations

import numpy as np

from .codeaudio import RATE

RNG = np.random.default_rng(42)


def _t(d: float) -> np.ndarray:
    return np.arange(int(d * RATE)) / RATE


def _band(noise: np.ndarray, lo: float, hi: float) -> np.ndarray:
    spec = np.fft.rfft(noise)
    f = np.fft.rfftfreq(len(noise), 1 / RATE)
    spec[(f < lo) | (f > hi)] = 0
    return np.fft.irfft(spec, len(noise))


def _chirp(f0: float, f1: float, d: float) -> np.ndarray:
    return np.sin(2 * np.pi * np.cumsum(np.linspace(f0, f1, int(d * RATE))) / RATE)


def _norm(x: np.ndarray, peak: float = 0.8) -> np.ndarray:
    m = np.max(np.abs(x)) or 1.0
    return x * (peak / m)


def rewind(d: float = 2.4) -> np.ndarray:
    t = _t(d)
    warble = _chirp(1800, 300, d) * (0.6 + 0.4 * np.sin(2 * np.pi * 14 * t))
    hiss = _band(RNG.standard_normal(len(t)), 2000, 7000)
    env = np.minimum(1, t / 0.15) * np.minimum(1, (d - t) / 0.3)
    return _norm((warble * 0.6 + _norm(hiss, 0.5)) * env)


def pop() -> np.ndarray:
    t = _t(0.18)
    return _norm(_chirp(300, 1000, 0.18) * np.exp(-t * 22))


def boing() -> np.ndarray:
    t = _t(0.55)
    return _norm(np.sin(2 * np.pi * (200 + 90 * np.sin(2 * np.pi * 11 * t)) * t) * np.exp(-t * 5))


def whoosh(d: float = 0.6) -> np.ndarray:
    t = _t(d)
    return _norm(_band(RNG.standard_normal(len(t)), 300, 3000) * np.sin(np.pi * t / d) ** 2)


def whistle() -> np.ndarray:
    t = _t(0.7)
    return _norm(np.sin(2 * np.pi * (2600 + 120 * np.sign(np.sin(2 * np.pi * 30 * t))) * t) * np.minimum(1, (0.7 - t) * 8))


def splash() -> np.ndarray:
    t = _t(0.6)
    return _norm(_band(RNG.standard_normal(len(t)), 300, 4000) * np.exp(-t * 7))


def snap() -> np.ndarray:
    t = _t(0.12)
    return _norm(_band(RNG.standard_normal(len(t)), 1500, 9000) * np.exp(-t * 60))


def thud() -> np.ndarray:
    t = _t(0.35)
    return _norm(np.sin(2 * np.pi * (90 - 40 * t) * t) * np.exp(-t * 14) + 0.3 * _band(RNG.standard_normal(len(t)), 80, 600) * np.exp(-t * 20))


def sparkle() -> np.ndarray:
    out = np.zeros(int(1.4 * RATE))
    for i, f in enumerate([1047, 1319, 1568, 2093, 2637]):
        t = _t(0.6)
        s = int(i * 0.13 * RATE)
        out[s:s + len(t)] += np.sin(2 * np.pi * f * t) * np.exp(-t * 7)
    return _norm(out)


def drawer() -> np.ndarray:
    t = _t(0.45)
    slide = _band(RNG.standard_normal(len(t)), 500, 2500) * np.minimum(1, t / 0.05) * np.exp(-t * 4)
    click = np.zeros_like(t)
    click[int(0.38 * RATE): int(0.40 * RATE)] = _band(RNG.standard_normal(int(0.02 * RATE)), 2000, 8000)
    return _norm(slide * 0.5 + click)


def thunder(d: float = 2.5) -> np.ndarray:
    t = _t(d)
    crack = _band(RNG.standard_normal(len(t)), 40, 900) * np.exp(-t * 1.6)
    crack[: int(0.08 * RATE)] += _band(RNG.standard_normal(int(0.08 * RATE)), 1000, 6000)
    return _norm(crack)


def rain_bed(d: float) -> np.ndarray:
    t = _t(d)
    return _norm(_band(RNG.standard_normal(len(t)), 1500, 9000), 0.4) * np.minimum(1, t / 1.0) * np.minimum(1, (d - t) / 1.0)


def cheer(d: float = 3.0) -> np.ndarray:
    t = _t(d)
    crowd = _band(RNG.standard_normal(len(t)), 400, 3000) * (0.7 + 0.3 * np.sin(2 * np.pi * 3.3 * t))
    return _norm(crowd * np.minimum(1, t / 0.4) * np.minimum(1, (d - t) / 1.0))


def alarm() -> np.ndarray:
    t = _t(1.6)
    return _norm(np.sin(2 * np.pi * 1900 * t) * (np.sin(2 * np.pi * 18 * t) > 0) * np.minimum(1, (1.6 - t) * 4))


def bird() -> np.ndarray:
    parts = []
    for f in (3200, 3800, 3400):
        t = _t(0.09)
        parts += [np.sin(2 * np.pi * (f + 900 * t / 0.09) * t) * np.sin(np.pi * t / 0.09), np.zeros(int(0.05 * RATE))]
    return _norm(np.concatenate(parts))


def zap() -> np.ndarray:
    t = _t(0.4)
    return _norm(_chirp(2400, 200, 0.4) * (np.sign(np.sin(2 * np.pi * 60 * t)) * 0.5 + 0.5) * np.exp(-t * 5))


# ---------------------------------------------------------------- music
NOTES = {"C": 261.63, "D": 293.66, "E": 329.63, "F": 349.23, "G": 392.0, "A": 440.0, "B": 493.88}
PROGRESSIONS = {
    "bright": [("C", "E", "G"), ("A", "C", "E"), ("F", "A", "C"), ("G", "B", "D")],
    "sneaky": [("A", "C", "E"), ("F", "A", "C"), ("E", "G", "B"), ("A", "C", "E")],
    "warm": [("F", "A", "C"), ("C", "E", "G"), ("D", "F", "A"), ("G", "B", "D")],
}


def _pluck(f: float, d: float, bright: float = 0.3) -> np.ndarray:
    t = _t(d)
    return (np.sin(2 * np.pi * f * t) + bright * np.sin(4 * np.pi * f * t)) * np.exp(-t * 5)


def music(seconds: float, bpm: float = 112, mood: str = "bright", calm: bool = False) -> np.ndarray:
    beat = 60 / bpm
    out = np.zeros(int(seconds * RATE) + RATE)
    chords = PROGRESSIONS[mood]
    step = 0
    while step * beat / 2 < seconds:
        chord = chords[(step // 8) % len(chords)]
        at = int(step * beat / 2 * RATE)
        if step % 8 == 0:
            t = _t(beat * 4)
            pad = sum(np.sin(2 * np.pi * NOTES[n] * t) for n in chord) * 0.16 * np.sin(np.pi * t / (beat * 4))
            bass = 2 / np.pi * np.arcsin(np.sin(2 * np.pi * NOTES[chord[0]] / 2 * t)) * np.exp(-t * (0.4 if calm else 1.2)) * 0.5
            seg = pad + bass
            out[at:at + len(seg)] += seg[: len(out) - at]
        if not calm or step % 2 == 0:
            note = NOTES[chord[[0, 1, 2, 1][step % 4]]] * (2 if step % 16 > 11 else 1)
            p = _pluck(note, beat) * (0.32 if calm else 0.42)
            out[at:at + len(p)] += p[: len(out) - at]
        if not calm and step % 2 == 1:
            hat = _band(RNG.standard_normal(int(0.04 * RATE)), 6000, 12000) * np.exp(-_t(0.04) * 80) * 0.15
            out[at:at + len(hat)] += hat[: len(out) - at]
        step += 1
    x = out[: int(seconds * RATE)]
    fade = min(len(x), int(1.5 * RATE))
    x[:fade] *= np.linspace(0, 1, fade)
    x[len(x) - fade:] *= np.linspace(1, 0, fade)
    return _norm(x, 0.7)
