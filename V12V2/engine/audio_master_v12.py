"""V12V2 audio: narration TTS -> words.json -> mix (VO + rain/room bed + timed SFX + BGM with silence drops) ->
-14.0 LUFS / <= -1.0 dBTP master (clean gain + oversampled limiter, iterated) -> 1-word Montserrat Bold captions.

Run with the audio venv (numpy, soundfile, kokoro, faster-whisper):
  venvs/audio_cpu/Scripts/python.exe V12V2/engine/audio_master_v12.py vo|mix|captions|all <episode_dir>
"""
from __future__ import annotations

import json
import math
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
V12_ROOT = Path(__file__).resolve().parents[1]
SFX = REPO / "assets" / "sfx"
BGM = REPO / "assets" / "bgm"
SR = 48000
TARGET_LUFS, CEIL_DBTP = -14.0, -1.0


def _asset_path(kind: str, filename: str) -> Path:
    """Resolve V12V2/assets/<kind>/<filename> first, falling back to repo-root assets/."""
    local = V12_ROOT / "assets" / kind / filename
    return local if local.exists() else (REPO / "assets" / kind / filename)


def _story(ep):
    return json.loads((ep / "story.json").read_text(encoding="utf-8"))


# ----------------------------------------------------------------------------- VO + words
def vo(ep: Path):
    import numpy as np
    import soundfile as sf
    from kokoro import KPipeline
    st = _story(ep)
    a = st["audio"]
    out = ep / "audio"
    out.mkdir(parents=True, exist_ok=True)
    pipe = KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M")
    lead_n = int(24000 * a.get("lead_in", 0.35))
    gap_n = int(24000 * a.get("sentence_gap", 0.28))
    chunks = [np.zeros(lead_n, np.float32)]
    sentences = []
    cur = lead_n
    for sent in re.split(r'(?<=[.!?])\s+|(?<=[.!?]")\s+|(?<=[.!?]\')\s+', st["narration"].strip()):
        audio = np.concatenate([np.asarray(x, np.float32) for _, _, x in
                                pipe(sent, voice=a.get("voice", "am_michael"), speed=float(a.get("speed", 1.0)))])
        sentences.append({"text": sent, "start": round(cur / 24000.0, 3), "end": round((cur + len(audio)) / 24000.0, 3)})
        chunks += [audio, np.zeros(gap_n, np.float32)]
        cur += len(audio) + gap_n
    wav = np.concatenate(chunks)
    (out / "vo_sentences.json").write_text(json.dumps(sentences, indent=1), encoding="utf-8")
    sf.write(out / "vo_24k.wav", wav, 24000)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(out / "vo_24k.wav"), "-ar", str(SR),
                    str(out / "vo.wav")], check=True)
    align(ep)


def _align_sentence(toks, heard_sub, t0, t1):
    """Map script tokens in a sentence to real Whisper word timestamps inside [t0, t1]."""
    import difflib
    norm = lambda s: re.sub(r"[^a-z0-9']+", "", s.lower())
    sn = [norm(t) for t in toks]
    hn = [norm(w.word) for w in heard_sub]
    sm = difflib.SequenceMatcher(None, sn, hn)
    out = [None] * len(toks)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                w = heard_sub[j1 + k]
                out[i1 + k] = (round(w.start, 3), round(w.end, 3))
        elif tag == "replace" and (j2 - j1) > 0:
            a = heard_sub[j1].start
            b = heard_sub[j2 - 1].end
            n = i2 - i1
            for k in range(n):
                out[i1 + k] = (round(a + (b - a) * k / n, 3), round(a + (b - a) * (k + 1) / n, 3))
    # Fill any deleted/unmatched short tokens proportionally between neighboring anchored times
    n = len(toks)
    i = 0
    while i < n:
        if out[i] is not None:
            i += 1
            continue
        j = i
        while j < n and out[j] is None:
            j += 1
        a = out[i - 1][1] if i > 0 else t0
        b = out[j][0] if j < n else t1
        if b <= a:
            b = min(t1, a + 0.08 * (j - i))
        for k in range(i, j):
            out[k] = (round(a + (b - a) * (k - i) / (j - i), 3), round(a + (b - a) * (k - i + 1) / (j - i), 3))
        i = j
    return [{"word": t, "start": max(0.0, s), "end": max(s + 0.04, e)} for t, (s, e) in zip(toks, out)]


