"""Batch speech-to-text with local whisper.cpp (no Python ASR packages).

    python3 tools/stt.py a.wav b.wav ... > out.json

Starts one local whisper-server for the batch (model loaded once), posts each
clip to it, and prints a JSON object mapping the input path to its transcript.
If whisper-server is unavailable or fails, falls back to whisper-cli per file.
Only Python's standard library is required.

Environment overrides:
  SVGSTORY_ASR_MODEL        model path, or alias like base.en (default)
                              (legacy WHISPER_MODEL is also accepted)
  SVGSTORY_ASR_MODEL_DIRS   os.pathsep-separated extra model directories
  WHISPER_SERVER_BIN          whisper-server binary
  WHISPER_CLI_BIN             whisper-cli binary
  WHISPER_CPP_TIMEOUT         per-clip timeout in seconds (default 180)
"""
from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

DEFAULT_MODEL = "ggml-base.en.bin"
DEFAULT_MODEL_DIRS = (
    Path("/media/zezen/HP_P7_Data/Temp/AI_models/whisper.cpp-models"),
    Path("/media/zezen/HP_P7_Data/Temp/AI_models"),
    Path.home() / "Downloads" / "AI_models",
    Path.home() / "Downloads" / "AI_models" / "whisper.cpp-models",
    Path("/storage/sdcard1/LLMs"),
    Path.home() / ".cache" / "whisper.cpp",
)


def _env_timeout() -> float:
    try:
        return float(os.environ.get("WHISPER_CPP_TIMEOUT", "180"))
    except ValueError:
        return 180.0


def _model_dirs() -> list[Path]:
    dirs: list[Path] = []
    extra = os.environ.get("SVGSTORY_ASR_MODEL_DIRS", "")
    for piece in extra.split(os.pathsep):
        if piece.strip():
            dirs.append(Path(piece).expanduser())
    dirs.extend(DEFAULT_MODEL_DIRS)
    seen: set[Path] = set()
    out: list[Path] = []
    for d in dirs:
        if d not in seen:
            seen.add(d)
            out.append(d)
    return out


def resolve_model(spec: str | None = None) -> Path:
    spec = (spec or os.environ.get("SVGSTORY_ASR_MODEL")
            or os.environ.get("WHISPER_MODEL") or DEFAULT_MODEL).strip()
    candidate = Path(spec).expanduser()
    if candidate.is_file():
        return candidate.resolve()

    names = [spec] if spec.endswith((".bin", ".gguf")) else []
    if not names:
        name = spec if spec.startswith("ggml-") else f"ggml-{spec}"
        if not name.endswith(".bin"):
            name += ".bin"
        names.extend([name, spec, spec + ".bin"])

    searched: list[Path] = []
    for root in _model_dirs():
        for sub in (root, root / "whisper.cpp-models"):
            searched.append(sub)
            for name in names:
                p = sub / name
                if p.is_file():
                    return p.resolve()

    hint = ", ".join(str(p) for p in _model_dirs())
    raise RuntimeError(
        f"whisper.cpp model {spec!r} not found (looked for {names}); "
        f"set SVGSTORY_ASR_MODEL or put it under one of: {hint}"
    )


def _find_bin(env_name: str, name: str) -> str | None:
    env = os.environ.get(env_name)
    if env:
        p = Path(env).expanduser()
        if p.is_file() and os.access(p, os.X_OK):
            return str(p)
        raise RuntimeError(f"{env_name} is not an executable file: {p}")
    local = Path.home() / ".local" / "bin" / name
    if local.is_file() and os.access(local, os.X_OK):
        return str(local)
    return shutil.which(name)


def _multipart(fields: dict[str, str], filename: str, data: bytes) -> tuple[str, bytes]:
    boundary = "----svg-asr-" + uuid.uuid4().hex
    chunks: list[bytes] = []
    for key, value in fields.items():
        chunks.append(
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="{key}"\r\n\r\n'
            f"{value}\r\n".encode()
        )
    safe_name = filename.replace('"', "_")
    chunks.append(
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{safe_name}"\r\n'
        "Content-Type: audio/wav\r\n\r\n".encode()
    )
    chunks.append(data)
    chunks.append(f"\r\n--{boundary}--\r\n".encode())
    return boundary, b"".join(chunks)


