"""Assemble and align Episode 017 audio: Fish Audio narration x3 + CUDA Kokoro Chloe/Leo lines."""

import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

EP = Path(__file__).resolve().parents[1]
ROOT = EP.parents[1]
AUDIO = EP / "audio"
INPUTS = tuple(AUDIO / f"fish_part{i}.mp3" for i in (1, 2, 3))
P1 = ("In this world, on December 3rd, everyone at school gathers around the bonfire at sunset to see "
      "who gets their crush's sweater. Whoever gives you theirs becomes your soulmate—if it glows gold. "
      "Every winter, Leo walked me home in the snow and made me laugh until my cheeks hurt. "
      "It was our senior year—our last December 3rd together. I thought this year was finally ours... "
      "until Chloe stopped him right beside the fire.")
CHLOE = "Leo, I'm freezing... give me your sweater. Everyone's watching."
P2 = ("My chest tightened as the bonfire crackled and the sun dipped low. Leo glanced back at me, "
      "hesitated... and handed his burgundy sweater to her. Everyone around the fire went dead silent. "
      "Instead of gold, it turned cold, lifeless grey. Chloe screamed in pure panic and humiliation, "
      "flung it into the snow, and backed away. Leo didn't even look at her—he scooped it up, ran straight "
      "to me, and wrapped it around my shoulders. It exploded in warm, blinding gold.")
LEO = "She bet me it wouldn't glow for anyone. I only ever wanted it to glow for you."
P3 = ("Snow and embers drifted all around us as I leaned in and kissed his cheek. His whole face turned "
      "bright red, and the entire crowd around the bonfire cheered. Turns out... the sweater always knows "
      "who your heart belongs to.")
SEGMENTS = (("narrator", P1), ("chloe", CHLOE), ("narrator", P2), ("leo", LEO), ("narrator", P3))
NARRATION = " ".join(t for _, t in SEGMENTS)
SHOT_STARTS = [
    "In this world, on December 3rd,", "everyone at school gathers", "around the bonfire at sunset",
    "to see who gets their crush's sweater.", "Whoever gives you theirs",
    "becomes your soulmate—if it glows gold.", "Every winter, Leo walked me home in the snow",
    "and made me laugh until my cheeks hurt.", "It was our senior year—our last December 3rd together.",
    "I thought this year was finally ours...", "until Chloe stopped him", "right beside the fire.",
    "Leo, I'm freezing...", "give me your sweater.", "Everyone's watching.",
    "My chest tightened", "as the bonfire crackled and the sun dipped low.",
    "Leo glanced back at me, hesitated...", "and handed his burgundy sweater to her.",
    "Everyone around the fire", "went dead silent.", "Instead of gold,", "it turned cold, lifeless grey.",
    "Chloe screamed in pure panic and humiliation,", "flung it into the snow,", "and backed away.",
    "Leo didn't even look at her—he scooped it up,", "ran straight to me,",
    "and wrapped it around my shoulders.", "It exploded in warm, blinding gold.",
    "She bet me it wouldn't glow for anyone.", "I only ever wanted it to glow for you.",
    "Snow and embers drifted all around us", "as I leaned in", "and kissed his cheek.",
    "His whole face turned bright red,", "and the entire crowd", "around the bonfire cheered.",
    "Turns out...", "the sweater always knows who your heart belongs to.",
]
RATE = 24000
FPS = 24
GOLD_WORDS = {"gold", "soulmate", "grey", "sweater"}
GOLD_PAIRS = {("december", "3rd")}


def ffmpeg(*args, **kwargs):
    return subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-y", *map(str, args)],
                          check=True, **kwargs)


def trim(samples, label):
    import numpy as np

    block = RATE // 100
    padded = np.pad(samples, (0, (-len(samples)) % block)).reshape(-1, block)
    active = np.flatnonzero(np.sqrt(np.mean(padded ** 2, axis=1)) > 10 ** (-42 / 20))
    if not active.size:
        raise ValueError(f"{label} has no detectable speech")
    return samples[max(0, (active[0] - 3) * block):(active[-1] + 4) * block]


