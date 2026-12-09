"""Local F5-TTS voice clone (0 Fish credits). Run with .f5_venv:
  .\\.f5_venv\\Scripts\\python.exe three_v8/scripts/clone_voice_f5.py --inbox <dir>
  ... --text "..." --out path.mp3 [--ref kova_ref_calm_10s.wav]
Each ref WAV in assets/voices/ needs a matching <stem>.txt with its exact spoken words.
Inbox: every <stem>.txt -> <stem>.mp3 (44.1 kHz mono). Optional <stem>.cfg.json:
  {"ref": "kova_ref_action.wav", "speed": 1.0, "nfe_step": 32, "seed": 42, "duration": 2.0}
("duration" = seconds of generated speech, optional; short lines get an automatic floor.)
No atempo, ever."""
import argparse, json, re, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VOICES = ROOT / "assets" / "voices"
# strip Vocos grain (lowpass + afftdn), no compressor; -52 dB trim with pads so final syllables survive
AF = ("highpass=f=85,lowpass=f=11500,afftdn=nf=-25,"
      "silenceremove=start_periods=1:start_duration=0:start_threshold=-52dB:start_silence=0.04,"
      "areverse,silenceremove=start_periods=1:start_duration=0:start_threshold=-52dB:start_silence=0.08,areverse,"
      "alimiter=limit=0.92")


def load_ref(name):
    wav = Path(name) if Path(name).exists() else VOICES / name
    txt = wav.with_suffix(".txt")
    if not wav.exists() or not txt.exists():
        sys.exit(f"need {wav} and {txt}")
    return wav, txt.read_text(encoding="utf-8").strip()


def clean_text(t):
    t = t.strip().lstrip(".…—-,;: ").replace("…", ", ").replace("—", ", ")
    return re.sub(r"\s*,(\s*,)+", ",", re.sub(r"\s+", " ", t)).strip()


def gen_seconds(text, ref_text, ref_dur, speed, duration):
    """F5 sizes output by text-length ratio vs the ref; fast refs starve short lines and words get
    swallowed or the last word clipped. Short: floor 0.42 s/word + 0.5 s; medium: +18% + 0.35 s."""
    if duration == "natural":
        return None
    if duration:
        return float(duration)
    est = ref_dur * len(text.encode()) / len(ref_text.encode()) / speed  # F5's own estimate
    words = len(text.split())
    if words <= 8:
        return max(est * 1.15, 0.42 * words + 0.5)
    if words <= 22:
        return est * 1.18 + 0.35
    return None  # long lines: F5 estimates + chunks (use speed < 1 to let it breathe)


def synth(tts, text, ref, speed, nfe, seed, out, duration=None, cfg_strength=2.0):
    import soundfile as sf
    wav, ref_text = load_ref(ref)
    text = clean_text(text)  # whole line in one call: F5 chunks long text itself
    ref_dur = sf.info(str(wav)).duration
    g = gen_seconds(text, ref_text, ref_dur, speed, duration)
    a, sr, _ = tts.infer(ref_file=str(wav), ref_text=ref_text, gen_text=text, nfe_step=nfe, speed=speed,
                         seed=seed, remove_silence=False, fix_duration=ref_dur + g if g else None,
                         cross_fade_duration=0.15, cfg_strength=cfg_strength)
    raw = Path(tempfile.mkdtemp()) / "raw.wav"
    sf.write(raw, a, sr)
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-af", AF, "-ar", "44100", "-ac", "1",
                    "-c:a", "libmp3lame", "-b:a", "192k", str(out)], check=True)
    print(f"  {out.name}  ref={wav.name} speed={speed} nfe={nfe} seed={seed} gen={f'{g:.2f}s' if g else 'auto'}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", default="kova_ref_calm_10s.wav")
    ap.add_argument("--inbox")
    ap.add_argument("--text")
    ap.add_argument("--out")
    ap.add_argument("--speed", type=float, default=1.0)
    ap.add_argument("--nfe-step", type=int, default=64)
    ap.add_argument("--cfg-strength", type=float, default=2.0)
    ap.add_argument("--duration", type=float, help="seconds of generated speech (single-line mode)")
    ap.add_argument("--natural", action="store_true", help="no length floor: F5 sizes the line itself")
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()
    if not a.inbox and not (a.text and a.out):
        ap.error("need --inbox or --text + --out")

    import soundfile as sf, torch, torchaudio

    def _sf_load(path, *_, **__):  # torchaudio>=2.9 decodes via torchcodec (needs FFmpeg DLLs); use soundfile
        d, sr = sf.read(str(path), dtype="float32", always_2d=True)
        return torch.from_numpy(d.T.copy()), sr
    torchaudio.load = _sf_load
    from f5_tts.api import F5TTS
    if not torch.cuda.is_available():
        sys.exit("CUDA not available in this venv")
    tts = F5TTS(device="cuda")  # loaded once

    if a.text:
        synth(tts, a.text, a.ref, a.speed, a.nfe_step, a.seed, Path(a.out), "natural" if a.natural else a.duration, a.cfg_strength)
        return
    txts = sorted(Path(a.inbox).glob("*.txt"))
    if not txts:
        sys.exit(f"no *.txt in {a.inbox}")
    for t in txts:
        side = t.with_suffix(".cfg.json")
        c = json.loads(side.read_text(encoding="utf-8")) if side.exists() else {}
        synth(tts, t.read_text(encoding="utf-8"), c.get("ref", a.ref), float(c.get("speed", a.speed)),
              int(c.get("nfe_step", a.nfe_step)), int(c.get("seed", a.seed)), t.with_suffix(".mp3"),
              "natural" if "duration" in c and c["duration"] is None else c.get("duration"), float(c.get("cfg_strength", a.cfg_strength)))


if __name__ == "__main__":
    main()
