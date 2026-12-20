# svg-story — port notes and test log

This is the toolkit I actually run: `above-hp2-silver`, Ubuntu 27.04,
Intel i5-8265U, **CPU-only**, no VoiceStudio, no cloud calls. It started as a
copy of the original MIT-licensed project by Syed Bahjat
(<https://github.com/SyedBahjat/claude-svg-skill>) and has since been renamed,
generalised and published as
[`svg-story`](https://github.com/Manamama-Deepseek-AI-01/svg-story).

Host paths and timings below are this machine's; the code itself is portable.

Naming: package `svgstory`, env prefix `SVGSTORY_`, browser global `SVGStory`.
The original author's copyright stays in `LICENSE`; see the Credits section of
the README.

Episodes are **not** in this repository. They live in
`/home/zezen/Downloads/episodes/{ep01,ep02,ep03}`, and the toolkit finds them
from anywhere (see items 15–17).

## Status

| # | Item | Status | Notes |
|---|---|---|---|
| 1 | Copy repo to new folder | DONE | `svg-creator-local/` (original untouched; `.git` copied too) |
| 2 | Python env | DONE | No venv needed: system `python3` has numpy/scipy/fontTools/pytest; the old `.venv` was removed |
| 3 | Linux fonts (`Arial Rounded` / `Chalkboard SE`) | DONE | `fonts/VarelaRound-Regular.ttf`, `fonts/ComicNeue-Bold.ttf` (OFL); `episodes/ep01|ep02/scenes.py` point at them; dropped TTC face index 2 |
| 4 | ASR verification | DONE | Replaced `openai-whisper` with **whisper.cpp** via `tools/stt.py`: pure-stdlib client starts one `whisper-server` per batch (`ggml-base.en.bin`, `-bo 5 -bs 5 -mc 0`), falls back to `whisper-cli`. No Python ASR package needed; old `openai-whisper` was uninstalled |
| 5 | Piper TTS backend | DONE | `SVGSTORY_TTS=piper` default in this port; uses `~/.cache/piper/en_US-libritts-high.onnx` (override `PIPER_MODEL`, `PIPER_BIN`). Persistent `PiperVoice` Python API with CLI fallback; per-character speaker from `Voice.instruct` (overrides in `piper_voices.json`). VoiceStudio still works with `SVGSTORY_TTS=voicestudio` |
| 6 | Headless browser for `render.mjs` | DONE | Uses system Chrome (`/usr/bin/google-chrome`), Playwright cache fallback Linux+macOS, `CHROME_PATH` override; `npm install` added `playwright-core` (14 MB) |
| 7 | `pytest tests -q` | DONE | 13 passed with system `python3` (added tests for interjections + contractions in `match_score`) |
| 8 | Build ep02 with Piper + whisper.cpp | DONE | 21.6 s from cached verified takes (41 lines); `episodes/ep02/episode.svg` = 10.9 MB |
| 9 | `tools/check_episode.py episodes/ep02` | DONE | 41/41 lines intelligible in encoded soundtrack (~80 s with whisper.cpp `base.en`) |
| 10 | Render MP4 smoke test | DONE (earlier) | 2 fps smoke -> `/tmp/opencode/ep02_smoke.mp4` (140.3 s, h264+aac, 1280x720); ~1.06 s/frame on this CPU => full 24 fps ep02 (~3236 frames) ≈ 55–60 min if needed |
| 11 | Docs updated (`README.md`, `SKILL.md`, `PORTING.md`) | DONE | `python3` commands, whisper.cpp notes, new path |
| 12 | Chinese calligraphy data | DONE | `scripts/fetch_hanzi.sh` run -> `data/graphics.txt` (30 MB); needed for ep02 title |
| 13 | Mouth/lip-sync animation bug | DONE | `Stage._name` passed layer names like `wide\|happy` straight into `@keyframes`; `|` is not legal in a CSS identifier, so Chrome dropped the whole rule and **every** mouth shape rendered at opacity 1 (the largest, `wide`, covered the rest). Names are now slugified. Fixed for all episodes; regression test added |
| 14 | ep03 `The Consolation Engine` | DONE | New episode from the 1857 "modest proposal" fable: `episodes/ep03/{script,cast,props,scenery,scenes,build}.py`; brass LLMa automaton with gauge, plaque and paper tape; night cotton field; 114 s; 30/30 lines intelligible; 5.6 MB SVG |

## How to run (this box)

```bash
cd /home/zezen/Downloads/GitHub/svg-creator-local
python3 -m pytest tests -q
python3 -m episodes.ep02.build          # -> episodes/ep02/episode.svg
python3 tools/check_episode.py episodes/ep02
node render.mjs episodes/ep02/episode.svg episodes/ep02/episode.mp4

python3 -m episodes.ep03.build          # -> episodes/ep03/episode.svg
python3 tools/check_episode.py episodes/ep03
node render.mjs episodes/ep03/episode.svg episodes/ep03/episode.mp4
```

Environment switches:
- `SVGSTORY_TTS=piper|voicestudio` (default `piper` in this copy)
- `PIPER_MODEL=/path/to/voice.onnx` (default `~/.cache/piper/en_US-libritts-high.onnx`)
- `PIPER_BIN=/path/to/piper`
- `SVGSTORY_ASR_MODEL=ggml-base.en.bin` (alias or full path; legacy `WHISPER_MODEL` also accepted)
- `SVGSTORY_ASR_MODEL_DIRS=/colon:/separated:/dirs` (prepended to the built-in `AI_models` search list)
- `WHISPER_SERVER_BIN` / `WHISPER_CLI_BIN` (default: `~/.local/bin/whisper-server` / `whisper-cli`, then `PATH`)
- `WHISPER_CPP_TIMEOUT=180` (seconds per clip)
- `WHISPER_PYTHON=/path/to/python` (optional interpreter override for `tts.py::transcribe()`; no ASR package required)
- `CHROME_PATH=/usr/bin/google-chrome`

## ASR (whisper.cpp) design

- `tools/stt.py` needs only the Python standard library.
- Model lookup: `SVGSTORY_ASR_MODEL` (or legacy `WHISPER_MODEL`), default
  `ggml-base.en.bin`. Searches `SVGSTORY_ASR_MODEL_DIRS`, then
  `/media/zezen/HP_P7_Data/Temp/AI_models/whisper.cpp-models` (and its parent),
  `~/Downloads/AI_models` (+ `whisper.cpp-models`), `/storage/sdcard1/LLMs`,
  `~/.cache/whisper.cpp`.
- Batch mode: binds an ephemeral port on `127.0.0.1`, launches one
  `whisper-server -m MODEL --host 127.0.0.1 --port PORT -nt -l en -bo 5 -bs 5 -mc 0`,
  POSTs each WAV as multipart to `/inference` (`response_format=json`), and
  terminates the server in `finally`. Proxy env vars are bypassed for loopback.
- Fallback: if `whisper-server` is missing or fails, `whisper-cli` is called per
  file (`-m MODEL -f FILE -nt -np -l en`).
- Binary caveat: `/usr/bin/whisper-cli` is broken on this box (`libomp.so.5`);
  the script prefers `~/.local/bin/whisper-cli` / `whisper-server` (1.9.1, linked
  against `~/.local/lib`).
- Old `~/.cache/whisper/base.en.pt` (139 MB) is orphaned after `pip uninstall
  openai-whisper`; safe to delete separately.

## Piper voice mapping

Piper has no OmniVoice-style `instruct` tags. The port maps each distinct
`Voice.instruct` string to a stable speaker id in `en_US-libritts-high` (904
speakers) via SHA-256, so every character in a script gets a consistent,
distinct voice across all lines. Retries vary noise/length slightly. If you
want a specific voice, set `PIPER_MODEL` to another Piper voice (single-speaker
models ignore the speaker id, so all characters then share one voice; for
per-character control modify `_piper_speaker` in `svgstory/tts.py`).

Note: the original font-family CSS for subtitles/titles still names
Arial Rounded / Chalkboard SE with `sans-serif` fallback; outlined title/logo
text is rendered via fontTools from the bundled fonts, so it is fixed, while
plain `<text>` subtitles fall back to DejaVu/Liberation sans in Chrome.

## Test log

- `python3 -m pytest tests -q`: 12 passed.
- `tools/stt.py` smoke: 2 clips via `whisper-server` + `ggml-base.en.bin` in
  4.8 s (~360 MB RSS); CLI fallback also verified.
- Subtlety found during testing: `whisper-server` defaults (`-bs -1 -bo 2`)
  decoded one clip as "So fun, happy!" while `whisper-cli` defaults
  (`-bs 5 -bo 5`) said "So, I'm happy." Passing `-bo 5 -bs 5 -mc 0` to the
  server makes it match `whisper-cli`; the line then scores 0.80 instead of
  0.40. Keep those flags.
- ep02 build: 21.6 s from cached verified takes, `episode.svg` = 10.9 MB.
  Earlier logic fixes still in place:
  - `match_score` ignores interjections and expands contractions.
  - `tidy()` guarantees 100 ms lead/tail silence.
  - `piper_voices.json` pins narrator speaker 7.
- `python3 tools/check_episode.py episodes/ep02`: **41/41 OK** in the encoded
  soundtrack (~80 s).
- Render smoke (earlier, unchanged): `node render.mjs episodes/ep02/episode.svg
  /tmp/opencode/ep02_smoke.mp4 2` -> h264 1280x720 + aac 140.3 s; extracted
  frames at t=4 s and t=52 s looked correct.
- **ep03 build**: `python3 -m episodes.ep03.build` -> 33 s with cached takes,
  `episodes/ep03/episode.svg` = 5.6 MB, 114.1 s of audio, 30 lines.
- **ep03 check**: `python3 tools/check_episode.py episodes/ep03` -> **30/30 OK**
  (~1 min 55 s). Weakest scores are proper nouns the ASR mangles by design
  ("drapetomania", "the archive"), not missing audio.
- **ep03 lips**: verified by seeking the SVG in Chrome and reading computed
  opacity of every mouth layer - exactly one layer is visible at any time, and
  the LLMa automaton lip-syncs through `perform()`.
- **Render smoke**: `node render.mjs episodes/ep03/episode.svg
  /tmp/opencode/ep03_smoke.mp4 2` -> h264 1280x720 + aac, 114.0 s; frames at
  t=20 s (field, both characters), t=102 s (Josiah has walked off, the engine
  is alone and still talking) and t=111 s (end card) all correct. Because ep03
  rides the same rig, a 2 fps smoke suffices for the pipeline.
- Two rig/keyframe bugs found while inspecting ep03 stills, both now fixed:
  1. `Stage._name` produced `@keyframes kf_f_josiah_wide|happy_70{...}`; `|` is
     illegal in a CSS identifier, so Chrome discarded the rule and **all four**
     mouth shapes stayed at opacity 1 (the widest one, drawn last, hid the
     others). `ep02` had the same defect; screenshots of its mouths looked
     "open" for the same reason. Names are slugified now, and
     `tests/test_motion.py` asserts the keyframe name is a valid identifier
     (13 tests pass now).
  2. `ep03`'s actor dict used `"engine"` as the key while the script says
     `who="llma"`, so the automaton neither lip-synced nor looked at anyone.
     The key is now `"llma"`; its mouth moves and its gaze follows the speaker.
- `episodes/ep02/episode.svg` was rebuilt after the keyframe fix (10.9 MB,
  45 s); nothing else in it changed.
- `episodes/ep02/episode.svg` is in the worktree (open in a browser: click to
  play with sound). The original repo's deleted demo files remain deleted as
  requested.

## Rename, publish, and the move out of the repo (2026-12-20)

Episodes were moved to `/home/zezen/Downloads/episodes` so the published
repository stays a lean toolkit. Three things broke as a consequence, and each
got a real fix rather than a path hack:

| # | Item | Status | Notes |
|---|---|---|---|
| 15 | Package rename | DONE | `claudesvg` → `svgstory`, browser global `ClaudeSVG` → `SVGStory`, env prefix `CLAUDE_SVG_*` → `SVGSTORY_*`; repo published as **svg-story**. No `claude` string left in code or docs except the upstream URL in Credits (attribution). |
| 16 | `check_episode.py` was package-bound | DONE | It did `__import__("episodes.<name>.script")`, so an episode outside the toolkit could not be checked. It now loads `script.py` by path and calls `tools/decode.js` by absolute path, so any directory works: `tools/check_episode.py /path/to/epNN` |
| 17 | Font lookup depended on the cwd | DONE | `ep0X/scenes.py` did `parents[2]/fonts`, i.e. "the toolkit is my parent". New `svgstory/fonts.py` resolves `$SVGSTORY_FONTS` → `<pkg>/../fonts` → `<pkg>/fonts` → `./fonts`, and episodes import `ROUNDED`/`CHALK` from it. |
| 18 | The toolkit was not installable | DONE | Added `pyproject.toml` (`pip install -e .`), `svgstory.__version__`, `decoder.js` as package data. Episode dirs no longer need `PYTHONPATH`. |
| 19 | Repo lean-up | DONE | `docs/media` pruned to two GIFs (2.8 MB, from 12 MB); `.gitignore` gained `.claude/`, `.codex/`, `.playwright/`, `.vscode/`, `*.mp4` and the ASR scratch files (all comments on their own lines — gitignore has no trailing comments). |

Verification after the move, with `PYTHONPATH=/home/zezen/Downloads/GitHub/svg-creator-local`
and cwd `/home/zezen/Downloads` (the episodes' new parent):

```sh
python3 -m episodes.ep03.build          # 16.6 s, episode.svg 5.6 MB, no "Claude" strings
python3 -m pytest tests -q              # 13 passed
```
