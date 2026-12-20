"""CodeAudio (C-DCT), following the Qwen-SVG tech report section 3.3.

    <audio rate="32000" hop="1024" samples="4812800" profile="q9" peakLimit="0.98" style="display:none">
      <g id="audio-speech" data-language="en">
        <g at="0.512s" gainDb="-13">
          <cosine at="0.544s" gainOffsetDb="0" bins="21:6 44:9,0,-3 66:6"/>
          ...
        </g>
        <band lo="0" hi="10" knots="0.000s:-120 0.512s:-41 0.832s:-38"/>
        ... (11 fixed bands)
      </g>
      <g id="audio-music" data-language="und"> ... </g>
      <g id="audio-sound" data-language="und"> ... </g>
    </audio>

Main component: MDCT, window 2N (sine), hop N. Frame m covers output samples
[(m-1)N, (m+1)N) and is addressed by at = m*N/rate (its centre).
`bins` = runs "k:q1,q2,..." (<=16 consecutive bins, zeros allowed inside a run).
Weight (eq. 3, q9 profile):  a = sgn(q) * 10^(g/20) * (|q|/9)^2,
g = group gainDb + row gainOffsetDb.
Background component: 11 fixed bands; each band's envelope is a list of
time:dB knots, linearly interpolated in dB; the decoder fills every bin whose
main coefficient is zero with seeded random signs at that RMS level.
Tracks are decoded independently, summed, then peak-limited.
decoder.js implements identical maths (tested to 1e-4).
"""
from __future__ import annotations

import re
import wave
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

RATE = 32000
HOP = 1024                      # 32 ms hop / 64 ms window, as in the report
Q = 9                           # q9 profile
GROUP = 16                      # frames per gain group
MAX_RUN = 16
BAND_HZ = (0, 150, 300, 500, 800, 1200, 1800, 2600, 3800, 5500, 8000, 16000)
FLOOR_DB = -120
SILENT_DB = -100                # band knots at/below this decode to silence
KNOT_TOL_DB = 2.5
M32 = 0xFFFFFFFF


@dataclass(frozen=True)
class Track:
    name: str                   # speech | music | sound
    language: str               # "en" for speech, "und" otherwise
    frames: dict                # m -> (gain_db:int, {k: q})
    bands: tuple                # ((lo, hi, ((t, db), ...)), ...)


@dataclass(frozen=True)
class Stream:
    rate: int
    hop: int
    samples: int
    tracks: tuple
    peak_limit: float = 0.98


# ---------------------------------------------------------------- transform
def band_edges(rate: int = RATE, hop: int = HOP) -> list[tuple[int, int]]:
    width = rate / 2 / hop
    edges = [min(hop, round(hz / width)) for hz in BAND_HZ]
    return list(zip(edges[:-1], edges[1:]))


@lru_cache(maxsize=4)
def _window(n: int) -> np.ndarray:
    return np.sin(np.pi * (np.arange(2 * n) + 0.5) / (2 * n))


@lru_cache(maxsize=2)
def _fwd_basis(n: int) -> np.ndarray:
    t, k = np.arange(2 * n), np.arange(n)
    return np.cos(np.pi / n * (t[:, None] + 0.5 + n / 2) * (k[None, :] + 0.5)) * _window(n)[:, None]


def mdct_frames(x: np.ndarray, hop: int) -> np.ndarray:
    """Rows = frames m = 0..M-1; frame m covers output [(m-1)hop, (m+1)hop)."""
    m_count = len(x) // hop + 2
    padded = np.concatenate([np.zeros(hop), x, np.zeros((m_count + 1) * hop - len(x))])
    idx = np.arange(m_count)[:, None] * hop + np.arange(2 * hop)[None, :]
    return padded[idx] @ _fwd_basis(hop)


def imdct(coeffs: np.ndarray, n: int) -> np.ndarray:
    """Windowed inverse MDCT of one frame (length 2n) via a 2n-point FFT."""
    k = np.arange(n)
    z = np.zeros(2 * n, dtype=complex)
    z[:n] = coeffs * np.exp(1j * np.pi * (n + 1) * k / (2 * n))
    s = np.fft.ifft(z) * (2 * n)
    t = np.arange(2 * n)
    return np.real(np.exp(1j * np.pi * (t + (n + 1) / 2) / (2 * n)) * s) * _window(n) * (2 / n)


def mulberry32(seed: int):
    state = seed & M32

    def nxt() -> float:
        nonlocal state
        state = (state + 0x6D2B79F5) & M32
        t = ((state ^ (state >> 15)) * (1 | state)) & M32
        t = ((t + (((t ^ (t >> 7)) * (61 | t)) & M32)) & M32) ^ t
        return ((t ^ (t >> 14)) & M32) / 4294967296.0

    return nxt


def noise_seed(track: int, frame: int, band: int) -> int:
    return (track * 2654435761 + frame * 7919 + band * 104729 + 1) & M32


