"""Style measurement for one Short (analysis only; outputs numbers + reference stills for private study).

  venvs/audio_cpu/Scripts/python.exe V12V2/research/measure.py <video.mp4> <out_dir> [--no-whisper]

Writes <out_dir>/metrics.json, transcript.json, frames/s<NN>_<START|MID|END>.jpg, sheet.jpg
  cuts      : frame-difference + histogram cut detector on a 180x320 stream (Intel QSV decode when available)
  camera    : Farneback optical flow per shot -> static / pan / tilt / push / pull / handheld, shake peaks
  color     : per-shot Lab stats (MID frame): L mean, contrast (p95-p5), chroma, warm/cool b*, vignette, clipping
  captions  : bright-outlined-text band detector -> caption centre y, height, presence, change rate
  audio     : EBU R128 I / LRA / TP, RMS dips (music drops / silences), onset rate (SFX density)
  speech    : faster-whisper (CUDA) word timestamps -> transcript, WPM, sentence lengths
The same script is run on our own V12V2 renders for the gap report.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

SW, SH = 180, 320


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,r_frame_rate,nb_frames:format=duration", "-of", "json", str(path)],
                       capture_output=True, text=True)
    j = json.loads(r.stdout)
    s = j["streams"][0]
    num, den = map(int, s["r_frame_rate"].split("/"))
    return {"w": s["width"], "h": s["height"], "fps": num / den, "duration": float(j["format"]["duration"])}


def frames_small(path):
    """Yield small BGR frames. Tries Intel QSV decode, falls back to software."""
    for hw in (["-hwaccel", "qsv"], []):
        cmd = ["ffmpeg", "-v", "error", *hw, "-i", str(path), "-vf", f"scale={SW}:{SH}", "-f", "rawvideo",
               "-pix_fmt", "bgr24", "-"]
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        n = 0
        while True:
            buf = p.stdout.read(SW * SH * 3)
            if len(buf) < SW * SH * 3:
                break
            n += 1
            yield np.frombuffer(buf, np.uint8).reshape(SH, SW, 3)
        p.wait()
        if n:
            return


def detect_cuts(frames, fps):
    diffs, hists, prev, prevh = [], [], None, None
    for f in frames:
        g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
        h = cv2.calcHist([cv2.cvtColor(f, cv2.COLOR_BGR2HSV)], [0, 1], None, [16, 8], [0, 180, 0, 256])
        cv2.normalize(h, h)
        if prev is None:
            diffs.append(0.0)
            hists.append(0.0)
        else:
            diffs.append(float(np.abs(g.astype(np.int16) - prev).mean()))
            hists.append(float(cv2.compareHist(prevh, h, cv2.HISTCMP_BHATTACHARYYA)))
        prev, prevh = g.astype(np.int16), h
    d, hb = np.array(diffs), np.array(hists)
    med = np.median(d) + 1e-6
    score = d / (med * 6) + hb / 0.35
    cuts = [0]
    for i in range(1, len(d)):
        local = np.median(d[max(0, i - 15):i + 15]) + 1e-6
        if (d[i] > max(18, 4.5 * local) or hb[i] > 0.42) and score[i] > 1.4 and i - cuts[-1] >= int(0.25 * fps):
            cuts.append(i)
    return cuts, len(d)


def classify_motion(gray_seq):
    """Global flow per frame pair -> (mean translation px/frame, zoom rate, jitter)."""
    if len(gray_seq) < 3:
        return {"kind": "static", "tx": 0, "ty": 0, "zoom": 0, "jitter": 0}
    ys, xs = np.mgrid[0:SH, 0:SW]
    rx, ry = xs - SW / 2, ys - SH / 2
    rr = np.sqrt(rx ** 2 + ry ** 2) + 1e-6
    T, Z = [], []
    for a, b in zip(gray_seq, gray_seq[1:]):
        fl = cv2.calcOpticalFlowFarneback(a, b, None, 0.5, 3, 15, 3, 5, 1.2, 0)
        T.append((np.median(fl[..., 0]), np.median(fl[..., 1])))
        Z.append(float(np.median((fl[..., 0] * rx + fl[..., 1] * ry) / rr / rr * 100)))
    T = np.array(T)
    tx, ty, zoom = float(T[:, 0].mean()), float(T[:, 1].mean()), float(np.mean(Z))
    k = min(5, len(T))                                   # short shots have < 5 flow samples
    jitter = float(np.std(T[:, 0] - np.convolve(T[:, 0], np.ones(k) / k, "same")) +
                   np.std(T[:, 1] - np.convolve(T[:, 1], np.ones(k) / k, "same")))
    if abs(zoom) > 0.12:
        kind = "push" if zoom > 0 else "pull"
    elif abs(tx) > 0.35 or abs(ty) > 0.35:
        kind = "pan" if abs(tx) >= abs(ty) else "tilt"
    elif jitter > 0.25:
        kind = "handheld"
    else:
        kind = "static"
    shake = float(np.max(np.abs(np.diff(T, axis=0)))) if len(T) > 2 else 0.0
    return {"kind": kind, "tx": round(tx, 3), "ty": round(ty, 3), "zoom": round(zoom, 4), "jitter": round(jitter, 3),
            "shake_peak": round(shake, 2)}


def color_stats(bgr):
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    L = lab[..., 0] * 100 / 255
    a, b = lab[..., 1] - 128, lab[..., 2] - 128
    h, w = L.shape
    cy, cx = h // 2, w // 2
    centre = L[cy - h // 6:cy + h // 6, cx - w // 6:cx + w // 6].mean()
    corners = np.mean([L[:h // 8, :w // 6].mean(), L[:h // 8, -w // 6:].mean(), L[-h // 8:, :w // 6].mean(),
                       L[-h // 8:, -w // 6:].mean()])
    chroma = np.sqrt(a ** 2 + b ** 2)
    return {"L_mean": round(float(L.mean()), 1), "L_contrast": round(float(np.percentile(L, 95) - np.percentile(L, 5)), 1),
            "chroma": round(float(chroma.mean()), 1), "b_mean": round(float(b.mean()), 2),
            "warm_frac": round(float((b > 12).mean()), 3), "cool_frac": round(float((b < -6).mean()), 3),
            "vignette": round(float(corners / (centre + 1e-6)), 3),
            "clip_hi": round(float((L > 98).mean()), 4), "clip_lo": round(float((L < 2).mean()), 4)}


def caption_band(bgr):
    """Rows holding bright text with dark outline (white/yellow caption style). Returns (y_centre, height) in
    frame fractions or None."""
    g = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    bright = bgr.max(axis=2) > 215          # white OR coloured (yellow/red) caption fill
    dark = cv2.dilate((g < 50).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    edge = bright & cv2.dilate(dark.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    rows = edge[:, int(0.1 * g.shape[1]):int(0.9 * g.shape[1])].mean(axis=1)
    if rows.max() < 0.02:
        return None
    on = rows > max(0.015, rows.max() * 0.3)
    idx = np.where(on)[0]
    # largest contiguous block
    blocks = np.split(idx, np.where(np.diff(idx) > 3)[0] + 1)
    blk = max(blocks, key=lambda b: rows[b].sum())
    return (float(blk.mean() / g.shape[0]), float((blk[-1] - blk[0] + 1) / g.shape[0]))


def has_audio(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=index", "-of", "csv=p=0",
                        str(path)], capture_output=True, text=True)
    return bool(r.stdout.strip())


def audio_stats(path):
    if not has_audio(path):
        return {"lufs": None, "lra": None, "true_peak": None, "drops": [], "onsets_per_min": 0, "duration": 0.0}, np.zeros(0, np.float32)
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null",
                        "-"], capture_output=True, text=True)
    s = r.stderr[r.stderr.rfind("Summary:"):]
    g = lambda pat: float(re.search(pat, s).group(1)) if re.search(pat, s) else None  # noqa: E731
    out = {"lufs": g(r"I:\s+(-?[\d.]+) LUFS"), "lra": g(r"LRA:\s+(-?[\d.]+) LU"),
           "true_peak": g(r"Peak:\s+(-?[\d.inf]+) dBFS")}
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                         capture_output=True).stdout
    x = np.frombuffer(raw, np.float32)
    hop = 800                                                     # 50 ms
    n = len(x) // hop
    rms = 20 * np.log10(np.sqrt((x[:n * hop].reshape(n, hop) ** 2).mean(1)) + 1e-7)
    med = np.median(rms)
    low = rms < med - 14
    drops, i = [], 0
    while i < n:
        if low[i]:
            j = i
            while j < n and low[j]:
                j += 1
            if (j - i) * 0.05 >= 0.35:
                drops.append([round(i * 0.05, 2), round(j * 0.05, 2)])
            i = j
        else:
            i += 1
    # spectral-flux onsets (SFX / hit density)
    win = 1024
    frames = np.lib.stride_tricks.sliding_window_view(x, win)[::512] * np.hanning(win)
    mag = np.abs(np.fft.rfft(frames, axis=1))
    flux = np.maximum(mag[1:] - mag[:-1], 0).sum(1)
    thr = np.median(flux) + 3 * np.std(flux)
    peaks = [k for k in range(1, len(flux) - 1) if flux[k] > thr and flux[k] >= flux[k - 1] and flux[k] >= flux[k + 1]]
    dur = len(x) / 16000
    out.update({"drops": drops, "onsets_per_min": round(len(peaks) / dur * 60, 1), "duration": round(dur, 2)})
    return out, x


_MODEL = None


def transcribe(x):
    """faster-whisper on the RTX (cuBLAS/cuDNN DLLs borrowed from the qwen3_tts venv's torch); CPU fallback."""
    global _MODEL
    if len(x) < 1600:
        return [], []
    import os
    torch_lib = Path(__file__).resolve().parents[2] / "venvs" / "qwen3_tts" / "Lib" / "site-packages" / "torch" / "lib"
    if torch_lib.exists() and hasattr(os, "add_dll_directory"):
        os.add_dll_directory(str(torch_lib))
        os.environ["PATH"] = str(torch_lib) + os.pathsep + os.environ["PATH"]
    from faster_whisper import WhisperModel
    for dev, ct in (("cuda", "float16"), ("cpu", "int8")):
        try:
            if _MODEL is None:
                _MODEL = WhisperModel("small.en", device=dev, compute_type=ct)
            segs, _ = _MODEL.transcribe(x, word_timestamps=True, language="en", vad_filter=True)
            segs = list(segs)
            break
        except RuntimeError:
            _MODEL = None
    print("[whisper]", dev)
    words = [{"w": w.word.strip(), "s": round(w.start, 2), "e": round(w.end, 2)} for s in segs for w in s.words]
    sents = [s.text.strip() for s in segs]
    return words, sents


def grab(path, t, out):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{max(0, t):.3f}", "-i", str(path), "-frames:v", "1",
                    "-vf", "scale=-2:960", "-q:v", "3", str(out)], check=False)


