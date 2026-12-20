"""TTS with verification.

On Linux this port defaults to local Piper (SVGSTORY_TTS=piper), using the
Piper voice model in ~/.cache/piper (override with PIPER_MODEL). Set
SVGSTORY_TTS=voicestudio to use VoiceStudio's OpenAI-compatible endpoint.
Every line is checked with local whisper.cpp (tools/stt.py); bad takes are
rejected and re-generated with the next take/seed. Good takes are cached on
disk keyed by (text, voice, seed).
"""
from __future__ import annotations

import difflib
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import codeaudio

BASE_URL = os.environ.get("VOICESTUDIO_URL", "http://127.0.0.1:3900")
TTS_BACKEND = os.environ.get("SVGSTORY_TTS", "piper").lower()
TIMEOUT_S = 600
MAX_TAKES = 14
MIN_MATCH = 0.7
TARGET_RMS_DB = -19.0
ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Voice:
    """OmniVoice design tags: gender, age, pitch, accent."""
    instruct: str
    seed: int = 7
    speed: float = 1.0


def estimate_seconds(text: str) -> float:
    return 0.6 + 0.068 * len(text) / max(0.5, 1.0)


def _piper_model() -> Path:
    env = os.environ.get("PIPER_MODEL")
    if env:
        model = Path(env).expanduser()
        if not model.exists():
            raise RuntimeError(f"PIPER_MODEL does not exist: {model}")
        return model
    for name in ("en_US-libritts-high.onnx", "en_US-lessac-medium.onnx"):
        model = Path.home() / ".cache" / "piper" / name
        if model.exists():
            return model
    raise RuntimeError("no Piper voice model found in ~/.cache/piper; set PIPER_MODEL to a .onnx voice")


def _piper_speaker(voice: Voice, model: Path) -> int:
    cfg = json.loads(Path(str(model) + ".json").read_text())
    n = int(cfg.get("num_speakers", 1) or 1)
    if n <= 1:
        return 0
    overrides_file = Path(os.environ.get("PIPER_VOICES_FILE", ROOT / "piper_voices.json"))
    if overrides_file.exists():
        try:
            overrides = json.loads(overrides_file.read_text())
            if voice.instruct in overrides:
                return int(overrides[voice.instruct]) % n
        except Exception:
            pass
    digest = hashlib.sha256(voice.instruct.encode()).hexdigest()
    return int(digest[:8], 16) % n


_PIPER_VOICES: dict[str, object] = {}


def _piper_voice_object(model: Path):
    """Load and cache PiperVoice so the model is not reloaded per line.
    Returns None if the Python API is unavailable (CLI fallback is used)."""
    key = str(model.resolve())
    if key in _PIPER_VOICES:
        return _PIPER_VOICES[key]
    try:
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            from piper_tts import PiperVoice  # piper-tts >= 1.9
        obj = PiperVoice.load(key)
    except Exception:
        return None
    _PIPER_VOICES[key] = obj
    return obj


