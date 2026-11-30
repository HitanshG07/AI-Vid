"""Synthesize crystal-clear 5-voice Kokoro-82M audio with per-voice EQ separation, ASS captions, & mouth.json."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ep = Path(__file__).resolve().parents[1]
v7 = ep.parent.parent / "blender_v7"
sys.path.insert(0, str(v7))
sys.path.insert(0, str(v7.parent / "pipeline"))
import yaml
from engine.lipsync_dsp import write_mouth_json
from voice_subs import ass_header, chunk_words, t_ass, CAPTION_MODES, word_timestamps, script_lock

# (role, voice, speed, pause_before, eq_filter)
CAST_SPEC = [
    ("Narrator",     "am_adam",    0.98, 0.00, ""),                                            # 0
    ("Interviewer1", "af_bella",   0.98, 0.25, "equalizer=f=3200:t=q:w=1.2:g=3.0"),             # 1
    ("Applicant",    "am_michael", 0.98, 0.22, "equalizer=f=1800:t=q:w=1.2:g=1.5"),             # 2
    ("Marcus",       "am_fenrir",  0.92, 0.24, "equalizer=f=160:t=q:w=1.0:g=3.5"),              # 3
    ("Interviewer1", "af_bella",   0.98, 0.24, "equalizer=f=3200:t=q:w=1.2:g=3.0"),             # 4
    ("Applicant",    "am_michael", 0.98, 0.22, "equalizer=f=1800:t=q:w=1.2:g=1.5"),             # 5
    ("Marcus",       "am_fenrir",  0.92, 0.24, "equalizer=f=160:t=q:w=1.0:g=3.5"),              # 6
    ("Interviewer2", "af_heart",   1.00, 0.24, "equalizer=f=2800:t=q:w=1.2:g=2.5"),             # 7
    ("Applicant",    "am_michael", 0.98, 0.22, "equalizer=f=1800:t=q:w=1.2:g=1.5"),             # 8
    ("Marcus",       "am_fenrir",  0.92, 0.24, "equalizer=f=160:t=q:w=1.0:g=3.5"),              # 9
    ("Interviewer2", "af_heart",   1.00, 0.24, "equalizer=f=2800:t=q:w=1.2:g=2.5"),             # 10
    ("Marcus",       "am_fenrir",  0.92, 0.24, "equalizer=f=160:t=q:w=1.0:g=3.5"),              # 11
    ("Interviewer1", "af_bella",   0.98, 0.26, "equalizer=f=3200:t=q:w=1.2:g=3.0"),             # 12
    ("Interviewer2", "af_heart",   1.00, 0.22, "equalizer=f=2800:t=q:w=1.2:g=2.5"),             # 13
    ("Marcus",       "am_fenrir",  0.92, 0.26, "equalizer=f=160:t=q:w=1.0:g=3.5"),              # 14
    ("Marcus",       "am_fenrir",  0.92, 0.40, "equalizer=f=160:t=q:w=1.0:g=3.5"),              # 15
]

EMPHASIS_WORDS = {
    "adopt", "me?!", "five", "full-stack.", "four", "ten", "million", "script!", "him?", "pizza."
}


def apply_caps_emphasis(words):
    """Apply ALL-CAPS emphasis on key punchline words in-place."""
    for i, w in enumerate(words):
        raw = w["word"]
        low = raw.lower()
        if low in EMPHASIS_WORDS:
            w["word"] = raw.upper()
        if low == "adopt" and i + 1 < len(words) and words[i + 1]["word"].lower().startswith("me"):
            w["word"] = raw.upper()
            words[i + 1]["word"] = words[i + 1]["word"].upper()
        if low == "hire" and i + 1 < len(words) and words[i + 1]["word"].lower() == "him?":
            w["word"] = raw.upper()
            words[i + 1]["word"] = words[i + 1]["word"].upper()
    return words


def apply_eq(waveform, rate, eq_filter):
    if not eq_filter:
        return waveform
    import numpy as np
    res = subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(rate), "-ac", "1",
         "-i", "pipe:0", "-af", eq_filter, "-f", "f32le", "pipe:1"],
        input=waveform.astype(np.float32).tobytes(),
        capture_output=True, check=True,
    )
    return np.frombuffer(res.stdout, dtype=np.float32)


def write_captions(audio, final_line_end=None):
    words = json.loads((audio / "words.json").read_text(encoding="utf-8"))
    words = apply_caps_emphasis(words)
    (audio / "words.json").write_text(json.dumps(words, indent=2), encoding="utf-8")

    expanded = []
    for word in words:
        fragments = word["word"].replace("\u2014", " ").split()
        for j, fragment in enumerate(fragments):
            dur = (word["end"] - word["start"]) / len(fragments)
            expanded.append({
                "word": fragment,
                "start": word["start"] + j * dur,
                "end": word["start"] + (j + 1) * dur,
            })

    mw, mc, hold, margin = CAPTION_MODES["punchy_2word"]
    chunks = [part[i:i + mw] for part in chunk_words(expanded, mw, mc, hold)
              for i in range(0, len(part), mw)]

    style = "SafeCenterPop"
    events = []
    for i, chunk in enumerate(chunks):
        start = chunk[0]["start"]
        end = max(chunk[-1]["end"], start + hold)
        if i + 1 < len(chunks):
            end = min(end, chunks[i + 1][0]["start"])
        if i == len(chunks) - 1 and final_line_end is not None:
            end = max(end, final_line_end)
        text = " ".join(c["word"] for c in chunk)
        events.append(
            f"Dialogue: 0,{t_ass(start)},{t_ass(end)},{style},,0,0,0,,"
            "{\\c&H0000FFFF&\\fscx116\\fscy116\\t(0,80,\\fscx100\\fscy100)}" + text
        )

    hdr = ass_header(font="Arial Black", size=96, margin_v=margin or 560)
    hdr = hdr.replace("Style: SafeCenterPop,Arial Black,96,&H00FFFFFF,", "Style: SafeCenterPop,Arial Black,96,&H0000FFFF,")
    cuts_path = audio / "cuts.json"
    if cuts_path.exists():
        c_data = json.loads(cuts_path.read_text(encoding="utf-8"))
        t_open_end = c_data["cuts"][1]["t0"]
        banner_bg = (
            f"Dialogue: 1,{t_ass(0)},{t_ass(t_open_end)},SafeCenterPop,,0,0,0,,"
            r"{\an7\pos(90,100)\bord0\shad0\1c&H241A14&\p1}m 0 0 l 900 0 900 96 0 96{\p0}"
        )
        banner_txt = (
            f"Dialogue: 2,{t_ass(0)},{t_ass(t_open_end)},SafeCenterPop,,0,0,0,,"
            r"{\an5\pos(540,148)\fnArial Black\fs44\bord4\shad0\1c&H00FFFF&}BLOXCORP \u2014 JOB INTERVIEW"
        ).replace(r"\u2014", "—")
        events = [banner_bg, banner_txt] + events
    (audio / "subs.ass").write_text(hdr + "\n".join(events) + "\n", encoding="utf-8")


def anchor_onsets(words, segments, cuts):
    index = 0
    for segment, cut in zip(segments, cuts, strict=True):
        first = words[index]
        start = round(cut["speech_start"], 4)
        if first["start"] - start > 0.12 or first["end"] <= first["start"]:
            first["start"] = start
            first["end"] = max(first["end"], start + 0.13)
        index += len(segment["text"].replace("\u2014", " ").replace('"', '').split())
    assert index == len(words), f"word count mismatch: {index} vs {len(words)}"
    return words


def trim_edges(waveform, rate):
    import numpy as np
    hop = rate // 100
    blocks = np.pad(waveform, (0, (-len(waveform)) % hop)).reshape(-1, hop)
    active = np.flatnonzero(np.sqrt(np.mean(blocks ** 2, axis=1)) >= 0.002)
    if not len(active):
        raise ValueError("Kokoro emitted a silent take")
    return waveform[max(0, active[0] - 3) * hop:min(len(waveform), (active[-1] + 3) * hop)]


def main():
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    sys.path.insert(0, str(v7.parent / ".kokoro_deps"))
    import numpy as np
    from kokoro import KPipeline
    import soundfile as sf

    audio = ep / "audio"
    audio.mkdir(parents=True, exist_ok=True)
    pipe = KPipeline(lang_code="a")
    rate = 24000

    story = yaml.safe_load((ep / "story.yaml").read_text(encoding="utf-8-sig"))
    segments = [
        {"beat": i, "speaker": CAST_SPEC[i][0], "text": b["line"], "raw_line": b["line"]}
        for i, b in enumerate(story["beats"])
    ]
    source = " ".join(seg["text"] for seg in segments)
    (audio / "narration.txt").write_text(source + "\n", encoding="utf-8")

    takes, cuts, cursor = [], [], 0
    for seg, (role, voice, speed, pause, eq) in zip(segments, CAST_SPEC, strict=True):
        seg.update(voice=voice, speed=speed, pause_before=pause)
        clips = [
            trim_edges(take.audio.detach().cpu().numpy().reshape(-1), rate)
            for take in pipe(seg["text"].replace("\u2014", ", "), voice=voice, speed=speed)
        ]
        voiced = apply_eq(np.concatenate(clips).astype(np.float32), rate, eq)
        cut = cursor / rate
        gap = round(pause * rate)
        speech = (cursor + gap) / rate
        takes.extend((np.zeros(gap, dtype=np.float32), voiced))
        cursor += gap + len(voiced)
        cuts.append({
            "beat": seg["beat"],
            "speaker": role,
            "t0": cut,
            "frame": round(cut * 24),
            "speech_start": speech,
            "speech_end": cursor / rate,
        })

    tail_sec = 0.70
    duration_frames = int(np.ceil((cursor / rate + tail_sec) * 24))
    takes.append(np.zeros(round(duration_frames * rate / 24) - cursor, dtype=np.float32))

    with tempfile.TemporaryDirectory() as temp:
        wav = Path(temp) / "voice.wav"
        sf.write(wav, np.concatenate(takes), rate)
        voice_path = audio / "voice.mp3"
        subprocess.run([
            "ffmpeg", "-y", "-loglevel", "error", "-i", str(wav),
            "-c:a", "libmp3lame", "-q:a", "2", str(voice_path)
        ], check=True)

    raw = word_timestamps(voice_path)
    raw_txt = " ".join(w["word"] for w in raw)
    (audio / "raw_transcript.txt").write_text(raw_txt, encoding="utf-8")
    words = anchor_onsets(script_lock(raw, source.replace("\u2014", " ")), segments, cuts)

    for dest in (audio, ep):
        (dest / "words.json").write_text(json.dumps(words, indent=2), encoding="utf-8")
        (dest / "narration_segments.json").write_text(json.dumps(segments, indent=2), encoding="utf-8")

    data = {
        "fps": 24,
        "duration_sec": duration_frames / 24,
        "end_frame": duration_frames - 1,
        "cuts": cuts,
    }
    (audio / "cuts.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    write_captions(audio, cuts[-1]["speech_end"])
    write_mouth_json(ep)
    print(f"AUDIO_OK duration={data['duration_sec']:.2f}s frames={duration_frames} lines={len(cuts)}")
    print(f"RAW_TRANSCRIPT: {raw_txt}")


if __name__ == "__main__":
    main()