def align(ep: Path):
    from faster_whisper import WhisperModel
    import soundfile as sf
    st = _story(ep)
    import numpy as np
    vo_path = ep / "audio" / "vo.wav"
    vo_info = sf.info(vo_path)
    vo_dur = float(vo_info.frames) / float(vo_info.samplerate)
    model = WhisperModel("small.en", device="cpu", compute_type="int8")
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(vo_path), "-ac", "1", "-ar",
                          "16000", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    segs, _ = model.transcribe(np.frombuffer(raw, np.float32), word_timestamps=True, language="en")
    heard = [w for s in segs for w in s.words]
    script = st["narration"].split()
    sent_path = ep / "audio" / "vo_sentences.json"
    if len(heard) == len(script):
        words = [{"word": t, "start": round(w.start, 3), "end": round(w.end, 3)} for t, w in zip(script, heard)]
        print(f"[align] exact Whisper match: {len(words)}/{len(script)} words")
    elif sent_path.exists():
        sents = json.loads(sent_path.read_text(encoding="utf-8"))
        words = []
        for s in sents:
            toks = s["text"].split()
            t0, t1 = float(s["start"]), float(s["end"])
            sub = [w for w in heard if w.end >= t0 - 0.12 and w.start <= t1 + 0.12]
            words.extend(_align_sentence(toks, sub, t0, t1))
        print(f"[align] sentence-guided Whisper match: {len(words)}/{len(script)} words (raw heard={len(heard)})")
    else:
        words = _align_sentence(script, heard, 0.0, vo_dur)
        print(f"[align] whole-script Whisper match: {len(words)}/{len(script)} words (raw heard={len(heard)})")
    prev_s = -0.02
    for w in words:
        s_t = max(prev_s + 0.01, round(float(w["start"]), 3))
        e_t = max(s_t + 0.04, round(float(w["end"]), 3))
        w["start"], w["end"] = round(s_t, 3), round(e_t, 3)
        prev_s = w["start"]
    (ep / "audio" / "words.json").write_text(json.dumps({"words": words}, indent=1), encoding="utf-8")
    print("[align]", len(words), "words, last end", words[-1]["end"])


# ----------------------------------------------------------------------------- beds + mix
def rain_bed(sec, seed=3):
    """Procedural rain: brown/pink noise body + sparse bright droplet ticks (no rain sample in the library)."""
    import numpy as np
    rng = np.random.default_rng(seed)
    n = int(sec * SR)
    white = rng.standard_normal(n).astype(np.float32)
    b = np.cumsum(white) * 0.02
    b -= np.convolve(b, np.ones(2048) / 2048, mode="same")
    hiss = np.diff(np.concatenate([[0], white])) * 0.12
    ticks = np.zeros(n, np.float32)
    idx = rng.integers(0, n - 1200, int(sec * 55))
    # soft droplets: slower attack/decay + low-passed (benchmark onset rate 26-34/min; sharp ticks read as clicks)
    t = np.arange(1200)
    env = (1 - np.exp(-t / 30)) * np.exp(-t / 180)
    env = (env / env.max()).astype(np.float32)
    for i in idx:
        ticks[i:i + 1200] += env * rng.uniform(0.03, 0.12) * rng.choice([-1, 1])
    ticks = np.convolve(ticks, np.ones(24) / 24, mode="same").astype(np.float32)
    bed = b * 0.5 + hiss * 0.7 + ticks * 0.8
    bed /= np.max(np.abs(bed)) + 1e-9
    return np.stack([bed, np.roll(bed, 701)], 1) * 0.5


