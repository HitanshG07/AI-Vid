"""Synthesize and align the episode at the natural length of the Kokoro takes."""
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
from voice_subs import ass_header, chunk_words, colorize_chunk, t_ass, CAPTION_MODES, word_timestamps, script_lock

def write_captions(audio, final_line_end=None):
    words = json.loads((audio/"words.json").read_text(encoding="utf-8"))
    expanded = []
    for word in words:
        fragments = word["word"].replace("\u2014"," ").split()
        for j,fragment in enumerate(fragments):
            dur = (word["end"]-word["start"])/len(fragments)
            expanded.append({"word":fragment,"start":word["start"]+j*dur,
                             "end":word["start"]+(j+1)*dur})
    mw, mc, hold, margin = CAPTION_MODES["punchy_2word"]
    # The standard chunker can merge a short singleton into a full card.
    chunks = [part[i:i+mw] for part in chunk_words(expanded,mw,mc,hold)
              for i in range(0,len(part),mw)]
    if [word["word"].lower() for word in expanded[-2:]] == ["rare","badge?"]:
        chunks = [[word for word in chunk if word["start"] < expanded[-2]["start"]]
                  for chunk in chunks]
        chunks = [chunk for chunk in chunks if chunk] + [expanded[-2:]]
    style = "SafeCenterPop"
    events = []
    for i,chunk in enumerate(chunks):
        start = chunk[0]["start"]
        end = max(chunk[-1]["end"],start+hold)
        if i+1 < len(chunks):
            end = min(end,chunks[i+1][0]["start"])
        if i == len(chunks)-1 and final_line_end is not None:
            end = max(end,final_line_end)
        text = colorize_chunk(chunk,style)
        events.append(f"Dialogue: 0,{t_ass(start)},{t_ass(end)},{style},,0,0,0,,"
                      "{\\fscx116\\fscy116\\t(0,80,\\fscx100\\fscy100)}"+text)
    (audio/"subs.ass").write_text(ass_header(margin_v=margin or 560)+"\n".join(events)+"\n",
                                 encoding="utf-8")

def anchor_onsets(words,segments,cuts):
    """Use known splice onsets where Whisper overestimates a beat's first word."""
    index = 0
    for segment,cut in zip(segments,cuts,strict=True):
        first = words[index]
        start = round(cut["speech_start"],4)
        if first["start"] - start > .12 or first["end"] <= first["start"]:
            first["start"] = start
            first["end"] = max(first["end"],start+.13)
        index += len(segment["text"].replace('"','').split())
    assert index == len(words)
    return words


def trim_edges(waveform, rate):
    """Remove quiet clip edges while retaining a short consonant guard."""
    import numpy as np

    hop = rate // 100
    blocks = np.pad(waveform, (0, (-len(waveform)) % hop)).reshape(-1, hop)
    active = np.flatnonzero(np.sqrt(np.mean(blocks**2, axis=1)) >= .002)
    if not len(active):
        raise ValueError("Kokoro emitted a silent take")
    return waveform[max(0, active[0]-2)*hop:min(len(waveform), (active[-1]+3)*hop)]


def main():
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    sys.path.insert(0,str(v7.parent/".kokoro_deps"))
    import numpy as np
    from kokoro import KPipeline
    import soundfile as sf

    audio = ep/"audio"
    pipe = KPipeline(lang_code="a")
    rate = 24000
    delivery_multiplier = 1.235
    speeds = (1.05,.97,.98,.90,1.08,1.04,1.06,1.06,1.08,.92,.86)
    pauses = (0,.30,.25,.20,.32,.25,.20,.20,.35,.35,.30)
    spec = [("am_michael" if i in (3,6) else "am_fenrir",speed,pauses[i])
            for i,speed in enumerate(speeds)]
    story = yaml.safe_load((ep/"story.yaml").read_text(encoding="utf-8-sig"))
    segments = [{"beat":i+1,"speaker":b.get("speaker","narrator"),
                 "text":b["line"],"raw_line":b["line"]}
                for i,b in enumerate(story["beats"])]
    source = " ".join(seg["text"] for seg in segments)
    (audio/"narration.txt").write_text(source+"\n",encoding="utf-8")
    takes, cuts, cursor = [], [], 0
    for seg,(voice,speed,pause) in zip(segments,spec,strict=True):
        pace = 1.0 if seg["beat"] in (1,4) else delivery_multiplier
        seg.update(voice=voice,speed=speed*pace,pause_before=pause)
        clips = [trim_edges(take.audio.detach().cpu().numpy().reshape(-1),rate)
                                   for text, tempo in (
                                       [(seg["text"].split(" My Leave")[0],speed),
                                        ("My Leave"+seg["text"].split(" My Leave")[1],.94)]
                                       if seg["beat"] == 9 else [(seg["text"],speed)]
                                   )
                                   for take in pipe(text,voice=voice,speed=tempo*pace)]
        waveform = np.concatenate(clips)
        voiced = waveform.astype(np.float32)
        if seg["beat"] == 11:
            chain = ("asetrate=19680,aresample=24000,atempo=1.12,"
                     "aecho=0.8:0.85:40|85:0.30|0.15")
            result = subprocess.run(["ffmpeg","-v","error","-f","f32le","-ar","24000","-ac","1",
                                     "-i","pipe:0","-af",chain,"-f","f32le","pipe:1"],
                                    input=voiced.tobytes(),capture_output=True,check=True)
            voiced = np.frombuffer(result.stdout,dtype=np.float32)
        cut = cursor/rate
        gap = round(pause*rate)
        speech = (cursor+gap)/rate
        takes.extend((np.zeros(gap,dtype=np.float32),voiced))
        cursor += gap + len(voiced)
        cuts.append({"beat":seg["beat"],"t0":cut,"frame":round(cut*24),
                     "speech_start":speech,"speech_end":cursor/rate})
    duration_frames = int(np.ceil((cursor/rate+.70)*24))
    takes.append(np.zeros(round(duration_frames*rate/24)-cursor,dtype=np.float32))
    with tempfile.TemporaryDirectory() as temp:
        wav = Path(temp)/"voice.wav"
        sf.write(wav,np.concatenate(takes),rate)
        voice_path = audio/"voice.mp3"
        subprocess.run(["ffmpeg","-y","-loglevel","error","-i",str(wav),
                        "-c:a","libmp3lame","-q:a","2",str(voice_path)],check=True)

    raw = word_timestamps(voice_path)

    words = anchor_onsets(script_lock(raw,source),segments,cuts)
    (audio/"raw_transcript.txt").write_text(" ".join(w["word"] for w in raw),encoding="utf-8")
    for dest in (audio,ep):
        (dest/"words.json").write_text(json.dumps(words,indent=2),encoding="utf-8")
        (dest/"narration_segments.json").write_text(json.dumps(segments,indent=2),encoding="utf-8")
    write_captions(audio,cuts[-1]["speech_end"])
    write_mouth_json(ep)
    data = {"fps":24,"duration_sec":duration_frames/24,
            "end_frame":duration_frames-1,"cuts":cuts}
    (audio/"cuts.json").write_text(json.dumps(data,indent=2),encoding="utf-8")
    print(data)

if __name__ == "__main__":
    main()