def _piper_request(text: str, voice: Voice, take: int) -> bytes:
    model = _piper_model()
    speaker = _piper_speaker(voice, model)
    length_scale = (1.0 / max(0.5, voice.speed)) * (1.0, 1.04, 0.97)[take % 3]
    noise = (0.667, 0.70, 0.63)[take % 3]
    noise_w = (0.8, 0.85, 0.75)[(take // 3) % 3]
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        out = Path(tmp.name)
    try:
        obj = _piper_voice_object(model)
        if obj is not None:
            try:
                import wave
                import warnings
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    from piper_tts import SynthesisConfig
                cfg_path = Path(str(model) + ".json")
                n_speakers = int(json.loads(cfg_path.read_text()).get("num_speakers", 1) or 1)
                syn = SynthesisConfig(
                    speaker_id=speaker if n_speakers > 1 else None,
                    length_scale=length_scale, noise_scale=noise, noise_w_scale=noise_w,
                )
                with wave.open(str(out), "wb") as wf:
                    obj.synthesize_wav(text, wf, syn_config=syn)
            except Exception as exc:
                raise RuntimeError(f"piper Python API failed for {text!r}: {exc}") from exc
        else:
            piper = os.environ.get("PIPER_BIN") or shutil.which("piper")
            if not piper:
                raise RuntimeError("piper CLI not found on PATH; pip install -U piper-tts")
            cmd = [piper, "-m", str(model), "-f", str(out),
                   "--length-scale", f"{length_scale:.3f}",
                   "--noise-scale", f"{noise:.3f}",
                   "--noise-w-scale", f"{noise_w:.3f}"]
            if speaker:
                cmd += ["--speaker", str(speaker)]
            proc = subprocess.run(cmd, input=text.encode(), capture_output=True, timeout=TIMEOUT_S)
            if proc.returncode != 0 or not out.exists() or out.stat().st_size < 100:
                raise RuntimeError(f"piper failed for {text!r}: {proc.stderr.decode(errors='replace')[-400:]}")
        if not out.exists() or out.stat().st_size < 100:
            raise RuntimeError(f"piper produced no audio for {text!r}")
        audio = out.read_bytes()
    finally:
        out.unlink(missing_ok=True)
    if audio[:4] != b"RIFF":
        raise RuntimeError(f"piper returned non-wav for {text!r}: {audio[:200]!r}")
    return audio


def _request(text: str, voice: Voice, seed: int, take: int = 0) -> bytes:
    """Synthesize one take. Piper is the Linux-port default; VoiceStudio keeps
    its OmniVoice duration-hint retry behaviour."""
    if TTS_BACKEND == "piper":
        return _piper_request(text, voice, take)
    if TTS_BACKEND != "voicestudio":
        raise RuntimeError(f"unknown SVGSTORY_TTS={TTS_BACKEND!r} (use 'piper' or 'voicestudio')")
    payload = {"model": "omnivoice", "input": text, "instruct": voice.instruct, "seed": seed,
               "speed": voice.speed, "response_format": "wav"}
    if take:
        payload["duration"] = round(estimate_seconds(text) / voice.speed * (1.05, 1.2, 1.35)[take % 3], 2)
    req = urllib.request.Request(f"{BASE_URL}/v1/audio/speech", data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:
            audio = resp.read()
    except urllib.error.URLError as exc:
        raise RuntimeError(f"VoiceStudio not reachable at {BASE_URL} - open the app first ({exc})") from exc
    if audio[:4] != b"RIFF":
        raise RuntimeError(f"VoiceStudio returned non-wav for {text!r}: {audio[:200]!r}")
    return audio


def _ok_key(text: str, voice: Voice) -> str:
    tag = ""
    if TTS_BACKEND == "piper":
        model = _piper_model()
        tag = f"|piper|{model.name}|{_piper_speaker(voice, model)}"
    return f"{text}|{voice.instruct}|{voice.speed}{tag}"


def _key(text: str, voice: Voice, seed: int, take: int = 0) -> str:
    extra = []
    if TTS_BACKEND == "piper":
        model = _piper_model()
        extra = [str(model), _piper_speaker(voice, model)]
    raw = json.dumps([text, voice.instruct, voice.speed, seed] + ([take % 3] if take else []) + extra)
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


# ---------------------------------------------------------------- checks
_NUM = re.compile(r"\d")


_CONTRACTIONS = {
    "i'm": "i am", "you're": "you are", "we're": "we are", "they're": "they are",
    "it's": "it is", "that's": "that is", "there's": "there is", "what's": "what is",
    "he's": "he is", "she's": "she is", "who's": "who is", "here's": "here is",
    "let's": "let us", "don't": "do not", "doesn't": "does not", "didn't": "did not",
    "can't": "cannot", "won't": "will not", "isn't": "is not", "aren't": "are not",
    "wasn't": "was not", "weren't": "were not", "haven't": "have not",
    "hasn't": "has not", "hadn't": "had not", "wouldn't": "would not",
    "couldn't": "could not", "shouldn't": "should not", "i'll": "i will",
    "you'll": "you will", "we'll": "we will", "they'll": "they will",
    "i've": "i have", "you've": "you have", "we've": "we have", "they've": "they have",
    "i'd": "i would", "you'd": "you would", "he'd": "he would", "she'd": "she would",
    "we'd": "we would", "they'd": "they would",
}


def _words(s: str) -> list[str]:
    s = s.lower().replace("\u2019", "'")
    for k, v in _CONTRACTIONS.items():
        s = re.sub(rf"\b{re.escape(k)}\b", v, s)
    return re.findall(r"[a-z']+", s.replace("-", " "))


def match_score(expected: str, heard: str) -> float:
    """Share of expected words (ignoring number words) that the ASR heard."""
    numbers = {"zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
               "eleven", "twelve", "twenty", "thirty", "forty", "fifty", "hundred", "first", "second"}
    # ASR spells interjections inconsistently ("Ow!" -> "Oh"), like number words.
    interjections = {"ow", "oh", "ouch", "ah", "aah", "ooh", "hmm", "hm", "huh", "ugh", "whoa", "woah"}
    ignored = numbers | interjections
    want = [w for w in _words(expected) if w not in ignored]
    got = set(_words(heard))
    if not want:
        return 1.0 if heard.strip() else 0.0
    # names get spelled differently (Hana -> Hannah), so near-spellings count
    close = lambda w: w in got or bool(difflib.get_close_matches(w, got, n=1, cutoff=0.7))
    return sum(close(w) for w in want) / len(want)


def transcribe(paths: list[Path]) -> dict[str, str]:
    """Run tools/stt.py with the current Python. That script uses local
    whisper.cpp (one whisper-server per batch, whisper-cli fallback) and needs
    only the standard library; override the interpreter with WHISPER_PYTHON
    if needed."""
    py = os.environ.get("WHISPER_PYTHON") or sys.executable
    res = subprocess.run([py, str(ROOT / "tools/stt.py"), *map(str, paths)],
                         capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"whisper failed ({py} tools/stt.py): {res.stderr[-1000:]}")
    return json.loads(res.stdout.strip().splitlines()[-1])


# ---------------------------------------------------------------- clean-up
def tidy(path: Path) -> np.ndarray:
    """Trim silence, fade edges, normalise loudness. Returns signal at codeaudio.RATE.
    Guarantees a 100 ms lead/tail pad even when the take starts/ends on speech,
    so the ASR check and the browser player do not clip the first/last phoneme."""
    x = codeaudio.read_wav(path)
    hop = codeaudio.RATE // 100
    env = np.sqrt(np.convolve(x ** 2, np.ones(hop) / hop, mode="same"))
    loud = np.nonzero(env > 0.01)[0]
    if len(loud):
        pad = int(0.10 * codeaudio.RATE)
        start = max(0, loud[0] - pad)
        end = min(len(x), loud[-1] + pad)
        x = x[start:end].copy()
        lead = pad - (loud[0] - start)
        tail = pad - (end - loud[-1])
        if lead > 0:
            x = np.concatenate([np.zeros(lead, dtype=x.dtype), x])
        if tail > 0:
            x = np.concatenate([x, np.zeros(tail, dtype=x.dtype)])
    fade = min(len(x) // 2, int(0.01 * codeaudio.RATE))
    ramp = np.linspace(0, 1, fade)
    x[:fade] *= ramp
    x[len(x) - fade:] *= ramp[::-1]
    rms = np.sqrt(np.mean(x ** 2)) + 1e-9
    x = x * (10 ** (TARGET_RMS_DB / 20) / rms)
    peak = np.max(np.abs(x))
    return x * (0.95 / peak) if peak > 0.95 else x


# ---------------------------------------------------------------- main entry
class VoiceBank:
    """Synthesize + verify a whole script. Call render(lines) -> {index: Path}."""

    def __init__(self, cache: Path):
        self.cache = Path(cache)
        self.cache.mkdir(parents=True, exist_ok=True)
        self.ok_file = self.cache / "verified.json"
        self.ok = json.loads(self.ok_file.read_text()) if self.ok_file.exists() else {}

    def _save(self) -> None:
        self.ok_file.write_text(json.dumps(self.ok, indent=1))

    def render(self, lines: list[tuple[str, Voice]]) -> list[Path]:
        """lines: [(text, voice)]. Returns one verified wav per line."""
        result: list[Path | None] = [None] * len(lines)
        tries = [0] * len(lines)
        for i, (text, voice) in enumerate(lines):
            k = self.ok.get(_ok_key(text, voice))
            if k and (self.cache / f"{k}.wav").exists():
                result[i] = self.cache / f"{k}.wav"
        while any(r is None for r in result):
            todo = [i for i, r in enumerate(result) if r is None]
            batch = {}
            for i in todo:
                text, voice = lines[i]
                if tries[i] >= MAX_TAKES:
                    raise RuntimeError(f"no clean take after {MAX_TAKES} seeds: {voice.instruct!r} {text!r}")
                take = tries[i]
                seed = voice.seed + 101 * take
                tries[i] += 1
                p = self.cache / f"{_key(text, voice, seed, take)}.wav"
                if not p.exists():
                    p.write_bytes(_request(text, voice, seed, take))
                batch[i] = p
            heard = transcribe(list(batch.values()))
            for i, p in batch.items():
                text, voice = lines[i]
                score = match_score(text, heard.get(str(p), ""))
                if score >= MIN_MATCH:
                    result[i] = p
                    self.ok[_ok_key(text, voice)] = p.stem
                else:
                    print(f"  reject take {tries[i]} ({score:.2f}) {text[:40]!r} heard {heard.get(str(p), '')[:40]!r}")
            self._save()
        return result  # type: ignore[return-value]