def read_take(path):
    import numpy as np

    try:
        pcm = ffmpeg("-loglevel", "error", "-i", path, "-vn", "-ac", "1", "-ar", RATE,
                     "-f", "f32le", "pipe:1", capture_output=True).stdout
    except subprocess.CalledProcessError as exc:
        raise ValueError(f"Cannot decode {path.name}: {exc.stderr.decode(errors='replace').strip()}") from exc
    return trim(np.frombuffer(pcm, dtype="<f4"), path.name)


def normalize(samples, output):
    import soundfile as sf

    with TemporaryDirectory(dir=AUDIO) as directory:
        wav = Path(directory) / "voice.wav"
        sf.write(wav, samples, RATE, subtype="FLOAT")
        target = "loudnorm=I=-16:TP=-1.5:LRA=11"
        report = ffmpeg("-i", wav, "-af", target + ":print_format=json", "-f", "null", "-",
                        capture_output=True, text=True).stderr
        measured = json.loads(report[report.rindex("{"):report.rindex("}") + 1])
        fields = {"I": "input_i", "TP": "input_tp", "LRA": "input_lra", "thresh": "input_thresh"}
        second_pass = target + "".join(f":measured_{k}={measured[f]}" for k, f in fields.items())
        second_pass += f":offset={measured['target_offset']}:linear=true:print_format=summary"
        ffmpeg("-i", wav, "-af", second_pass, "-ar", "44100", "-codec:a", "libmp3lame", "-q:a", 2, output)


def synthesize(pipe, text, voice, label):
    import numpy as np

    chunks = [r.audio.detach().cpu().numpy() for r in pipe(text, voice=voice, speed=1.0)
              if r.audio is not None]
    return trim(np.concatenate(chunks), label)


def write_captions(words):
    sys.path.insert(0, str(ROOT / "pipeline"))
    from voice_subs import ass_header, load_config, t_ass

    cc = load_config()["captions"]
    clean = lambda row: row["word"].lower().strip(".,!?…")
    chunks, i = [], 0
    while i < len(words):
        count = 1
        if i + 1 < len(words) and not words[i]["word"].endswith((".", "!", "?")):
            pair = (clean(words[i]), clean(words[i + 1]))
            if pair in GOLD_PAIRS or (words[i + 1]["start"] - words[i]["end"] < 0.28
                                      and "—" not in words[i]["word"]):
                count = 2
        chunks.append(words[i:i + count])
        i += count
    lines = []
    for n, chunk in enumerate(chunks):
        start = chunk[0]["start"]
        end = max(start + 0.30, chunk[-1]["end"])
        if n + 1 < len(chunks):
            end = min(end, chunks[n + 1][0]["start"])
        if end <= start:
            continue
        toks = [r["word"].upper().replace("—", " — ") for r in chunk]
        plain = [clean(r) for r in chunk]
        pair_gold = tuple(plain) in GOLD_PAIRS
        phrase = " ".join(
            r"{\c&H0015CCFA&}" + t + r"{\c&H00FFFFFF&}"
            if pair_gold or any(g in p for g in GOLD_WORDS) else t
            for t, p in zip(toks, plain))
        lines.append(f"Dialogue: 0,{t_ass(start)},{t_ass(end)},{cc['style']},,0,0,0,,"
                     r"{\fscx116\fscy116\t(0,80,\fscx100\fscy100)}" + phrase)
    (AUDIO / "subs.ass").write_text(ass_header(cc["font"], cc["font_size"], 560)
                                    + "\n".join(lines) + "\n", encoding="utf-8")


