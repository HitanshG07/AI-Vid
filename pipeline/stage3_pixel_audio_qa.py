"""Stage 3 - pixel + audio QA on the finished video (venvs/audio_cpu). Fails closed; no bypass flags.
    python pipeline/stage3_pixel_audio_qa.py stories/<dir>         -> <dir>/qa/stage3.json (+ exit 1 on any fail)
    python pipeline/stage3_pixel_audio_qa.py --fixtures            -> builds + runs the 4 synthetic fail fixtures

Inputs: <dir>/output/final.mp4, <dir>/output/thumbnail.jpg, <dir>/compiled.json, <dir>/qa/stage2_rois.json
(per shot: face / mouth / eyeL / eyeR boxes [u0,v0,u1,v1] in NDC of the lead, indoor flag, speaking flag),
<dir>/output/voice_stem.wav + bgm_stem.wav (isolated buses from finish_video).
V10.1: bilateral eye pair (both eye boxes show a dark pupil), motion + lip-sync on EVERY speaking shot against the
isolated voice stem, per-shot luminance stability (max-min mean Y <= 18), cut-frame ghost (blend alpha < 0.10),
voice-to-BGM separation >= 14 dB, voice stem silence <= 0.35 s.
"""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "audio"))
T = {  # thresholds (blueprint V10)
    # face_canny: owner-approved 2026-12-13, 2.5 -> 1.5 for flat 1080p cartoon faces
    "blackhat_p98": 28, "nonskin": (3.0, 65.0), "face_canny": 1.5, "bloom_low70": 6.0, "bloom_indoor": 8.0,
    "bloom_outdoor": 18.0, "face_meanY": 235, "entropy": 4.2, "wall_canny": 1.5, "empty_cells": 6,
    "mad": (0.35, 3.8), "mouth_r": 0.25, "silent_p95": 2.5, "lufs": (-15.0, -13.0), "tp": -1.0, "lra": 9.0,
    "silence": 0.35, "wer": 0.10, "av": 0.15,
    # V10.1 loophole closers
    "eye_dark": 0.02, "lum_range": 18.0, "ghost_alpha": 0.10, "vo_bgm_db": 14.0, "vo_silence": 0.35,
}


# ---------------------------------------------------------------- video io
ANALYSIS = (540, 960)      # all pixel metrics run at this fixed resolution (thresholds calibrated here)


def read_frames(mp4, frames, size=ANALYSIS):
    cap = cv2.VideoCapture(str(mp4))
    out = {}
    for f in sorted(set(frames)):
        cap.set(cv2.CAP_PROP_POS_FRAMES, f)
        ok, im = cap.read()
        if ok:
            out[f] = im if size is None else cv2.resize(im, size)
    cap.release()
    return out


def crop(im, box):
    h, w = im.shape[:2]
    u0, v0, u1, v1 = box
    return im[int(v0 * h):int(v1 * h), int(u0 * w):int(u1 * w)]


def shrink(box, m=0.12):
    u0, v0, u1, v1 = box
    du, dv = (u1 - u0) * m, (v1 - v0) * m
    return [u0 + du, v0 + dv, u1 - du, v1 - dv]


# ---------------------------------------------------------------- pixel metrics
def face_metrics(face_bgr):
    g = cv2.cvtColor(face_bgr, cv2.COLOR_BGR2GRAY)
    bh = cv2.morphologyEx(g, cv2.MORPH_BLACKHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)))
    lab = cv2.cvtColor(face_bgr, cv2.COLOR_BGR2LAB).reshape(-1, 3).astype(np.float32)
    med = np.median(lab, axis=0)                               # skin = the face's dominant colour
    nonskin = float((np.linalg.norm(lab - med, axis=1) > 18).mean() * 100)
    canny = float((cv2.Canny(g, 60, 160) > 0).mean() * 100)
    return {"blackhat_p98": float(np.percentile(bh, 98)), "nonskin_pct": nonskin, "canny_pct": canny,
            "mean_Y": float(g.mean())}


def bloom_metrics(im):
    y = cv2.cvtColor(im, cv2.COLOR_BGR2YUV)[..., 0]
    h = y.shape[0]
    return {"low70_pct": float((y[int(h * 0.3):] >= 250).mean() * 100), "global_pct": float((y >= 250).mean() * 100)}


