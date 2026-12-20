/* svg-story CodeAudio decoder + player (C-DCT, Qwen-SVG report section 3.3).
   Mirrors svgstory/codeaudio.py. Browser: inlined in the SVG. Node: tests. */
(function (root) {
  "use strict";
  const FLOOR_DB = -120, SILENT_DB = -100;

  function mulberry32(seed) {
    let a = seed >>> 0;
    return function () {
      a = (a + 0x6d2b79f5) >>> 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  /* (track*2654435761 + frame*7919 + band*104729 + 1) mod 2^32, exact in float64 */
  function noiseSeed(track, frame, band) {
    const a = (track * 2654435761) % 4294967296;
    return (a + frame * 7919 + band * 104729 + 1) % 4294967296;
  }

  /* in-place radix-2 complex FFT (forward, e^{-i}) */
  function makeFFT(size) {
    const rev = new Uint32Array(size), bits = Math.log2(size);
    for (let i = 0; i < size; i++) {
      let r = 0;
      for (let b = 0; b < bits; b++) r = (r << 1) | ((i >>> b) & 1);
      rev[i] = r;
    }
    const cos = new Float64Array(size / 2), sin = new Float64Array(size / 2);
    for (let i = 0; i < size / 2; i++) { cos[i] = Math.cos(2 * Math.PI * i / size); sin[i] = -Math.sin(2 * Math.PI * i / size); }
    return function (re, im) {
      for (let i = 0; i < size; i++) {
        const j = rev[i];
        if (j > i) { let t = re[i]; re[i] = re[j]; re[j] = t; t = im[i]; im[i] = im[j]; im[j] = t; }
      }
      for (let len = 2; len <= size; len <<= 1) {
        const half = len >> 1, step = size / len;
        for (let i = 0; i < size; i += len) {
          for (let j = 0; j < half; j++) {
            const wr = cos[j * step], wi = sin[j * step];
            const a = i + j, b = a + half;
            const xr = re[b] * wr - im[b] * wi, xi = re[b] * wi + im[b] * wr;
            re[b] = re[a] - xr; im[b] = im[a] - xi; re[a] += xr; im[a] += xi;
          }
        }
      }
    };
  }

  function interp(x, xs, ys) {
    if (x <= xs[0]) return x < xs[0] ? FLOOR_DB : ys[0];
    if (x >= xs[xs.length - 1]) return x > xs[xs.length - 1] ? FLOOR_DB : ys[ys.length - 1];
    let lo = 0, hi = xs.length - 1;
    while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (xs[mid] <= x) lo = mid; else hi = mid; }
    return ys[lo] + (ys[hi] - ys[lo]) * (x - xs[lo]) / (xs[hi] - xs[lo]);
  }

  /* stream: {rate, hop, samples, peakLimit, profile, tracks:[{frames:Map(m->{g,bins:[[k,q]]}), bands:[{lo,hi,t:[],d:[]}]}]} */
  function decode(stream) {
    const n = stream.hop, Q = stream.profile, size = 2 * n, mCount = Math.floor(stream.samples / n) + 2;
    const out = new Float64Array((mCount + 1) * n);
    const fft = makeFFT(size);
    const win = new Float64Array(size), preC = new Float64Array(n), preS = new Float64Array(n);
    const postC = new Float64Array(size), postS = new Float64Array(size);
    for (let t = 0; t < size; t++) {
      win[t] = Math.sin(Math.PI * (t + 0.5) / size);
      const ph = Math.PI * (t + (n + 1) / 2) / size;
      postC[t] = Math.cos(ph); postS[t] = Math.sin(ph);
    }
    for (let k = 0; k < n; k++) { const ph = Math.PI * (n + 1) * k / size; preC[k] = Math.cos(ph); preS[k] = Math.sin(ph); }
    const coeffs = new Float64Array(n), main = new Uint8Array(n);
    const re = new Float64Array(size), im = new Float64Array(size);

    stream.tracks.forEach((tr, ti) => {
      for (let m = 0; m < mCount; m++) {
        coeffs.fill(0); main.fill(0);
        let any = false;
        const fr = tr.frames.get(m);
        if (fr) {
          const gain = Math.pow(10, fr.g / 20);
          for (const [k, q] of fr.bins) {
            coeffs[k] = Math.sign(q) * gain * (Math.abs(q) / Q) * (Math.abs(q) / Q);
            main[k] = 1; any = true;
          }
        }
        const time = m * n / stream.rate;
        tr.bands.forEach((b, bi) => {
          const db = interp(time, b.t, b.d);
          if (db <= SILENT_DB) return;
          const amp = Math.pow(10, db / 20), rnd = mulberry32(noiseSeed(ti, m, bi));
          for (let k = b.lo; k < b.hi; k++) {
            const r = rnd();
            if (!main[k]) { coeffs[k] = r >= 0.5 ? amp : -amp; any = true; }
          }
        });
        if (!any) continue;
        /* S = sum_k Z[k] e^{+i2pi tk/2n} = conj(FFT(conj(Z))) */
        re.fill(0); im.fill(0);
        for (let k = 0; k < n; k++) { re[k] = coeffs[k] * preC[k]; im[k] = -coeffs[k] * preS[k]; }
        fft(re, im);
        const base = m * n, scale = 2 / n;
        for (let t = 0; t < size; t++) {
          /* Re(e^{i ph} * conj(re + i im)) = cos*re + sin*im */
          out[base + t] += (postC[t] * re[t] + postS[t] * im[t]) * win[t] * scale;
        }
      }
    });
    const y = out.subarray(n, n + stream.samples);
    let peak = 0;
    for (let i = 0; i < y.length; i++) peak = Math.max(peak, Math.abs(y[i]));
    if (peak > stream.peakLimit) { const s = stream.peakLimit / peak; for (let i = 0; i < y.length; i++) y[i] *= s; }
    return y;
  }

  /* Parse from a generic element interface (DOM Element or the tiny Node shim). */
  function parse(audioEl) {
    const num = (el, a) => Number(el.getAttribute(a));
    const stream = {
      rate: num(audioEl, "rate"), hop: num(audioEl, "hop"), samples: num(audioEl, "samples"),
      peakLimit: num(audioEl, "peakLimit"), profile: Number(audioEl.getAttribute("profile").slice(1)), tracks: [],
    };
    for (const trackEl of audioEl.children) {
      const frames = new Map(), bands = [];
      for (const el of trackEl.children) {
        if (el.tagName === "g") {
          const base = num(el, "gainDb");
          for (const c of el.children) {
            const m = Math.round(parseFloat(c.getAttribute("at")) * stream.rate / stream.hop);
            const bins = [];
            for (const run of c.getAttribute("bins").split(" ")) {
              const [k0, vals] = run.split(":");
              vals.split(",").forEach((v, i) => { const q = Number(v); if (q) bins.push([Number(k0) + i, q]); });
            }
            frames.set(m, { g: base + num(c, "gainOffsetDb"), bins });
          }
        } else if (el.tagName === "band") {
          const t = [], d = [];
          for (const kv of el.getAttribute("knots").split(" ")) {
            const i = kv.lastIndexOf(":");
            t.push(parseFloat(kv.slice(0, i))); d.push(Number(kv.slice(i + 1)));
          }
          bands.push({ lo: num(el, "lo"), hi: num(el, "hi"), t, d });
        }
      }
      stream.tracks.push({ frames, bands });
    }
    return stream;
  }

  /* All CSS/WAAPI animations follow one clock: seek(t) sets every animation to t. */
  function seek(doc, t) {
    for (const a of doc.getAnimations()) { a.pause(); a.currentTime = t * 1000; }
  }

  function attachPlayer(svg) {
    const doc = svg.ownerDocument, audioEl = svg.getElementsByTagName("audio")[0];
    const overlay = doc.getElementById("play-overlay");
    seek(doc, 0);
    if (!audioEl) return;
    const stream = parse(audioEl), total = stream.samples / stream.rate;
    let ctx = null, buffer = null, source = null, startedAt = 0, offset = 0, playing = false;
    function tick() {
      if (!playing) return;
      const t = ctx.currentTime - startedAt;
      if (t >= total) { stop(); offset = 0; seek(doc, 0); return; }
      seek(doc, t);
      requestAnimationFrame(tick);
    }
    function stop() {
      if (source) { source.onended = null; source.stop(); source = null; }
      playing = false;
      if (overlay) overlay.style.display = "inline";
    }
    function play() {
      if (!buffer) {
        const pcm = decode(stream);
        buffer = ctx.createBuffer(1, pcm.length, stream.rate);
        buffer.copyToChannel(Float32Array.from(pcm), 0);
      }
      source = ctx.createBufferSource();
      source.buffer = buffer;
      source.connect(ctx.destination);
      startedAt = ctx.currentTime - offset;
      source.start(0, offset);
      playing = true;
      if (overlay) overlay.style.display = "none";
      requestAnimationFrame(tick);
    }
    svg.addEventListener("click", () => {
      ctx = ctx || new AudioContext({ sampleRate: stream.rate });
      if (playing) { offset = ctx.currentTime - startedAt; stop(); } else play();
    });
  }

  const api = { decode, parse, seek, attachPlayer, mulberry32, noiseSeed };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.SVGStory = api;
})(typeof window !== "undefined" ? window : globalThis);