def align(duration, speaker_spans):
    sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "blender_v7")]
    from engine.lipsync_dsp import write_mouth_json
    from voice_subs import script_lock, word_timestamps

    (AUDIO / "narration.txt").write_text(NARRATION + "\n", encoding="utf-8")
    raw = word_timestamps(AUDIO / "voice.mp3", NARRATION)
    if not raw:
        raise ValueError("Whisper did not detect dialogue.")
    (AUDIO / "raw_transcript.txt").write_text(" ".join(r["word"] for r in raw) + "\n", encoding="utf-8")
    words = script_lock(raw, NARRATION)
    (AUDIO / "words.json").write_text(json.dumps(words, indent=2), encoding="utf-8")
    write_captions(words)

    total = len(NARRATION.split())
    counts = [len(f.split()) for f in SHOT_STARTS]
    assert len(words) == total and sum(counts) == total, (len(words), sum(counts), total)
    assert " ".join(SHOT_STARTS).split() == NARRATION.split(), "SHOT_STARTS text drifted from narration"
    bounds, a = [], 0
    for speaker, text in SEGMENTS:
        n = len(text.split())
        bounds.append((speaker, a, a + n))
        a += n
    cuts, index = [], 0
    for shot, n in enumerate(counts, 1):
        start = words[index]["start"] if shot > 1 else 0
        speaker = next(s for s, lo, hi in bounds if lo <= index < hi)
        cuts.append({"beat": shot, "t0": start, "frame": round(start * FPS), "speaker": speaker,
                     "words": [index, index + n]})
        index += n
    if any(x["frame"] >= y["frame"] for x, y in zip(cuts, cuts[1:])):
        raise ValueError("Dialogue alignment did not yield ordered cuts.")
    (AUDIO / "cuts.json").write_text(json.dumps({
        "fps": FPS, "duration_sec": duration, "end_frame": round(duration * FPS), "cuts": cuts,
    }, indent=2), encoding="utf-8")
    (AUDIO / "speakers.json").write_text(json.dumps({"fps": FPS, "ranges": [
        {"speaker": s, "start_frame": round(t0 * FPS), "end_frame": round(t1 * FPS)}
        for s, t0, t1 in speaker_spans]}, indent=2), encoding="utf-8")
    write_mouth_json(EP, FPS)


def main():
    missing = [p for p in INPUTS if not p.is_file()]
    if missing:
        raise SystemExit("Waiting for Fish Audio inputs:\n" + "\n".join(map(str, missing)))

    import numpy as np

    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    sys.path.insert(0, str(ROOT / ".kokoro_deps"))
    import torch
    from kokoro import KPipeline

    if not torch.cuda.is_available():
        raise ValueError("CUDA is unavailable for Kokoro.")
    pipe = KPipeline(lang_code="a", device="cuda")
    p1, p2, p3 = map(read_take, INPUTS)  # natural speed, no atempo
    chloe = synthesize(pipe, CHLOE, "af_bella", "Chloe")
    leo = synthesize(pipe, LEO, "am_michael", "Leo")
    sil = lambda s: np.zeros(round(s * RATE), dtype=np.float32)
    parts = [("narrator", p1), (None, sil(0.22)), ("chloe", chloe), (None, sil(0.25)), ("narrator", p2),
             (None, sil(0.20)), ("leo", leo), (None, sil(0.28)), ("narrator", p3), (None, sil(0.70))]
    spans, pos = [], 0
    for who, a in parts:
        if who in ("chloe", "leo"):
            spans.append((who, pos / RATE, (pos + len(a)) / RATE))
        pos += len(a)
    samples = np.concatenate([a for _, a in parts])
    duration = len(samples) / RATE
    normalize(samples, AUDIO / "voice.mp3")
    align(duration, spans)
    print(f"Episode 017 audio assembled: {duration:.2f}s, {len(SHOT_STARTS)} shots")


if __name__ == "__main__":
    if sys.argv[1:] == ["--captions-only"]:
        write_captions(json.loads((AUDIO / "words.json").read_text(encoding="utf-8")))
    else:
        main()
