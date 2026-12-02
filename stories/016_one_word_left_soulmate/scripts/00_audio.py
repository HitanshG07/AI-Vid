"""Assemble and align the episode's Fish Audio and CUDA Kokoro dialogue."""

import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

EP = Path(__file__).resolve().parents[1]
ROOT = EP.parents[1]
AUDIO = EP / "audio"
INPUTS = (AUDIO / "fish_part1.mp3", AUDIO / "fish_part2.mp3")
PHRASES = (
    "In this town, you only get one hundred words with your soulmate — I had one left.",
    "Mine dropped to one when we were kids, because I kept telling jokes whenever she cried.",
    "For ten years I stayed completely silent around her — so she thought I hated her.",
    "Today she packed her bags to leave town forever, looked at me, and whispered...",
    "Say anything.",
    "Stay.",
    "My counter hit zero — then both our numbers shattered into glowing gold infinity. Giving up your last word unlocks forever.",
)
RATE = 24000
FPS = 24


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


def synthesize_lily():
    import numpy as np

    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    sys.path.insert(0, str(ROOT / ".kokoro_deps"))
    import torch
    from kokoro import KPipeline

    if not torch.cuda.is_available():
        raise ValueError("CUDA is unavailable for Kokoro.")
    pipe = KPipeline(lang_code="a", device="cuda")
    print(f"Kokoro CUDA device: {torch.cuda.get_device_name()}")
    chunks = [result.audio.detach().cpu().numpy()
              for result in pipe(PHRASES[4], voice="af_heart", speed=0.82)
              if result.audio is not None]
    return trim(np.concatenate(chunks), "Lily's Kokoro line")


def intimate_line(samples, gain, tempo=None):
    import numpy as np

    filters = [f"volume={gain}dB", "aecho=0.8:0.88:35:0.18", "highshelf=f=5000:g=-3"]
    if tempo is not None:
        filters.insert(0, f"atempo={tempo}")
    result = ffmpeg("-loglevel", "error", "-f", "f32le", "-ar", RATE, "-ac", 1,
                    "-i", "pipe:0", "-af", ",".join(filters), "-f", "f32le",
                    "pipe:1", input=samples.tobytes(), capture_output=True)
    return np.frombuffer(result.stdout, dtype="<f4")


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
        second_pass = target + "".join(f":measured_{key}={measured[field]}" for key, field in fields.items())
        second_pass += f":offset={measured['target_offset']}:linear=true:print_format=summary"
        ffmpeg("-i", wav, "-af", second_pass, "-ar", "44100", "-codec:a", "libmp3lame", "-q:a", 2, output)


def write_captions(words):
    sys.path.insert(0, str(ROOT / "pipeline"))
    from voice_subs import ass_header, load_config, t_ass

    cc = load_config()["captions"]
    readable = [dict(row) for row in words if row["word"] != "—"]
    for i in range(len(readable) - 1):
        if [row["word"].lower() for row in readable[i:i + 2]] == ["one", "hundred"]:
            readable[i:i + 2] = [{"word": "100", "start": readable[i]["start"],
                                 "end": readable[i + 1]["end"]}]
            break
    pairs = {("100", "words"), ("one", "left")}
    chunks = []
    index = 0
    while index < len(readable):
        count = 1
        if index + 1 < len(readable):
            token, next_token = (row["word"].lower().strip(".,!?") for row in readable[index:index + 2])
            upcoming = tuple(row["word"].lower().strip(".,!?") for row in readable[index + 1:index + 3])
            if (token, next_token) in pairs or (
                not readable[index]["word"].endswith((".", "!", "?"))
                and readable[index + 1]["start"] - readable[index]["end"] < 0.28 and upcoming not in pairs
            ):
                count = 2
        chunks.append(readable[index:index + count])
        index += count

    lines = []
    for i, chunk in enumerate(chunks):
        start = chunk[0]["start"]
        end = max(start + 0.30, chunk[-1]["end"])
        if i + 1 < len(chunks):
            end = min(end, chunks[i + 1][0]["start"])
        if end <= start:
            continue
        tokens = [row["word"].upper() for row in chunk]
        plain = tuple(token.lower().strip(".,!?") for token in tokens)
        phrase = " ".join(
            r"{\c&H0015CCFA&}" + token + r"{\c&H00FFFFFF&}"
            if plain in pairs or clean in {"silent", "stay", "zero", "forever"} else token
            for token, clean in zip(tokens, plain)
        )
        lines.append(f"Dialogue: 0,{t_ass(start)},{t_ass(end)},{cc['style']},,0,0,0,,"
                     r"{\fscx116\fscy116\t(0,80,\fscx100\fscy100)}" + phrase)
    (AUDIO / "subs.ass").write_text(ass_header(cc["font"], cc["font_size"], 560)
                                    + "\n".join(lines) + "\n", encoding="utf-8")