def _load(path, sec=None):
    import numpy as np
    import soundfile as sf
    tmp = Path(str(path) + ".48k.wav")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(path), "-ac", "2", "-ar", str(SR), str(tmp)],
                   check=True)
    x, _ = sf.read(tmp, dtype="float32")
    tmp.unlink()
    if sec is not None:
        n = int(sec * SR)
        if len(x) < n:
            x = np.concatenate([x] * (n // len(x) + 1))
        x = x[:n]
    return x


def footstep(seed=0):
    """Procedural wet footstep: pitched thump + lowpassed noise + 86 ms slap (v3 recipe)."""
    import numpy as np
    rng = np.random.default_rng(seed)
    t = np.arange(int(0.22 * SR)) / SR
    thump = 0.6 * np.sin(2 * np.pi * (115 - 110 * t) * t)
    noise = np.convolve(rng.standard_normal(len(t)), np.ones(24) / 24, mode="same") * 2.2
    x = (thump + noise) * np.exp(-29 * t)
    i = int(0.086 * SR)
    x[i:] += 0.35 * noise[: len(x) - i] * np.exp(-60 * t[: len(x) - i])
    return (x / (np.max(np.abs(x)) + 1e-9)).astype(np.float32)


def pan(x, p):
    """Constant-power pan, p in [-1, 1]."""
    import numpy as np
    mono = x if x.ndim == 1 else x.mean(axis=1)
    return np.stack([mono * np.sqrt((1 - p) / 2), mono * np.sqrt((1 + p) / 2)], 1)


def duck_env(vo, n, thr=0.017, ratio=6.0, atk=0.012, rel=0.34):
    """Gain envelope that pulls music down while narration is present (sidechain-style)."""
    import numpy as np
    mono = np.abs(vo if vo.ndim == 1 else vo.mean(axis=1))
    mono = np.pad(mono, (0, max(0, n - len(mono))))[:n]
    hop = 240
    rms = np.sqrt(np.convolve(mono[::1] ** 2, np.ones(hop) / hop, mode="same"))
    over = np.maximum(rms / thr, 1.0)
    target = 1.0 / over ** (1 - 1 / ratio)
    g = np.empty(n, np.float32)
    a, r = np.exp(-1 / (atk * SR)), np.exp(-1 / (rel * SR))
    cur = 1.0
    for i in range(0, n, hop):                       # block-rate smoothing (fast enough in numpy loop)
        tg = target[i]
        k = a if tg < cur else r
        cur = tg + (cur - tg) * k ** hop
        g[i:i + hop] = cur
    return g


def _db(x):
    return 10 ** (x / 20)


def build_bgm_track(audio_cfg: dict, words: list, n: int, dur: float, loader=None, sr: int = SR):
    """Build combined stereo BGM track from bgm_segments (with equal-power crossfades) or legacy single bgm."""
    import numpy as np
    load_fn = loader or _load
    segs = audio_cfg.get("bgm_segments")
    if segs:
        bg = np.zeros((n, 2), np.float32)
        boundaries = []
        for k in range(len(segs) - 1):
            nxt = segs[k + 1]
            b_idx = int(round(words[int(nxt["from_word"])]["start"] * sr))
            cf_len = max(2, int(round(float(nxt.get("crossfade_sec", 1.2)) * sr)))
            s0 = max(0, min(n, b_idx - cf_len // 2))
            s1 = max(s0, min(n, s0 + cf_len))
            boundaries.append((s0, s1))
        for k, seg in enumerate(segs):
            i0 = 0 if k == 0 else boundaries[k - 1][0]
            i1 = n if k == len(segs) - 1 else boundaries[k][1]
            seg_len = i1 - i0
            if seg_len <= 0:
                continue
            track = load_fn(_asset_path("bgm", seg["file"]), seg_len / float(sr))[:seg_len]
            if len(track) < seg_len:
                track = np.concatenate([track] * (seg_len // max(1, len(track)) + 1))[:seg_len]
            track = track * _db(float(seg.get("db", audio_cfg.get("bgm_db", -20))))
            if k > 0:
                in_len = min(seg_len, boundaries[k - 1][1] - boundaries[k - 1][0])
                if in_len > 0:
                    t = np.linspace(0.0, np.pi * 0.5, in_len, dtype=np.float32)[:, None]
                    track[:in_len] *= np.sin(t)
            if k < len(segs) - 1:
                out_len = min(seg_len, boundaries[k][1] - boundaries[k][0])
                if out_len > 0:
                    t = np.linspace(0.0, np.pi * 0.5, out_len, dtype=np.float32)[:, None]
                    track[seg_len - out_len:] *= np.cos(t)
            bg[i0:i1] += track
        return bg
    if audio_cfg.get("bgm"):
        return load_fn(_asset_path("bgm", audio_cfg["bgm"]), dur) * _db(audio_cfg.get("bgm_db", -21))
    return None


def mix(ep: Path):
    import numpy as np
    import soundfile as sf
    st = _story(ep)
    a = st["audio"]
    words = json.loads((ep / "audio" / "words.json").read_text())["words"]
    dur = words[-1]["end"] + float(st.get("tail_sec", 0.6))
    n = int(dur * SR)
    vo_ = _load(ep / "audio" / "vo.wav")[:n]
    out = np.zeros((n, 2), np.float32)
    out[:len(vo_)] += vo_
    has_rain = bool(st["set"].get("rain")) or any(ke.get("rain") for ke in st["set"].get("kit_envs", {}).values())
    if has_rain:
        rb = a.get("rain_db", -24)
        rain_l = pan(rain_bed(dur, seed=3), -0.22) * _db(rb + 2)          # two decorrelated beds, wide stereo
        rain_r = pan(rain_bed(dur, seed=4), 0.54) * _db(rb - 2)
        rain_track = rain_l + rain_r
        if "rain_from_word" in a:
            ri = int(words[int(a["rain_from_word"])]["start"] * SR)
            renv = np.zeros(n, np.float32)
            fade = int(0.8 * SR)
            renv[ri:min(n, ri + fade)] = np.linspace(0, 1, min(fade, max(0, n - ri)))
            renv[min(n, ri + fade):] = 1.0
            rain_track *= renv[:, None]
        out += rain_track
    man = ep / "build" / "manifest.json"
    if man.exists():                                                     # footfall foley locked to foreground cast walks
        M = json.loads(man.read_text())
        story_shots = {s["id"]: s for s in st.get("shots", [])}
        shot_ranges = [(s["f0"], s["f1"], story_shots.get(s["id"], {})) for s in M.get("shots", [])]
        for k, (actor, falls) in enumerate(M.get("footfalls", {}).items()):
            if re.match(r"^x\d", actor):                                 # never mix background crowd footfalls
                continue
            for j, f in enumerate(falls):
                in_fg = any(f0 <= f <= f1 and (actor in (sp.get("subject"), sp.get("subject2"))
                                               or actor in sp.get("actors", {}))
                            for f0, f1, sp in shot_ranges)
                if not in_fg:
                    continue
                x = pan(footstep(j + 7 * k), 0.3 if k % 2 else -0.3) * _db(a.get("footstep_db", -17))
                i = int(f / M["fps"] * SR)
                m = min(len(x), n - i)
                if m > 0:
                    out[i:i + m] += x[:m]
    bg = build_bgm_track(a, words, n, dur)
    if bg is not None:
        env = np.ones(n, np.float32)
        for d in a.get("bgm_drops", []):
            # twist accent = PARTIAL duck (10-14 dB, default 12): none of the 42 benchmark Shorts fully silence music
            depth = _db(-abs(float(d.get("db", 12.0))))
            t0 = words[d["word"]]["start"]
            i0, i1 = int(t0 * SR), int((t0 + d.get("sec", 3.0)) * SR)
            fade, rel = int(0.08 * SR), int(0.6 * SR)
            env[max(0, i0 - fade):i0] *= np.linspace(1, depth, min(fade, i0))
            env[i0:i1] *= depth
            seg = env[i1:i1 + rel]
            env[i1:i1 + rel] = seg * np.linspace(depth, 1, len(seg))
        if a.get("duck", True):
            env *= duck_env(vo_, n)
        out += bg * env[:, None]
    for s in a.get("sfx", []):
        x = _load(_asset_path("sfx", s["file"])) * _db(s.get("db", -8))
        i = int(words[s["word"]]["start"] * SR + s.get("offset", 0) * SR)
        m = min(len(x), n - i)
        if m > 0:
            out[i:i + m] += x[:m]
    pre = ep / "audio" / "mix_pre.wav"
    sf.write(pre, out, SR, subtype="FLOAT")
    master = ep / "audio" / "master.wav"
    gain = TARGET_LUFS - measure(pre)["I"]
    for _ in range(5):
        limit = _db(CEIL_DBTP - 1.6)          # AAC re-encode overshoots up to ~1.3 dB on punchy SFX: keep MP4 <= -1.0 dBTP
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(pre), "-af",
                        f"volume={gain:.3f}dB,aresample=192000,alimiter=limit={limit:.4f}:level=false:attack=2:release=60,"
                        f"aresample={SR}", "-c:a", "pcm_s24le", str(master)], check=True)
        m = measure(master)
        if abs(m["I"] - TARGET_LUFS) <= 0.1 and m["TP"] <= CEIL_DBTP - 1.0:
            break
        gain += TARGET_LUFS - m["I"]
    print("[master]", m)
    (ep / "audio" / "loudness.json").write_text(json.dumps(m), encoding="utf-8")
    return m


def measure(path) -> dict:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128=peak=true", "-f",
                        "null", "-"], capture_output=True, text=True)
    s = r.stderr[r.stderr.rfind("Summary:"):]
    i = float(re.search(r"I:\s+(-?[\d.]+) LUFS", s).group(1))
    tp = float(re.search(r"Peak:\s+(-?[\d.inf]+) dBFS", s).group(1))
    return {"I": i, "TP": tp}


# ----------------------------------------------------------------------------- captions
def captions(ep: Path):
    """One word on screen at a time, Montserrat Bold, white with black outline; emphasis words in yellow."""
    st = _story(ep)
    words = json.loads((ep / "audio" / "words.json").read_text())["words"]
    emph = {int(i) for i in st.get("caption_emphasis", [])}
    head = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: W,Montserrat,92,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,7,3,2,60,60,560,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    def fmt_cs(cs):
        return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"

    lines = []
    total_cs = max(1, int(round((words[-1]["end"] + float(st.get("tail_sec", 0.6))) * 100)))
    starts_cs = []
    for i, w in enumerate(words):
        cs = 0 if i == 0 else int(round(w["start"] * 100))
        if starts_cs and cs <= starts_cs[-1]:
            cs = starts_cs[-1] + 1
        starts_cs.append(cs)
    for i, w in enumerate(words):
        # always on screen, strictly non-overlapping (word i ends at exact start of word i+1)
        s_cs = starts_cs[i]
        e_cs = starts_cs[i + 1] if i + 1 < len(words) else max(total_cs, s_cs + 12)
        txt = w["word"].upper()
        col = r"{\c&H00D7FF&}" if i in emph else ""
        lines.append(f"Dialogue: 0,{fmt_cs(s_cs)},{fmt_cs(e_cs)},W,,0,0,0,,"
                     r"{\fad(0,0)\t(0,80,\fscx108\fscy108)\t(80,160,\fscx100\fscy100)}" + col + txt)
    (ep / "audio" / "captions.ass").write_text(head + "\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    cmd, ep = sys.argv[1], Path(sys.argv[2]).resolve()
    if cmd == "align":
        align(ep)
    if cmd in ("vo", "all"):
        vo(ep)
    if cmd in ("mix", "all"):
        mix(ep)
    if cmd in ("captions", "all"):
        captions(ep)