def wall_metrics(im, face=None):
    """Background emptiness; the face box is masked out (owner-approved 2026-12-13: measure the background only)."""
    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    keep = np.ones(g.shape, bool)
    if face:
        h0, w0 = g.shape
        keep[int(face[1] * h0):int(face[3] * h0), int(face[0] * w0):int(face[2] * w0)] = False
    hist = np.bincount(g[keep], minlength=256) / max(1, keep.sum())
    ent = float(-(hist[hist > 0] * np.log2(hist[hist > 0])).sum())
    edges_full = cv2.Canny(g, 60, 160) > 0
    edges = edges_full & keep
    h, w = g.shape
    empty = 0
    for r in range(4):
        for c in range(3):
            cell = edges[r * h // 4:(r + 1) * h // 4, c * w // 3:(c + 1) * w // 3]
            if cell.mean() < 0.002:
                empty += 1
    bottom = cv2.cvtColor(im[int(h * 0.85):], cv2.COLOR_BGR2HSV)
    sky_void = float(((bottom[..., 0] > 90) & (bottom[..., 0] < 130) & (bottom[..., 1] > 40) & (bottom[..., 2] > 150)).mean())
    return {"entropy": ent, "canny_pct": float(edges.sum() / max(1, keep.sum()) * 100), "empty_cells": empty,
            "bottom_sky_frac": sky_void}


def mad_series(frames, mask_bottom=0.22):
    """Mean abs diff between consecutive frames (subtitle band masked) in 0-255 levels."""
    out = []
    for a, b in zip(frames, frames[1:]):
        h = a.shape[0]
        ga = cv2.cvtColor(a[:int(h * (1 - mask_bottom))], cv2.COLOR_BGR2GRAY).astype(np.float32)
        gb = cv2.cvtColor(b[:int(h * (1 - mask_bottom))], cv2.COLOR_BGR2GRAY).astype(np.float32)
        out.append(float(np.abs(ga - gb).mean()))
    return out


def mouth_activity(frames, face_box, mouth_box):
    """Head-stabilised mouth ROI change per frame: register the face crop to the first one, then 32x16 mouth diff."""
    ref, prev, acts = None, None, []
    for im in frames:
        face = cv2.cvtColor(crop(im, face_box), cv2.COLOR_BGR2GRAY).astype(np.float32)
        if ref is None:
            ref = face
        else:
            face = cv2.resize(face, (ref.shape[1], ref.shape[0]))
            (dx, dy), _ = cv2.phaseCorrelate(ref, face)
            face = cv2.warpAffine(face, np.float32([[1, 0, -dx], [0, 1, -dy]]), (face.shape[1], face.shape[0]))
        fh, fw = face.shape
        fu0, fv0, fu1, fv1 = face_box
        mu0, mv0, mu1, mv1 = mouth_box
        rel = [(mu0 - fu0) / (fu1 - fu0), (mv0 - fv0) / (fv1 - fv0), (mu1 - fu0) / (fu1 - fu0), (mv1 - fv0) / (fv1 - fv0)]
        m = face[int(rel[1] * fh):int(rel[3] * fh), int(rel[0] * fw):int(rel[2] * fw)]
        m = cv2.resize(m, (32, 16)) if m.size else np.zeros((16, 32), np.float32)
        acts.append(0.0 if prev is None else float(np.abs(m - prev).mean()))
        prev = m
    return np.array(acts)


MOUTH_LAG = 4      # frames; 4/30 s = 0.133 s, inside the 0.15 s A/V sync tolerance


def mouth_openness(frames, mouth_box, dark=60):
    """Open mouth = dark cavity: fraction of dark pixels in the mouth ROI per frame."""
    return np.array([(cv2.cvtColor(crop(f, mouth_box), cv2.COLOR_BGR2GRAY) < dark).mean() if crop(f, mouth_box).size else 0.0
                     for f in frames])


def best_lag_corr(a, b, max_lag):
    best = -1.0
    for lag in range(-max_lag, max_lag + 1):
        x, y = (a[lag:], b[:len(b) - lag]) if lag >= 0 else (a[:lag], b[-lag:])
        if len(x) > 8 and x.std() > 1e-9 and y.std() > 1e-9:
            best = max(best, float(np.corrcoef(x, y)[0, 1]))
    return best if best > -1 else 0.0


def audio_envelope(wav_or_mp4, fps, n, start_f=0):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(wav_or_mp4), "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32)
    hop = 16000 // fps
    env = np.array([np.sqrt(np.mean(x[i * hop:(i + 1) * hop] ** 2)) if (i + 1) * hop <= len(x) else 0.0
                    for i in range(start_f, start_f + n)])
    return env


# ---------------------------------------------------------------- audio metrics
def ebur128(path):
    r = subprocess.run(["ffmpeg", "-nostats", "-i", str(path), "-map", "0:a", "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True)
    s = r.stderr[r.stderr.rfind("Summary:"):]
    get = lambda pat: float(re.search(pat, s, re.S).group(1))
    return {"I": get(r"I:\s+(-?[\d.]+) LUFS"), "LRA": get(r"LRA:\s+(-?[\d.]+) LU"),
            "TP": get(r"True peak:\s+Peak:\s+(-?[\d.]+|-inf) dBFS") if "-inf" not in s else -99.0}


def max_silence(path, db=-45):
    r = subprocess.run(["ffmpeg", "-nostats", "-i", str(path), "-map", "0:a", "-af", f"silencedetect=noise={db}dB:d=0.1",
                        "-f", "null", "-"], capture_output=True, text=True)
    d = [float(x) for x in re.findall(r"silence_duration: ([\d.]+)", r.stderr)]
    return max(d) if d else 0.0


def durations(mp4):
    def q(sel):
        o = subprocess.run(["ffprobe", "-v", "error", "-select_streams", sel, "-show_entries", "stream=duration",
                            "-of", "csv=p=0", str(mp4)], capture_output=True, text=True).stdout.strip()
        return float(o) if o and o != "N/A" else None
    return q("v:0"), q("a:0")


# ---------------------------------------------------------------- runner
def ghost_alpha(prev, cut, nxt):
    """Least-squares blend weight of the previous shot inside the cut frame (0 = clean cut, 0.5 = cross-fade)."""
    p, c, n = (cv2.cvtColor(x, cv2.COLOR_BGR2GRAY).astype(np.float32) for x in (prev, cut, nxt))
    d = (p - n).ravel()
    den = float(d @ d)
    return 0.0 if den < 1e-3 * d.size else float(np.clip(((c - n).ravel() @ d) / den, 0, 1))


def check_video(mp4, compiled, rois, thumb=None, script_text=None, checks=("pixel", "audio", "thumb"), stems=None):
    fails, report = [], {"shots": []}
    fps = compiled["fps"]
    voice = Path(stems) / "voice_stem.wav" if stems else None
    if "pixel" in checks:
        for a, b in zip(compiled["shots"], compiled["shots"][1:]):
            fr = read_frames(mp4, [b["start"] - 1, b["start"], b["start"] + 1])
            if len(fr) == 3:
                al = ghost_alpha(fr[b["start"] - 1], fr[b["start"]], fr[b["start"] + 1])
                report.setdefault("ghost", []).append(round(al, 3))
                if al >= T["ghost_alpha"]:
                    fails.append(f"cut {a['index']}->{b['index']}: ghosted cut frame (alpha {al:.2f} >= {T['ghost_alpha']})")
    if "pixel" in checks:
        for s in compiled["shots"]:
            r = rois.get(str(s["index"]), {})
            mid = (s["start"] + s["end"]) // 2
            fr = read_frames(mp4, [mid])
            if mid not in fr:
                fails.append(f"shot {s['index']}: frame {mid} unreadable"); continue
            im = fr[mid]
            row = {"shot": s["index"], "frame": mid}
            b = bloom_metrics(im); row["bloom"] = b
            if b["low70_pct"] > T["bloom_low70"]:
                fails.append(f"shot {s['index']}: bloom lower-70% {b['low70_pct']:.1f}% > {T['bloom_low70']}%")
            cap = T["bloom_indoor"] if r.get("indoor") else T["bloom_outdoor"]
            if b["global_pct"] > cap:
                fails.append(f"shot {s['index']}: highlights {b['global_pct']:.1f}% > {cap}%")
            w = wall_metrics(im, r.get("face")); row["wall"] = w
            if w["entropy"] < T["entropy"] or w["canny_pct"] < T["wall_canny"] or w["empty_cells"] >= T["empty_cells"]:
                fails.append(f"shot {s['index']}: blank wall (entropy {w['entropy']:.2f}, canny {w['canny_pct']:.2f}%, "
                             f"empty {w['empty_cells']}/12)")
            if w["bottom_sky_frac"] > 0.5:
                fails.append(f"shot {s['index']}: sky void in bottom 15%")
            if r.get("face") and s["type"] in ("close_up", "medium", "medium_ots"):
                fm = face_metrics(crop(im, shrink(r["face"]))); row["face"] = fm
                if fm["blackhat_p98"] < T["blackhat_p98"] or not (T["nonskin"][0] <= fm["nonskin_pct"] <= T["nonskin"][1]) \
                        or fm["canny_pct"] < T["face_canny"]:
                    fails.append(f"shot {s['index']}: invisible face (blackhat {fm['blackhat_p98']:.0f}, nonskin "
                                 f"{fm['nonskin_pct']:.1f}%, canny {fm['canny_pct']:.1f}%)")
                if fm["mean_Y"] > T["face_meanY"]:
                    fails.append(f"shot {s['index']}: face blown out (mean Y {fm['mean_Y']:.0f})")
            if r.get("eyeL") and r.get("eyeR") and s["type"] in ("close_up", "medium", "medium_ots"):
                dk = [float((cv2.cvtColor(crop(im, r[k]), cv2.COLOR_BGR2GRAY) < 60).mean()) if crop(im, r[k]).size else 0.0
                      for k in ("eyeL", "eyeR")]
                row["eye_dark"] = dk
                if min(dk) < T["eye_dark"]:
                    fails.append(f"shot {s['index']}: eye pair not both visible (dark {dk[0]:.3f}/{dk[1]:.3f})")
            seq = read_frames(mp4, range(s["start"] + 1, s["end"]))
            frames = [seq[k] for k in sorted(seq)]
            if frames:
                ys = [float(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).mean()) for f in frames]
                row["lum_range"] = max(ys) - min(ys)
                if row["lum_range"] > T["lum_range"]:
                    fails.append(f"shot {s['index']}: luminance flicker (mean Y range {row['lum_range']:.1f} > {T['lum_range']})")
            speaking = bool(s.get("audio")) and s.get("lip_sync_character_id") == r.get("lead")
            if (s["type"] == "close_up" or speaking) and s["frames"] >= 6:
                mads = mad_series(frames)
                med = float(np.median(mads)) if mads else 0
                row["mad_median"] = med
                if not (T["mad"][0] <= med <= T["mad"][1]):
                    fails.append(f"shot {s['index']}: close-up motion MAD {med:.2f} outside {T['mad']}")
                if r.get("face") and r.get("mouth") and len(frames) > 8:
                    act = mouth_activity(frames, r["face"], r["mouth"])
                    if speaking:
                        env = audio_envelope(voice or mp4, fps, len(frames), s["start"] + 1)
                        op = mouth_openness(frames, r["mouth"])
                        rr = best_lag_corr(op, env, MOUTH_LAG)
                        row["mouth_r"] = rr
                        if rr < T["mouth_r"]:
                            fails.append(f"shot {s['index']}: mouth/audio correlation r={rr:.2f} < {T['mouth_r']} (frozen mouth?)")
                    else:
                        p95 = float(np.percentile(act[1:], 95)) if len(act) > 1 else 0.0
                        row["silent_mouth_p95"] = p95
                        if p95 >= T["silent_p95"]:
                            fails.append(f"shot {s['index']}: mouth moving while silent (p95 {p95:.2f})")
            report["shots"].append(row)
    if "audio" in checks:
        lo = ebur128(mp4); report["loudness"] = lo
        if not (T["lufs"][0] <= lo["I"] <= T["lufs"][1]):
            fails.append(f"audio: integrated {lo['I']} LUFS outside {T['lufs']}")
        if lo["TP"] > T["tp"]:
            fails.append(f"audio: true peak {lo['TP']} dBTP > {T['tp']} (clipping)")
        if lo["LRA"] > T["lra"]:
            fails.append(f"audio: LRA {lo['LRA']} > {T['lra']}")
        sil = max_silence(mp4); report["max_silence"] = sil
        if sil > T["silence"]:
            fails.append(f"audio: silence {sil:.2f}s > {T['silence']}s")
        vd, ad = durations(mp4); report["durations"] = [vd, ad]
        if vd is None or ad is None or abs(vd - ad) > T["av"]:
            fails.append(f"A/V duration mismatch v={vd} a={ad}")
        if script_text:
            from faster_whisper import WhisperModel
            from smoke1 import load16k
            from wer import wer
            with tempfile.TemporaryDirectory() as td:
                wav = Path(td) / "a.wav"
                subprocess.run(["ffmpeg", "-v", "error", "-i", str(mp4), "-ac", "1", "-ar", "16000", str(wav)], check=True)
                wm = WhisperModel("small.en", device="cpu", compute_type="int8")
                hyp = " ".join(x.text for x in wm.transcribe(load16k(wav), language="en", beam_size=5)[0])
            w = wer(script_text, hyp); report["wer"] = round(w, 3)
            if w > T["wer"]:
                fails.append(f"audio: WER {w:.3f} > {T['wer']}")
    if stems:
        vstem, bstem = Path(stems) / "voice_stem.wav", Path(stems) / "bgm_stem.wav"
        if not (vstem.exists() and bstem.exists()):
            fails.append("stems: voice_stem.wav / bgm_stem.wav missing (run finish_video)")
        else:
            vi, bi = ebur128(vstem)["I"], ebur128(bstem)["I"]
            report["vo_bgm_db"] = round(vi - bi, 1)
            if vi - bi < T["vo_bgm_db"]:
                fails.append(f"stems: voice only {vi - bi:.1f} dB over BGM/beds (< {T['vo_bgm_db']})")
            vs = max_silence(vstem); report["vo_max_silence"] = vs
            if vs > T["vo_silence"]:
                fails.append(f"stems: voice stem silence {vs:.2f}s > {T['vo_silence']}s (dead air)")
    if "thumb" in checks:
        if not thumb or not Path(thumb).exists() or Path(thumb).stat().st_size < 10_000:
            fails.append("thumbnail.jpg missing or empty")
        else:
            im = cv2.resize(cv2.imread(str(thumb)), ANALYSIS)
            h, w = im.shape[:2]
            centre = im[int(h * 0.2):int(h * 0.6), int(w * 0.2):int(w * 0.8)]
            fm = face_metrics(centre); report["thumb"] = fm
            if fm["canny_pct"] < T["face_canny"] or fm["blackhat_p98"] < T["blackhat_p98"]:
                fails.append("thumbnail: no clear face/detail in the centre")
    report["fails"] = fails
    report["pass"] = not fails
    return report


def run_story(story_dir):
    d = Path(story_dir)
    compiled = json.loads((d / "compiled.json").read_text(encoding="utf-8"))
    rois = json.loads((d / "qa" / "stage2_rois.json").read_text(encoding="utf-8"))
    text = " ".join(s["line"] for s in compiled["shots"] if s.get("line"))
    rep = check_video(d / "output" / "final.mp4", compiled, rois, d / "output" / "thumbnail.jpg", text, stems=d / "output")
    for k in [k for k, r in rois.items() if r.get("type") in ("close_up", "medium", "medium_ots")]:
        if not (rois[k].get("eyeL") and rois[k].get("eyeR")):
            rep["fails"].append(f"shot {k}: stage2 exported no eye boxes (bilateral eye check cannot run)")
    rep["pass"] = not rep["fails"]
    (d / "qa").mkdir(exist_ok=True)
    (d / "qa" / "stage3.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    for f in rep["fails"]:
        print("STAGE3_FAIL", f)
    print("STAGE3_PASS" if rep["pass"] else f"STAGE3_REJECT {len(rep['fails'])} issue(s)")
    return rep


if __name__ == "__main__":
    if sys.argv[1:] == ["--fixtures"]:
        sys.path.insert(0, str(ROOT / "pipeline"))
        from stage3_fixtures import run_fixtures
        sys.exit(0 if run_fixtures() else 1)
    sys.exit(0 if run_story(sys.argv[1])["pass"] else 1)
