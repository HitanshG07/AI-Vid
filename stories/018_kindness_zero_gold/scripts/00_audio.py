"""Episode 018 audio: Fish narration (3 parts, 1.00x) + Kokoro Vance lines -> trimmed voice, words, captions, cuts, mix.

Until audio/fish_part1..3.mp3 exist, the narration is a TEMPORARY Kokoro stand-in (audio/PLACEHOLDER marks it) so
the scene can be built and previewed. Drop the Fish files in and re-run: everything downstream re-times itself.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

EP = Path(__file__).resolve().parents[1]
ROOT = EP.parents[1]
AUDIO = EP / "audio"
SFX = ROOT / "assets" / "sfx"
RATE, FPS = 24000, 24
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT)]

FISH = (
    "In this town, a glowing number floats above your head showing your kindness — from zero to nine ninety-nine. "
    "Vance had a gold nine ninety-nine because he filmed every good deed. "
    "Mine was stuck at a dull grey zero... so the whole school treated me like trash.",
    "Then a little kid tripped in the crosswalk right as a truck honked. "
    "Vance didn't help — he pointed his phone to film it. "
    "Instantly, his fake nine ninety-nine cracked and dropped straight to zero. "
    "I sprinted in, pulled the kid back, and my grey zero started shaking.",
    "A fourth digit snapped open — one thousand — and my whole body lit up in gold. "
    "Turns out, I never had zero. The counter only held three digits, and I'd already rolled past nine ninety-nine. "
    "Now everyone's cheering for me... and Vance is the real zero.",
)
VANCE = ("Move it, Zero. You're blocking my video.", "Wait... why is it turning gold?!")
ORDER = (("fish", 0), 0.20, ("vance", 0), 0.22, ("fish", 1), 0.18, ("vance", 1), 0.22, ("fish", 2))

# One entry per shot (26): the text each shot opens on. Concatenated they equal the full script.
SHOTS = (
    "In this town, a glowing number floats above your head",
    "showing your kindness —",
    "from zero to nine ninety-nine.",
    "Vance had a gold nine ninety-nine",
    "because he filmed every good deed.",
    "Mine was stuck at a dull grey zero...",
    "so the whole school treated me like trash.",
    "Move it, Zero.",
    "You're blocking my video.",
    "Then a little kid tripped in the crosswalk",
    "right as a truck honked.",
    "Vance didn't help —",
    "he pointed his phone to film it.",
    "Instantly, his fake nine ninety-nine cracked",
    "and dropped straight to zero.",
    "I sprinted in, pulled the kid back,",
    "and my grey zero started shaking.",
    "Wait... why is it turning gold?!",
    "A fourth digit snapped open —",
    "one thousand —",
    "and my whole body lit up in gold.",
    "Turns out, I never had zero.",
    "The counter only held three digits,",
    "and I'd already rolled past nine ninety-nine.",
    "Now everyone's cheering for me...",
    "and Vance is the real zero.",
)


def ffmpeg(*args, **kw):
    return subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-y", "-loglevel", "error", *map(str, args)],
                          check=True, **kw)


def trim(samples):
    import numpy as np
    block = RATE // 100
    pad = np.pad(samples, (0, (-len(samples)) % block)).reshape(-1, block)
    act = np.flatnonzero(np.sqrt(np.mean(pad ** 2, axis=1)) > 10 ** (-42 / 20))
    return samples[max(0, (act[0] - 3) * block):(act[-1] + 4) * block]


def read_take(path):
    import numpy as np
    pcm = ffmpeg("-i", path, "-vn", "-ac", 1, "-ar", RATE, "-f", "f32le", "pipe:1", capture_output=True).stdout
    return trim(np.frombuffer(pcm, dtype="<f4"))


_PIPE = None


def kokoro(text, voice, speed=1.0):
    """Local CUDA Kokoro at natural speed (no atempo)."""
    global _PIPE
    import numpy as np
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    sys.path.insert(0, str(ROOT / ".kokoro_deps"))
    import torch
    from kokoro import KPipeline
    if _PIPE is None:
        if not torch.cuda.is_available():
            raise SystemExit("CUDA unavailable for Kokoro")
        _PIPE = KPipeline(lang_code="a", device="cuda")
    chunks = [r.audio.detach().cpu().numpy() for r in _PIPE(text, voice=voice, speed=speed) if r.audio is not None]
    return trim(np.concatenate(chunks))


def normalize(samples, out_mp3):
    import soundfile as sf
    wav = AUDIO / "_voice_raw.wav"
    sf.write(wav, samples, RATE, subtype="FLOAT")
    target = "loudnorm=I=-16:TP=-1.5:LRA=11"
    rep = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-i", str(wav), "-af", target + ":print_format=json",
                          "-f", "null", "-"], capture_output=True, text=True, check=True).stderr
    m = json.loads(rep[rep.rindex("{"):rep.rindex("}") + 1])
    second = (target + f":measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
              f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    ffmpeg("-i", wav, "-af", second, "-ar", 44100, "-codec:a", "libmp3lame", "-q:a", 2, out_mp3)
    wav.unlink()


GOLD_WORDS = {"zero", "gold", "trash", "film", "999", "1,000", "thousand", "shaking", "digit", "digits"}


def write_captions(words):
    """punchy_2word cards at MarginV 440, key words in gold."""
    from voice_subs import ass_header, load_config, t_ass
    cc = load_config()["captions"]
    rows = [w for w in words if w["word"] not in ("—", "-")]
    lines, i = [], 0
    while i < len(rows):
        n = 2 if (i + 1 < len(rows) and not rows[i]["word"].endswith((".", "!", "?", "—"))
                  and rows[i + 1]["start"] - rows[i]["end"] < 0.25) else 1
        chunk = rows[i:i + n]
        i += n
        start = chunk[0]["start"]
        end = max(start + 0.30, chunk[-1]["end"])
        if i < len(rows):
            end = min(end, rows[i]["start"])
        if end <= start:
            continue
        text = " ".join(r"{\c&H0000D7FF&}" + w["word"].upper() + r"{\c&H00FFFFFF&}"
                        if w["word"].lower().strip(".,!?…") in GOLD_WORDS else w["word"].upper() for w in chunk)
        lines.append(f"Dialogue: 0,{t_ass(start)},{t_ass(end)},{cc['style']},,0,0,0,,"
                     r"{\fscx116\fscy116\t(0,80,\fscx100\fscy100)}" + text)
    (AUDIO / "subs.ass").write_text(ass_header(cc["font"], cc["font_size"], 440) + "\n".join(lines) + "\n",
                                    encoding="utf-8")


def align():
    from blender_v7.engine.lipsync_dsp import write_mouth_json
    from voice_subs import script_lock, word_timestamps
    script = " ".join((FISH[0], VANCE[0], FISH[1], VANCE[1], FISH[2]))
    (AUDIO / "narration.txt").write_text(script + "\n", encoding="utf-8")
    raw = word_timestamps(AUDIO / "voice.mp3", script)
    (AUDIO / "raw_transcript.txt").write_text(" ".join(w["word"] for w in raw) + "\n", encoding="utf-8")
    words = script_lock(raw, script)
    (AUDIO / "words.json").write_text(json.dumps(words, indent=1), encoding="utf-8")
    shutil.copyfile(AUDIO / "words.json", EP / "words.json")
    write_captions(words)

    idx, cuts = 0, []
    for n, text in enumerate(SHOTS, 1):
        t0 = 0.0 if n == 1 else words[idx]["start"]
        cuts.append({"beat": n, "t0": t0, "frame": round(t0 * FPS), "text": text})
        idx += len(text.split())
    if idx != len(words) or any(a["frame"] >= b["frame"] for a, b in zip(cuts, cuts[1:])):
        raise SystemExit(f"shot text does not tile the {len(words)} aligned words (got {idx})")
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                str(AUDIO / "voice.mp3")], capture_output=True, text=True).stdout)
    (AUDIO / "cuts.json").write_text(json.dumps({"fps": FPS, "duration_sec": dur, "end_frame": round(dur * FPS),
                                                 "cuts": cuts}, indent=1), encoding="utf-8")
    # Vance's two lines (speaker ranges for lip-sync); everything else is Eli's narration.
    starts = {c["text"]: c for c in cuts}
    v1 = (starts["Move it, Zero."]["t0"], starts["Then a little kid tripped in the crosswalk"]["t0"] - 0.05)
    v2 = (starts["Wait... why is it turning gold?!"]["t0"], starts["A fourth digit snapped open —"]["t0"] - 0.05)
    (AUDIO / "speakers.json").write_text(json.dumps([{"speaker": "Vance", "start": a, "end": b} for a, b in (v1, v2)],
                                                    indent=1), encoding="utf-8")
    write_mouth_json(EP, FPS)
    return cuts, dur


def mix(cuts, dur):
    """BGM -22 dB under the voice + story SFX + micro whooshes -> audio/review_mix.wav (no synthetic noise)."""
    from blender_v7.engine.audio_bridge import auto_layer_micro_sfx, mix_micro_sfx
    t = {c["beat"]: c["t0"] for c in cuts}
    base = AUDIO / "_bgm_voice.wav"
    ffmpeg("-i", AUDIO / "voice.mp3", "-stream_loop", -1, "-i", SFX / "roblox-story-bg.mp3", "-filter_complex",
           f"[1:a]volume=-22dB,afade=t=in:d=0.4,afade=t=out:st={dur - 1.2}:d=1.2[b];"
           "[b][0:a]sidechaincompress=threshold=0.05:ratio=4:attack=20:release=300[d];"
           "[0:a][d]amix=inputs=2:duration=first:normalize=0[m]", "-map", "[m]", "-t", dur, base)
    plan = [{"start": c["frame"], "end": (cuts[i + 1]["frame"] if i + 1 < len(cuts) else round(dur * FPS)) - 1}
            for i, c in enumerate(cuts)]
    ev = auto_layer_micro_sfx(plan, reveal_frames=())
    ev += [{"file": str(SFX / "thud.wav"), "t": t[9] + 0.25, "gain_db": -12.0},          # books hit the floor
           {"file": str(SFX / "thud.wav"), "t": t[10] + 0.35, "gain_db": -12.0},         # kid trips
           {"file": str(SFX / "bass_hit.wav"), "t": t[15], "gain_db": -8.0},             # 999 -> 000
           {"file": str(SFX / "ignite_shimmer_big.wav"), "t": t[20] + 0.3, "gain_db": -6.0},  # 1,000 burst
           {"file": str(SFX / "crowd_cheer.wav"), "t": t[25], "gain_db": -12.0}]
    mix_micro_sfx(base, sorted(ev, key=lambda e: e["t"]), AUDIO / "review_mix.wav")
    base.unlink()


def main():
    import numpy as np
    AUDIO.mkdir(exist_ok=True)
    fish_files = [AUDIO / f"fish_part{i}.mp3" for i in (1, 2, 3)]
    real = all(p.exists() for p in fish_files)
    flag = AUDIO / "PLACEHOLDER"
    parts, missing = [], []
    for p, text in zip(fish_files, FISH):
        if p.exists():
            parts.append(read_take(p))
        else:                                   # temporary stand-in for a part not recorded yet
            parts.append(kokoro(text, "am_adam"))
            missing.append(p.name)
    if missing:
        print(f"TEMPORARY Kokoro for {missing}: drop the Fish file(s) in audio/ and re-run")
        flag.write_text("Kokoro stand-in for: " + ", ".join(missing) + "\n")
    else:
        flag.unlink(missing_ok=True)
    vance = [kokoro(line, "am_michael", 1.0) for line in VANCE]
    pieces = []
    for item in ORDER:
        if isinstance(item, float):
            pieces.append(np.zeros(round(item * RATE), dtype=np.float32))
        else:
            kind, i = item
            pieces.append((parts if kind == "fish" else vance)[i])
    normalize(np.concatenate(pieces + [np.zeros(round(0.6 * RATE), dtype=np.float32)]), AUDIO / "voice.mp3")
    from blender_v7.engine.audio_bridge import trim_dead_pauses
    _, cut = trim_dead_pauses(AUDIO / "voice.mp3", max_pause_sec=0.25)
    cuts, dur = align()
    mix(cuts, dur)
    shots = [b["t0"] - a["t0"] for a, b in zip(cuts, cuts[1:])] + [dur - cuts[-1]["t0"]]
    print(f"Episode 018 audio ({'FISH' if real else 'PLACEHOLDER'}): {dur:.2f}s, trimmed {cut:.2f}s, "
          f"{len(cuts)} shots, avg {sum(shots) / len(shots):.2f}s, longest {max(shots):.2f}s, voice starts "
          f"{json.loads((AUDIO / 'words.json').read_text())[0]['start']:.2f}s")


if __name__ == "__main__":
    main()