# ---------------------------------------------------------------- encode
def _simplify(times: np.ndarray, dbs: np.ndarray, tol: float = KNOT_TOL_DB, span: int = 48) -> list[tuple[float, int]]:
    knots, i = [0], 0
    n = len(dbs)
    while i < n - 1:
        j = i + 1
        while j + 1 < n and j + 1 - i <= span:
            seg = np.arange(i, j + 2)
            line = np.interp(times[seg], [times[i], times[j + 1]], [dbs[i], dbs[j + 1]])
            if np.max(np.abs(line - dbs[seg])) > tol:
                break
            j += 1
        knots.append(j)
        i = j
    return [(float(times[k]), int(round(dbs[k]))) for k in knots]


def encode_track(x: np.ndarray, name: str, language: str = "und", rate: int = RATE,
                 hop: int = HOP, noise: bool = True) -> Track:
    c = mdct_frames(x, hop)
    peak = np.max(np.abs(c), axis=1)
    frames, qmat = {}, np.zeros_like(c, dtype=int)
    for m in np.nonzero(peak > 10 ** (-90 / 20) * hop)[0]:
        g = int(np.ceil(20 * np.log10(peak[m])))
        q = np.rint(Q * np.sqrt(np.abs(c[m]) / 10 ** (g / 20))).astype(int) * np.sign(c[m]).astype(int)
        nz = np.nonzero(q)[0]
        if len(nz):
            frames[int(m)] = (g, {int(k): int(q[k]) for k in nz})
            qmat[m] = q
    bands = []
    if noise:
        times = np.arange(len(c)) * hop / rate
        for lo, hi in band_edges(rate, hop):
            resid = np.where(qmat[:, lo:hi] == 0, c[:, lo:hi], 0.0)
            zeros = np.maximum(1, np.sum(qmat[:, lo:hi] == 0, axis=1))
            rms = np.sqrt(np.sum(resid ** 2, axis=1) / zeros)
            dbs = np.maximum(FLOOR_DB, 20 * np.log10(rms + 1e-12))
            bands.append((lo, hi, tuple(_simplify(times, dbs))))
    return Track(name, language, frames, tuple(bands))


def encode(tracks: dict[str, np.ndarray], rate: int = RATE, hop: int = HOP,
           language: str = "en") -> Stream:
    """tracks: {"speech": x, "music": y, "sound": z} at `rate`."""
    n = max(len(v) for v in tracks.values())
    out = tuple(encode_track(sig, name, language if name == "speech" else "und", rate, hop,
                             noise=name != "music")
                for name, sig in tracks.items())
    return Stream(rate, hop, n, out)


# ---------------------------------------------------------------- decode
def _band_levels(track: Track, m_count: int, rate: int, hop: int) -> list[np.ndarray]:
    times = np.arange(m_count) * hop / rate
    out = []
    for _, _, knots in track.bands:
        t = [k[0] for k in knots]
        d = [k[1] for k in knots]
        out.append(np.interp(times, t, d, left=FLOOR_DB, right=FLOOR_DB))
    return out


def decode_track(track: Track, ti: int, samples: int, rate: int, hop: int) -> np.ndarray:
    m_count = samples // hop + 2
    out = np.zeros((m_count + 1) * hop)
    levels = _band_levels(track, m_count, rate, hop)
    for m in range(m_count):
        coeffs = np.zeros(hop)
        main = np.zeros(hop, dtype=bool)
        if m in track.frames:
            g, bins = track.frames[m]
            for k, q in bins.items():
                coeffs[k] = np.sign(q) * 10 ** (g / 20) * (abs(q) / Q) ** 2
                main[k] = True
        for b, (lo, hi, _) in enumerate(track.bands):
            db = levels[b][m]
            if db <= SILENT_DB:
                continue
            amp, rnd = 10 ** (db / 20), mulberry32(noise_seed(ti, m, b))
            for k in range(lo, hi):
                r = rnd()
                if not main[k]:
                    coeffs[k] = amp if r >= 0.5 else -amp
        if not coeffs.any():
            continue
        out[m * hop: m * hop + 2 * hop] += imdct(coeffs, hop)
    return out[hop: hop + samples]


def decode(stream: Stream) -> np.ndarray:
    y = sum(decode_track(t, i, stream.samples, stream.rate, stream.hop) for i, t in enumerate(stream.tracks))
    peak = np.max(np.abs(y))
    return y * (stream.peak_limit / peak) if peak > stream.peak_limit else y


# ---------------------------------------------------------------- markup
def _at(m: int, hop: int, rate: int) -> str:
    return f"{m * hop / rate:.3f}s"


def _runs(bins: dict) -> str:
    """{k: q} -> "k:q1,q2 k2:q": a run absorbs gaps of <=1 zero, max MAX_RUN values."""
    runs: list[tuple[int, list[int]]] = []
    for k in sorted(bins):
        if runs:
            start, vals = runs[-1]
            gap = k - (start + len(vals))
            if gap <= 1 and len(vals) + gap + 1 <= MAX_RUN:
                vals.extend([0] * gap + [bins[k]])
                continue
        runs.append((k, [bins[k]]))
    return " ".join(f"{k}:{','.join(map(str, v))}" for k, v in runs)


