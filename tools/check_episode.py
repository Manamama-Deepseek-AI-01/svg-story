"""Delivery check: decode the episode's own <audio> with the browser decoder,
transcribe it with local whisper.cpp, and verify every scripted line is audible at its time.

    python3 tools/check_episode.py path/to/episode     # needs script.py, .tts and episode.svg
    python3 tools/check_episode.py                    # defaults to the current directory

The episode may live anywhere: the directory is loaded by path, not as an
`episodes.<name>` package, so the toolkit and its episodes can be kept apart.
"""
import importlib.util
import subprocess
import sys
from pathlib import Path

import numpy as np

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS.parent))
from svgstory import codeaudio  # noqa: E402
from svgstory.compose import run_script  # noqa: E402
from svgstory.tts import match_score, transcribe  # noqa: E402

ep = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
script_py = ep / "script.py"
if not script_py.exists():
    sys.exit(f"no script.py in {ep}")
svg = ep / "episode.svg"
if not svg.exists():
    sys.exit(f"no episode.svg in {ep} (build it first)")

slug = "".join(c if c.isalnum() else "_" for c in ep.name) or "episode"
spec = importlib.util.spec_from_file_location(f"{slug}_script", script_py)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

tl = run_script(mod.script, mod.VOICES, ep / ".tts")
raw = ep / "check.f32"
subprocess.run(["node", str(TOOLS / "decode.js"), str(svg), str(raw)], check=True)
pcm = np.fromfile(raw, dtype=np.float32)
clips = []
for i, ln in enumerate(tl.lines):
    a, b = int(ln.start * codeaudio.RATE), int((ln.end + 0.1) * codeaudio.RATE)
    p = ep / f".check_{i:02d}.wav"
    codeaudio.write_wav(p, pcm[a:b])
    clips.append(p)
heard = transcribe(clips)
bad = 0
for ln, p in zip(tl.lines, clips):
    s = match_score(ln.text, heard[str(p)])
    flag = "OK " if s >= 0.6 else "BAD"
    bad += s < 0.6
    print(f"{flag} {ln.start:6.1f}s {ln.who:8s} {s:.2f}  {ln.text[:50]!r} -> {heard[str(p)][:50]!r}")
    p.unlink()
raw.unlink()
print(f"{len(tl.lines) - bad}/{len(tl.lines)} lines intelligible in the encoded soundtrack")
sys.exit(1 if bad else 0)
