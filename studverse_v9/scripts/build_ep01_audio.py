"""
Build Episode 1 audio locally (no Colab): per-speaker edge-tts lines with word-boundary timestamps, placed inside
each shot's window at natural 1.00x pace, mixed into one voice track.

    python studverse_v9/scripts/build_ep01_audio.py [--episode ep01_the_fence]

Writes episodes/<id>/audio/: voice.mp3, words.json, speakers.json, bgm_royalty_free.mp3, checksums.json
(+ lines/ cache of the raw TTS clips). Requires edge-tts (online) and ffmpeg on PATH.
"""
import argparse, asyncio, hashlib, json, os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
VOICES = {  # distinct voice per speaker, rate +0% (natural pace)
    "niko": ("en-US-AnaNeural", "+0Hz"),          # child
    "sora": ("en-US-AriaNeural", "+0Hz"),         # young adult
    "hale": ("en-US-ChristopherNeural", "-4Hz"),  # 40s border guard
}
GAP = 0.25   # pause between lines in the same shot
LEAD = 0.3   # first line starts this long after the cut


async def tts_line(text, speaker, out_mp3):
    import edge_tts
    voice, pitch = VOICES[speaker]
    com = edge_tts.Communicate(text, voice, rate="+0%", pitch=pitch, boundary="WordBoundary")
    words = []
    with open(out_mp3, "wb") as f:
        async for chunk in com.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                s = chunk["offset"] / 1e7
                words.append({"word": chunk["text"], "start": s, "end": s + chunk["duration"] / 1e7})
    return words


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path], capture_output=True, text=True)
    return float(out.stdout.strip())


def md5(path):
    return hashlib.md5(open(path, "rb").read()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", default="ep01_the_fence")
    args = ap.parse_args()
    ep = os.path.join(ROOT, "episodes", args.episode)
    story = json.load(open(os.path.join(ep, "story.json"), encoding="utf8"))
    adir = os.path.join(ep, "audio")
    ldir = os.path.join(adir, "lines")
    os.makedirs(ldir, exist_ok=True)

    words, segments, placed = [], [], []
    last_end = 0.0
    for shot in story["shots"]:
        t = max(shot["start_s"] + LEAD, last_end + GAP)  # never overlap the previous line
        for k, d in enumerate(shot["dialogue"]):
            clip = os.path.join(ldir, f"s{shot['shot']}_{k}_{d['speaker']}.mp3")
            w = asyncio.run(tts_line(d["text"], d["speaker"], clip))
            speech = w[-1]["end"] + 0.08 if w else duration(clip)  # clips carry trailing silence; time by the last word
            if d["mode"] == "on_screen" and t + speech > shot["end_s"] - 0.1:
                print(f"[WARN] shot {shot['shot']} on-screen line {k} ({speech:.2f}s) ends after the cut", file=sys.stderr)
            for x in w:
                words.append({"word": x["word"], "start": round(t + x["start"], 3), "end": round(t + x["end"], 3), "speaker": d["speaker"], "mode": d["mode"], "shot": shot["shot"]})
            segments.append({"speaker": d["speaker"], "mode": d["mode"], "start": round(t, 3), "end": round(t + speech, 3), "shot": shot["shot"], "text": d["text"]})
            placed.append((clip, t))
            print(f"[ok] shot {shot['shot']} {d['speaker']:<4} {t:6.2f}s +{speech:4.2f}s  {d['text']}")
            last_end = t + speech
            t = last_end + GAP

    # Mix every line at its start time into one 1.00x track of exactly duration_seconds.
    voice = os.path.join(adir, "voice.mp3")
    cmd = ["ffmpeg", "-y", "-v", "error"]
    for clip, _ in placed:
        cmd += ["-i", clip]
    chains = [f"[{i}:a]aresample=48000,adelay={int(t * 1000)}|{int(t * 1000)}[l{i}]" for i, (_, t) in enumerate(placed)]
    chains.append("".join(f"[l{i}]" for i in range(len(placed))) + f"amix=inputs={len(placed)}:normalize=0,apad=whole_dur={story['duration_seconds']},atrim=0:{story['duration_seconds']}[v]")
    cmd += ["-filter_complex", ";".join(chains), "-map", "[v]", "-ac", "1", "-b:a", "192k", voice]
    subprocess.run(cmd, check=True)

    json.dump(words, open(os.path.join(adir, "words.json"), "w", encoding="utf8"), indent=1)
    json.dump(segments, open(os.path.join(adir, "speakers.json"), "w", encoding="utf8"), indent=1)
    bgm_src = os.path.join(ROOT, "assets", "sfx", "roblox-story-bg.mp3")
    bgm = os.path.join(adir, "bgm_royalty_free.mp3")
    shutil.copyfile(bgm_src, bgm)

    files = {k: os.path.relpath(os.path.join(adir, f), ROOT).replace("\\", "/") for k, f in
             (("voice", "voice.mp3"), ("words", "words.json"), ("speakers", "speakers.json"), ("bgm", "bgm_royalty_free.mp3"))}
    sums = {rel: md5(os.path.join(ROOT, rel)) for rel in files.values()}
    json.dump(sums, open(os.path.join(adir, "checksums.json"), "w"), indent=1)
    print(f"[ok] voice.mp3 {duration(voice):.2f}s, {len(words)} words, {len(segments)} lines; checksums locked")


if __name__ == "__main__":
    main()
