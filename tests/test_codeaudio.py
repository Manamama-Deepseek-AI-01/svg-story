"""Run: python3 -m pytest tests -q"""
import subprocess
from pathlib import Path

import numpy as np

from svgstory import codeaudio as ca

ROOT = Path(__file__).resolve().parents[1]
SR = ca.RATE


def _speechy(seconds: float = 2.0) -> np.ndarray:
    t = np.arange(int(SR * seconds)) / SR
    rng = np.random.default_rng(1)
    f0 = 180 + 40 * np.sin(2 * np.pi * 1.3 * t)
    voiced = sum(np.sin(2 * np.pi * h * np.cumsum(f0) / SR) / h for h in range(1, 12))
    env = (np.sin(2 * np.pi * 2.5 * t) > -0.3).astype(float)
    return 0.15 * voiced * env + 0.01 * rng.standard_normal(len(t))


def snr(a, b):
    return 10 * np.log10(np.sum(a ** 2) / np.sum((a - b) ** 2))


def test_imdct_matches_direct_formula():
    n = 64
    rng = np.random.default_rng(3)
    c = rng.standard_normal(n)
    t, k = np.arange(2 * n), np.arange(n)
    w = np.sin(np.pi * (t + 0.5) / (2 * n))
    direct = w * (np.cos(np.pi / n * (t[:, None] + 0.5 + n / 2) * (k[None, :] + 0.5)) @ c) * (2 / n)
    assert np.allclose(ca.imdct(c, n), direct, atol=1e-9)


def test_mdct_overlap_add_is_perfect_reconstruction():
    x = _speechy(0.5)
    c = ca.mdct_frames(x, ca.HOP)
    out = np.zeros((len(c) + 1) * ca.HOP)
    for m, row in enumerate(c):
        out[m * ca.HOP: m * ca.HOP + 2 * ca.HOP] += ca.imdct(row, ca.HOP)
    assert snr(x, out[ca.HOP: ca.HOP + len(x)]) > 100


def test_q9_main_component_quality():
    x = _speechy()
    st = ca.encode({"speech": x})
    no_noise = ca.Stream(st.rate, st.hop, st.samples, tuple(ca.Track(t.name, t.language, t.frames, ()) for t in st.tracks))
    assert snr(x, ca.decode(no_noise)) > 12


def test_xml_roundtrip_is_exact():
    st = ca.encode({"speech": _speechy(), "sound": 0.05 * np.random.default_rng(2).standard_normal(SR)})
    back = ca.from_xml(ca.to_xml(st))
    assert back.samples == st.samples and len(back.tracks) == 2
    for a, b in zip(st.tracks, back.tracks):
        assert a.frames == b.frames
        assert [(lo, hi, tuple((round(t, 3), d) for t, d in k)) for lo, hi, k in a.bands] == list(b.bands)


def test_runs_format_matches_report_style():
    assert ca._runs({14: 5, 15: -8, 16: -7, 30: -3, 32: 2}) == "14:5,-8,-7 30:-3,0,2"
    assert ca._runs({k: 1 for k in range(20)}).split() == ["0:" + ",".join(["1"] * 16), "16:1,1,1,1"]


def test_js_decoder_matches_python(tmp_path):
    st = ca.encode({"speech": _speechy(1.5), "music": 0.1 * np.sin(2 * np.pi * 440 * np.arange(SR) / SR)})
    assert any(d > ca.SILENT_DB for t in st.tracks for _, _, k in t.bands for _, d in k), "noise fill must be exercised"
    svg = tmp_path / "a.svg"
    svg.write_text(f"<svg>{ca.to_xml(st)}</svg>")
    py = ca.decode(ca.from_xml(svg.read_text()))
    out = tmp_path / "js.f32"
    subprocess.run(["node", str(ROOT / "tools/decode.js"), str(svg), str(out)], check=True)
    js = np.fromfile(out, dtype=np.float32)
    assert len(js) == len(py)
    assert np.max(np.abs(js - py)) < 1e-4