def to_xml(stream: Stream) -> str:
    rate, hop = stream.rate, stream.hop
    lines = [f'<audio rate="{rate}" hop="{hop}" samples="{stream.samples}" profile="q{Q}" '
             f'peakLimit="{stream.peak_limit}" style="display:none">']
    for tr in stream.tracks:
        lines.append(f'<g id="audio-{tr.name}" data-language="{tr.language}">')
        ms = sorted(tr.frames)
        for start in sorted({m - m % GROUP for m in ms}):
            members = [m for m in ms if start <= m < start + GROUP]
            base = int(round(np.mean([tr.frames[m][0] for m in members])))
            lines.append(f'<g at="{_at(start, hop, rate)}" gainDb="{base}">')
            for m in members:
                g, bins = tr.frames[m]
                lines.append(f'<cosine at="{_at(m, hop, rate)}" gainOffsetDb="{g - base}" bins="{_runs(bins)}"/>')
            lines.append("</g>")
        for lo, hi, knots in tr.bands:
            ks = " ".join(f"{t:.3f}s:{d}" for t, d in knots)
            lines.append(f'<band lo="{lo}" hi="{hi}" knots="{ks}"/>')
        lines.append("</g>")
    lines.append("</audio>")
    return "\n".join(lines)


_ATTR = re.compile(r'([\w-]+)="([^"]*)"')


def from_xml(svg: str) -> Stream:
    head = re.search(r"<audio\s[^>]*>", svg)
    if not head:
        raise ValueError("no <audio> element")
    a = dict(_ATTR.findall(head.group(0)))
    rate, hop = int(a["rate"]), int(a["hop"])
    body = svg[head.end(): svg.index("</audio>", head.end())]
    tracks = []
    for tm in re.finditer(r'<g id="audio-(\w+)" data-language="(\w+)">(.*?)</g>\s*(?=<g id="audio-|$)', body + "\n", re.S):
        name, lang, inner = tm.groups()
        frames, bands, base = {}, [], 0
        for el in re.finditer(r"<(g|cosine|band)\s([^>]*?)/?>", inner):
            at = dict(_ATTR.findall(el.group(2)))
            if el.group(1) == "g":
                base = int(at["gainDb"])
            elif el.group(1) == "cosine":
                m = round(float(at["at"].rstrip("s")) * rate / hop)
                bins = {}
                for run in at["bins"].split():
                    k0, vals = run.split(":")
                    for i, v in enumerate(vals.split(",")):
                        if int(v):
                            bins[int(k0) + i] = int(v)
                frames[m] = (base + int(at["gainOffsetDb"]), bins)
            else:
                knots = tuple((float(t.rstrip("s")), int(d)) for t, d in
                              (kv.rsplit(":", 1) for kv in at["knots"].split()))
                bands.append((int(at["lo"]), int(at["hi"]), knots))
        tracks.append(Track(name, lang, frames, tuple(bands)))
    return Stream(rate, hop, int(a["samples"]), tuple(tracks), float(a["peakLimit"]))


# ---------------------------------------------------------------- wav io
def resample(x: np.ndarray, src: int, dst: int) -> np.ndarray:
    if src == dst:
        return x
    n_out = int(round(len(x) * dst / src))
    spec = np.fft.rfft(x)
    out = np.zeros(n_out // 2 + 1, dtype=complex)
    keep = min(len(spec), len(out))
    out[:keep] = spec[:keep]
    return np.fft.irfft(out, n_out) * (n_out / len(x))


def read_wav(path, rate: int = RATE) -> np.ndarray:
    with wave.open(str(path)) as w:
        if w.getsampwidth() != 2:
            raise ValueError(f"{path}: need 16-bit PCM")
        data = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(float) / 32768
        if w.getnchannels() > 1:
            data = data.reshape(-1, w.getnchannels()).mean(axis=1)
        return resample(data, w.getframerate(), rate)


def write_wav(path, x: np.ndarray, rate: int = RATE) -> None:
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm.tobytes())


if __name__ == "__main__":
    import argparse
    from pathlib import Path

    ap = argparse.ArgumentParser(description="wav <-> CodeAudio")
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("encode", help="wav -> <audio> xml (single speech track)")
    e.add_argument("wav")
    e.add_argument("out")
    d = sub.add_parser("decode", help="svg/xml -> wav")
    d.add_argument("svg")
    d.add_argument("out")
    args = ap.parse_args()
    if args.cmd == "encode":
        Path(args.out).write_text(to_xml(encode({"speech": read_wav(args.wav)})))
    else:
        st = from_xml(Path(args.svg).read_text())
        write_wav(args.out, decode(st), st.rate)