def measure(path: Path, out: Path, whisper=True):
    out.mkdir(parents=True, exist_ok=True)
    (out / "frames").mkdir(exist_ok=True)
    info = probe(path)
    fps = info["fps"]
    small = list(frames_small(path))
    cuts, n = detect_cuts(small, fps)
    bounds = cuts + [n]
    shots = []
    cap_rows = []
    for k in range(len(cuts)):
        a, b = bounds[k], bounds[k + 1] - 1
        seq = [cv2.cvtColor(small[i], cv2.COLOR_BGR2GRAY) for i in range(a, b + 1, 2)]
        mid = (a + b) // 2
        sh = {"i": k + 1, "f0": a, "f1": b, "t0": round(a / fps, 3), "dur": round((b - a + 1) / fps, 3),
              "motion": classify_motion(seq), "color": color_stats(small[mid])}
        shots.append(sh)
        for tag, f in (("START", a + 1), ("MID", mid), ("END", max(a, b - 1))):
            grab(path, f / fps, out / "frames" / f"s{k + 1:02d}_{tag}.jpg")
    for i in range(0, n, 5):
        cb = caption_band(small[i])
        cap_rows.append(cb)
    present = [c for c in cap_rows if c]
    caps = {"presence": round(len(present) / max(1, len(cap_rows)), 3)}
    if present:
        caps.update({"y_centre_median": round(float(np.median([c[0] for c in present])), 3),
                     "height_median": round(float(np.median([c[1] for c in present])), 4)})
    aud, x = audio_stats(path)
    words, sents = transcribe(x) if whisper else ([], [])
    speech_span = (words[-1]["e"] - words[0]["s"]) if words else 0
    wpm = round(len(words) / speech_span * 60, 1) if speech_span > 1 else None
    durs = np.array([s["dur"] for s in shots])
    kinds = {}
    for s in shots:
        kinds[s["motion"]["kind"]] = kinds.get(s["motion"]["kind"], 0) + 1
    m = {"video": path.name, **info, "n_shots": len(shots), "cuts_per_min": round(len(shots) / info["duration"] * 60, 1),
         "shot_dur_median": round(float(np.median(durs)), 2), "shot_dur_p10": round(float(np.percentile(durs, 10)), 2),
         "shot_dur_p90": round(float(np.percentile(durs, 90)), 2), "motion_mix": kinds,
         "first_cut_s": shots[1]["t0"] if len(shots) > 1 else None,
         "color_mean": {k: round(float(np.mean([s["color"][k] for s in shots])), 3) for k in shots[0]["color"]},
         "captions": caps, "audio": aud, "speech": {"words": len(words), "wpm": wpm,
                                                    "first_word_s": words[0]["s"] if words else None,
                                                    "sentence_words_median": float(np.median([len(s.split()) for s in sents])) if sents else None},
         "shots": shots}
    (out / "metrics.json").write_text(json.dumps(m, indent=1), encoding="utf-8")
    (out / "transcript.json").write_text(json.dumps({"words": words, "sentences": sents}, indent=1), encoding="utf-8")
    contact_sheet(out, shots)
    return m


