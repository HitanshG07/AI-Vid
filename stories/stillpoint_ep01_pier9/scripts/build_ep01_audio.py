"""STILLPOINT Ep 1 audio: 4 locked F5-TTS Kova MP3s (never regenerated) + Kokoro Rory/Maren.

  python stories/stillpoint_ep01_pier9/scripts/build_ep01_audio.py
Writes audio/voice.mp3 (-16 LUFS, 44.1 kHz mono 192k), audio/speakers.json (dialogue only, never
kova_vo_1) and audio/words.json (faster-whisper + script_lock). No atempo anywhere.
"""
import json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
EP = ROOT / "stories" / "stillpoint_ep01_pier9"
AUDIO, INBOX, KOK = EP / "audio", EP / "audio" / "fish_inbox", EP / "audio" / "kokoro_lines"
sys.path.insert(0, str(ROOT / "stories" / "019_100_hearts_infinite" / "scripts"))
from build_ep019_audio import align_words, probe_duration  # reuse whisper + script_lock

KOKORO = {  # name: (voice, speed, text)
    "rory_01": ("af_sky", 1.04, "My tugboat!"),
    "rory_02": ("af_sky", 0.98, "Uh… Kova? Why does that statue feel like it's staring at us?"),
    "maren_01": ("af_bella", 1.02, "Are you out of your mind?! You're eleven, Kova! That pin isn't a toy!"),
    "maren_02": ("af_bella", 0.96, "Look at my hand, Kova. Every Hold turns your body to Slate. Piece by piece, until there's "
                                   "nothing left. You think Dad disappeared nine years ago for nothing?"),
    "maren_03": ("af_bella", 0.98, "Don't be stupid, Rory. Monuments are dead stone. Nothing inside them has moved in nine years."),
}
KOVA = {k: (INBOX / f"{k}.txt").read_text(encoding="utf-8").strip() for k in ("kova_line_1", "kova_vo_1", "kova_line_2", "kova_line_3")}

# (clip, speaker for lip-sync or None) / ("SIL", seconds) for a scripted silence beat
SEQUENCE = [("rory_01", "Rory"), ("kova_line_1", "Kova"), ("SIL", 1.10), ("kova_vo_1", None), ("maren_01", "Maren"),
            ("kova_line_2", "Kova"), ("maren_02", "Maren"), ("rory_02", "Rory"), ("maren_03", "Maren"), ("SIL", 1.00),
            ("kova_line_3", "Kova")]
LEAD, GAP, TAIL = 0.30, 0.25, 1.40
TRIM = ("silenceremove=start_periods=1:start_duration=0:start_threshold=-50dB:start_silence=0.03,"
        "areverse,silenceremove=start_periods=1:start_duration=0:start_threshold=-50dB:start_silence=0.06,areverse,")


def ff(*a):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *map(str, a)], check=True)


def clip(src, dst):  # trim edges + per-clip loudness match (2-pass not needed for <15 s lines)
    ff("-i", src, "-af", TRIM + "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", 44100, "-ac", 1, "-c:a", "pcm_s16le", dst)
    return probe_duration(dst)


def silence(dst, secs):
    ff("-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", f"{secs:.3f}", "-c:a", "pcm_s16le", dst)
    return dst


def kokoro():
    KOK.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(ROOT / ".kokoro_deps"))
    import numpy as np, soundfile as sf
    from kokoro import KPipeline
    pipe = KPipeline(lang_code="a")
    for name, (voice, spd, text) in KOKORO.items():
        a = [np.asarray(x.detach().cpu() if hasattr(x, "detach") else x, np.float32).reshape(-1) for _, _, x in pipe(text, voice=voice, speed=spd)]
        sf.write(KOK / f"{name}_raw.wav", np.concatenate(a), 24000)
        print(f"kokoro {name} ({voice} @ {spd})")


def main():
    kokoro()
    tmp = AUDIO / "_stitch_tmp"; tmp.mkdir(parents=True, exist_ok=True)
    gap = silence(tmp / "gap.wav", GAP)
    parts, speakers, script, spans, t = [(silence(tmp / "lead.wav", LEAD), LEAD)], [], [], [], LEAD
    for i, (name, spk) in enumerate(SEQUENCE):
        if name == "SIL":
            parts.append((silence(tmp / f"sil{i}.wav", spk), spk)); t += spk; continue
        if parts and i and SEQUENCE[i - 1][0] != "SIL":
            parts.append((gap, GAP)); t += GAP
        src = INBOX / f"{name}.mp3" if name.startswith("kova") else KOK / f"{name}_raw.wav"
        d = clip(src, tmp / f"{name}.wav")
        parts.append((tmp / f"{name}.wav", d))
        if spk:
            speakers.append({"speaker": spk, "start": round(t, 3), "end": round(t + d, 3)})
        script.append(KOVA[name] if name in KOVA else KOKORO[name][2])
        spans.append({"clip": name, "start": round(t, 3), "end": round(t + d, 3), "words": len(script[-1].replace('"', "").split())})
        print(f"  {name:12s} {t:6.2f} -> {t + d:6.2f}  {spk or 'VO'}")
        t += d
    parts.append((silence(tmp / "tail.wav", TAIL), TAIL))

    (tmp / "concat.txt").write_text("\n".join(f"file '{p.resolve().as_posix()}'" for p, _ in parts), encoding="utf-8")
    ff("-f", "concat", "-safe", 0, "-i", tmp / "concat.txt", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
       "-ar", 44100, "-ac", 1, "-c:a", "libmp3lame", "-b:a", "192k", AUDIO / "voice.mp3")
    (AUDIO / "speakers.json").write_text(json.dumps(speakers, indent=2), encoding="utf-8")
    words = align_words(AUDIO / "voice.mp3", " ".join(script))
    # Whisper can smear a word across a gap/silence beat into the neighbouring line: clamp each line's words into its clip span
    i = 0
    for sp in spans:
        for w in words[i:i + sp["words"]]:
            w["start"] = round(min(max(w["start"], sp["start"]), sp["end"] - 0.1), 3)
            w["end"] = round(min(max(w["end"], w["start"] + 0.1), sp["end"]), 3)
        i += sp["words"]
    assert i == len(words), f"script_lock word count {len(words)} != script {i}"
    (AUDIO / "words.json").write_text(json.dumps(words, indent=1), encoding="utf-8")
    (AUDIO / "timeline.json").write_text(json.dumps(spans, indent=1), encoding="utf-8")
    print(f"voice.mp3 {probe_duration(AUDIO / 'voice.mp3'):.3f} s, {len(words)} words, {len(speakers)} lip-sync spans")


if __name__ == "__main__":
    main()
