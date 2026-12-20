<div align="center">

# svg-story

### Animated cartoons with real voices, written as code in a single SVG file

**A Python toolkit (and an agent skill) for animated SVG with speech, text-to-speech voices,
lip-sync, character animation, calligraphy and MP4 export. An open-source implementation of
the Qwen-SVG CodeImage / CodeVideo / CodeLanguage / CodeAudio idea.**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![SVG](https://img.shields.io/badge/output-one%20SVG%20file-orange)
![Tests](https://img.shields.io/badge/tests-13%20passing-brightgreen)

<img src="docs/media/rewind.gif" width="49%" alt="Two children rewinding a moment of a school race, animated SVG cartoon"/> <img src="docs/media/bedroom.gif" width="49%" alt="A boy waking in his bedroom, animated SVG cartoon"/>

⭐ **If this is useful, please star the repo.** It helps other people find it.

</div>

---

## What it does

svg-story turns a short script into a **complete 2-minute cartoon episode**. The result is **one self-contained `.svg` file**
that holds everything as code:

| | Modality | How it is stored in the SVG |
|---|---|---|
| 🎨 | **CodeImage**: characters, sets, props | `<g>` groups, `<path>`, gradients, patterns, clip-path cel shading |
| 🎬 | **CodeVideo**: animation, camera, lip-sync | CSS `@keyframes` on one shared timeline, `steps()` for mouth shapes and poses, pivot groups for joints |
| ✍️ | **CodeLanguage**: titles, subtitles, calligraphy | `<text>`, glyph-outline handwriting, Chinese stroke-order calligraphy |
| 🔊 | **CodeAudio**: voices, music, sound effects | `<audio>` made of MDCT `<cosine>` coefficients (C-DCT, q9) plus noise-band envelopes, decoded in the browser by a tiny JS decoder |

Open the SVG in a browser and press play. Animation and audio stay in sync from that one file, with no video
codec, no server and no external assets. `render.mjs` exports the same file to **MP4**.

## 🧩 How an episode is written

Three plain Python modules per episode — no scene compiler, no asset pipeline:

```python
# script.py: dialogue and story marks. Timing comes from the real voice clips.
tl.mark("jar")
tl.say("narrator", "The sky above you matches your mood.")
tl.say("taro", "Whoa! I have my own personal sunshine!", "happy")

# scenes.py: actors act on marks
taro = Actor(stage, cast.taro(), "taro", 600, 640)
taro.emote(m["taro_sun"], "happy").cheer(m["taro_sun"] + 0.6, 1.5)
taro.attach(props.personal_cloud(stage, "sun"), 0, -360, [(m["taro_sun"], t1)])
perform(actors, lines, t0, t1)   # lip-sync, nods, listeners look at the speaker
```

```python
# build.py: mix the soundtrack, compose the document
tl = run_script(script, VOICES, HERE / ".tts")   # one TTS take per line, cached and verified
mix = Mixer(tl.duration).speech(...).music(...).sound(...)
(HERE / "episode.svg").write_text(document(tl, stages, mix.render()))
```

## ✨ Features

- **Human-sounding voices**: local TTS through any OpenAI-compatible `/v1/audio/speech` server (the original used VoiceStudio's OmniVoice voice design: gender, age, pitch, accent), or Piper offline. Per-character speaker and instruct fields.
- **ASR-verified dialogue**: every line is transcribed after it is generated, with local whisper.cpp. Silent or mumbled takes are regenerated automatically,
  and `tools/check_episode.py` re-checks every line from the **encoded** soundtrack, not from the source audio.
- **Character rig**: walk, run, glide, hop, fly, fall, get up, wave, point, cheer, gaze and emote, with automatic **lip-sync**
  driven by speech loudness. Listeners turn to look at whoever is speaking.
- **Scene kit**: skies, hill towns, streets, rooms, rain, rainbows, personal weather clouds, lanterns, a parallax camera and a VHS rewind effect.
- **Procedural sound**: music beds, rain, thunder, pops, whooshes and more, synthesised in numpy. Music ducks automatically under dialogue.
- **Calligraphy**: Latin glyph outlines "written" in ink, and Chinese characters drawn stroke by stroke ([Make Me a Hanzi](https://github.com/skishore/makemeahanzi) data).
- **Two-pass timing**: scenes reference story marks rather than seconds, so every action lands on the real voice timing.
- **Codec parity tests**: the Python encoder and the browser decoder agree to within 1e-4.

## 🚀 Quick start

```sh
git clone https://github.com/Manamama-Deepseek-AI-01/svg-story && cd svg-story
python3 -m pip install -r requirements.txt    # numpy, fontTools, pytest
npm install                                   # playwright-core, used only for MP4 export
scripts/fetch_hanzi.sh                        # optional: Chinese calligraphy stroke data
python3 -m pytest tests -q
```

You need a speech backend for the dialogue: an OpenAI-compatible TTS server
(`SVGSTORY_TTS=voicestudio`), or **Piper** offline
(`SVGSTORY_TTS=piper`, the default on the Linux port below).

Then, for an episode directory that imports this toolkit:

```sh
python3 -m episodes.epNN.build                       # -> episodes/epNN/episode.svg
python3 tools/check_episode.py episodes/epNN          # every line audible in the encoded mix?
node render.mjs episodes/epNN/episode.svg episodes/epNN/episode.mp4
```

`tools/check_episode.py` takes a path, not a package, so episodes can live
outside this repository.

## 🐧 The CPU-only Linux port

This fork is the version I actually run: Ubuntu on a 4-core laptop, no GPU, no
VoiceStudio, no cloud calls. Changes against the original, all merged here:

- **Piper TTS** instead of VoiceStudio (`SVGSTORY_TTS=piper`, the default; model
  `~/.cache/piper/en_US-libritts-high.onnx`, override `PIPER_MODEL` / `PIPER_BIN`).
  A persistent `PiperVoice` object with a CLI fallback; the speaker is picked per
  character from `Voice.instruct`, with overrides in `piper_voices.json`.
- **whisper.cpp ASR** instead of the Python `openai-whisper` package. `tools/stt.py`
  is pure-stdlib: it starts one `whisper-server` per batch (`ggml-base.en.bin`,
  `-bo 5 -bs 5 -mc 0`) and falls back to `whisper-cli`. No virtualenv, no CUDA.
  Models are discovered under the AI_models folders; override with
  `SVGSTORY_ASR_MODEL` / `SVGSTORY_ASR_MODEL_DIRS`, binaries with
  `WHISPER_SERVER_BIN` / `WHISPER_CLI_BIN`.
- **System Chrome** for `render.mjs` (Playwright cache as fallback, `CHROME_PATH` override).
- **Bundled OFL fonts** (`fonts/`: Varela Round, Comic Neue) so macOS-only faces are not required.
- **One real bug fixed**: `Stage._name` passed layer names like `wide|happy` into
  `@keyframes`; `|` is not legal in a CSS identifier, so Chrome dropped the whole
  rule and *every* mouth shape rendered at opacity 1 — the biggest one covering the
  rest. Names are now slugified, with a regression test.

Timings on that machine: a 114-second episode builds from cached, verified takes in
about 22 s (5.6 MB SVG), and a full soundtrack check takes about 80 s. MP4 export is
the expensive part, roughly 1 s/frame at 24 fps.

See [`PORTING.md`](PORTING.md) for the item-by-item tracker and the environment table.

## 🔊 CodeAudio format (C-DCT)

```xml
<audio rate="32000" hop="1024" samples="4035200" profile="q9" peakLimit="0.98">
  <g id="audio-speech" data-language="en">
    <g at="0.512s" gainDb="-13">
      <cosine at="0.544s" gainOffsetDb="0" bins="21:6 44:9,0,-3 66:6"/>
    </g>
    <band lo="51" hi="77" knots="0.000s:-120 0.512s:-41 0.832s:-38"/>
  </g>
  <g id="audio-music">…</g>
  <g id="audio-sound">…</g>
</audio>
```

- MDCT with a sine window, 32 ms hop and 64 ms window. q9 weights: `a = sgn(q)·10^(g/20)·(|q|/9)²`.
- 11 background bands with dB envelopes, filled with seeded noise where the main coefficients are zero.
- About 20 KB per second of speech. The JS decoder is in [`svgstory/decoder.js`](svgstory/decoder.js),
  mirrored by [`svgstory/codeaudio.py`](svgstory/codeaudio.py) — the parity test pins the two together.

## 📁 Layout

```
svgstory/    codeaudio.py decoder.js motion.py rig.py kids.py robots.py
             scenery.py sound.py tts.py compose.py codelanguage.py
tools/       check_episode.py decode.js stt.py
fonts/       VarelaRound-Regular.ttf, ComicNeue-Bold.ttf (OFL)
render.mjs   SVG → MP4 (headless Chromium + ffmpeg)
docs/media/  rendered samples
```

Episodes are not shipped here — they are just `script.py` + `cast.py` + `scenes.py`
+ `build.py` in their own directory, and this repository stays the toolkit.

## Requirements and notes

- Python 3.11+ (numpy, fontTools, pytest), Node 18+, ffmpeg, whisper.cpp
  (`whisper-server` / `whisper-cli` plus a ggml model), and a TTS backend (Piper or any
  OpenAI-compatible server).
- Please keep characters original. The kit is meant for your own characters, not copies of existing franchises.
- `SKILL.md` is the authoring guide: script → cast → scenes → sound → build → verify.
  It is written for an agent, but it is the best human introduction too.

## Credits

- Lineage: this is a port and generalisation of the MIT-licensed original by **Syed Bahjat**
  (<https://github.com/SyedBahjat/claude-svg-skill>) — the rig, the scene kit, the CodeAudio
  codec and two finished episodes are his work. This fork renames the package to `svgstory`,
  drops the original tool-branded framing, and adds the CPU-only Linux path described above.
  The MIT copyright notice is kept in [`LICENSE`](LICENSE).
- Representation inspired by the **Qwen-SVG** tech report (CodeImage / CodeVideo / CodeLanguage / CodeAudio). This is an independent
  open implementation and contains no Qwen code or weights.
- Chinese stroke data: [Make Me a Hanzi](https://github.com/skishore/makemeahanzi), downloaded at setup and not redistributed.

## Keywords

animated SVG · SVG animation · SVG with audio · code-generated cartoon · AI animation · AI cartoon generator · text to animation ·
text to video · script to video · agent skill · LLM animation · Qwen-SVG · CodeAudio · CodeVideo · MDCT audio codec · lip-sync ·
character rig · 2D animation in Python · CSS keyframes · TTS · text-to-speech · voice design · Whisper · kids cartoon ·
storytelling · SVG to MP4 · generative media · multimodal SVG

## License

[MIT](LICENSE). Star ⭐, fork it, and make your own episodes.