def contact_sheet(out, shots):
    from PIL import Image, ImageDraw
    w, h = 180, 320
    rows = []
    for s in shots:
        ims = []
        for tag in ("START", "MID", "END"):
            p = out / "frames" / f"s{s['i']:02d}_{tag}.jpg"
            ims.append(Image.open(p).convert("RGB").resize((w, h)) if p.exists() else Image.new("RGB", (w, h)))
        rows.append(ims)
    per = 2                                                        # 2 shots (6 cells) per sheet row
    R = (len(rows) + per - 1) // per
    S = Image.new("RGB", (w * 3 * per, h * R), (0, 0, 0))
    d = ImageDraw.Draw(S)
    for k, ims in enumerate(rows):
        x0, y0 = (k % per) * w * 3, (k // per) * h
        for j, im in enumerate(ims):
            S.paste(im, (x0 + j * w, y0))
        s = shots[k]
        d.rectangle([x0, y0, x0 + 150, y0 + 16], fill=(0, 0, 0))
        d.text((x0 + 3, y0 + 2), f"S{s['i']} t{s['t0']:.1f} {s['dur']:.1f}s {s['motion']['kind']}", fill=(255, 255, 0))
    S.save(out / "sheet.jpg", quality=85)


if __name__ == "__main__":
    m = measure(Path(sys.argv[1]), Path(sys.argv[2]), whisper="--no-whisper" not in sys.argv)
    print(json.dumps({k: m[k] for k in ("video", "n_shots", "cuts_per_min", "shot_dur_median", "motion_mix", "captions")}))
    print("audio", m["audio"]["lufs"], m["audio"]["true_peak"], "wpm", m["speech"]["wpm"])