def align(duration):
    sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "blender_v7")]
    from engine.lipsync_dsp import write_mouth_json
    from voice_subs import script_lock, word_timestamps

    narration = "\n".join(PHRASES)
    (AUDIO / "narration.txt").write_text(narration + "\n", encoding="utf-8")
    raw = word_timestamps(AUDIO / "voice.mp3", narration)
    if not raw:
        raise ValueError("Whisper did not detect dialogue.")
    (AUDIO / "raw_transcript.txt").write_text(" ".join(row["word"] for row in raw) + "\n", encoding="utf-8")
    words = script_lock(raw, narration)
    (AUDIO / "words.json").write_text(json.dumps(words, indent=2), encoding="utf-8")

    write_captions(words)

    shot_starts = (*PHRASES[:6], "My counter hit zero — then both our numbers",
                   "shattered into glowing gold infinity.", "Giving up your last word unlocks forever.")
    cuts = []
    index = 0
    for shot, line in enumerate(shot_starts, 1):
        start = words[index]["start"] if shot > 1 else 0
        cuts.append({"beat": shot, "t0": start, "frame": round(start * FPS)})
        index += len(line.split())
    if index != len(words) or any(a["frame"] >= b["frame"] for a, b in zip(cuts, cuts[1:])):
        raise ValueError("Dialogue alignment did not yield nine ordered cuts.")
    (AUDIO / "cuts.json").write_text(json.dumps({
        "fps": FPS, "duration_sec": duration, "end_frame": round(duration * FPS), "cuts": cuts,
    }, indent=2), encoding="utf-8")
    write_mouth_json(EP, FPS)


def main():
    missing = [path for path in INPUTS if not path.is_file()]
    if missing:
        raise SystemExit("Waiting for Fish Audio inputs:\n" + "\n".join(map(str, missing)))

    import numpy as np

    first, last = map(read_take, INPUTS)
    lily = intimate_line(synthesize_lily(), -2.5)
    # The original take has a measured silence from 0.448 to 0.970 s.
    # Split inside it, leaving the following narration at natural speed.
    stay_end = round(0.49 * RATE)
    stay = intimate_line(last[:stay_end], -2, tempo=0.84)
    last = np.concatenate((stay, last[stay_end:]))
    pauses = (0.18, 0.40, 0.70)
    silence = lambda seconds: np.zeros(round(seconds * RATE), dtype=np.float32)
    samples = np.concatenate((first, silence(pauses[0]), lily, silence(pauses[1]), last, silence(pauses[2])))
    duration = len(samples) / RATE
    normalize(samples, AUDIO / "voice.mp3")
    align(duration)
    print(f"Episode 016 audio assembled: {duration:.2f}s")


if __name__ == "__main__":
    if sys.argv[1:] == ["--captions-only"]:
        write_captions(json.loads((AUDIO / "words.json").read_text(encoding="utf-8")))
    else:
        main()