def _start_server(server: str, model: Path, log) -> tuple[subprocess.Popen, str, urllib.request.OpenerDirector]:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()

    # Match whisper-cli's defaults (beam 5 / best-of 5) and keep each clip
    # independent of the previous one (-mc 0).  With server defaults
    # (-bs -1, -bo 2) the same audio decoded slightly differently.
    cmd = [server, "-m", str(model), "--host", "127.0.0.1", "--port", str(port),
           "-nt", "-l", "en", "-bo", "5", "-bs", "5", "-mc", "0"]
    proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, text=True)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    base = f"http://127.0.0.1:{port}"
    deadline = time.time() + 30
    try:
        while time.time() < deadline:
            if proc.poll() is not None:
                raise RuntimeError(f"whisper-server exited with {proc.returncode}")
            try:
                with opener.open(base + "/", timeout=1.0) as resp:
                    if resp.status == 200:
                        return proc, base, opener
            except Exception:
                time.sleep(0.1)
        raise RuntimeError("timed out waiting for whisper-server to start")
    except Exception:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except Exception:
                proc.kill()
        raise


def _server_transcribe(path: str, base: str, opener: urllib.request.OpenerDirector) -> str:
    data = Path(path).read_bytes()
    boundary, body = _multipart(
        {"response_format": "json", "language": "en"},
        Path(path).name, data,
    )
    req = urllib.request.Request(
        base + "/inference", data=body, method="POST",
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
    )
    with opener.open(req, timeout=_env_timeout()) as resp:
        raw = resp.read()
    try:
        obj = json.loads(raw.decode("utf-8", errors="replace"))
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"whisper-server returned non-JSON: {raw[:300]!r}") from exc
    if "text" not in obj:
        raise RuntimeError(f"whisper-server response has no text: {raw[:300]!r}")
    return obj["text"].strip()


def _via_server(server: str, model: Path, paths: list[str]) -> dict[str, str]:
    with tempfile.TemporaryFile(mode="w+", encoding="utf-8", errors="replace") as log:
        proc: subprocess.Popen | None = None
        try:
            proc, base, opener = _start_server(server, model, log)
            return {path: _server_transcribe(path, base, opener) for path in paths}
        except Exception as exc:
            if proc is not None:
                try:
                    proc.terminate()
                    proc.wait(timeout=5)
                except Exception:
                    proc.kill()
            log.seek(0)
            details = log.read().strip()
            raise RuntimeError(f"{exc}" + (f" | server log: {details[-500:]}" if details else "")) from exc
        finally:
            if proc is not None and proc.poll() is None:
                try:
                    proc.terminate()
                    proc.wait(timeout=5)
                except Exception:
                    proc.kill()


def _via_cli(cli: str, model: Path, paths: list[str]) -> dict[str, str]:
    out: dict[str, str] = {}
    timeout = _env_timeout()
    for path in paths:
        cmd = [cli, "-m", str(model), "-f", path, "-nt", "-np", "-l", "en"]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        if res.returncode != 0:
            raise RuntimeError(f"whisper-cli failed for {path!r}: {res.stderr[-800:]}")
        out[path] = " ".join(res.stdout.split())
    return out


def transcribe(paths: list[str]) -> dict[str, str]:
    if not paths:
        return {}
    model = resolve_model()
    server = _find_bin("WHISPER_SERVER_BIN", "whisper-server")
    if server:
        try:
            return _via_server(server, model, paths)
        except Exception as exc:
            print(f"stt: whisper-server failed ({exc}); falling back to whisper-cli",
                  file=sys.stderr)
    cli = _find_bin("WHISPER_CLI_BIN", "whisper-cli")
    if not cli:
        raise RuntimeError(
            "no whisper.cpp binary found: install whisper-server or whisper-cli "
            "(or set WHISPER_SERVER_BIN / WHISPER_CLI_BIN)"
        )
    return _via_cli(cli, model, paths)


def main(argv: list[str]) -> int:
    try:
        result = transcribe(argv)
    except Exception as exc:
        print(f"stt: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
