"""Run V7 QA and export the 24 fps episode with its episode-local HUD and score."""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

EP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EP.parents[1]/"blender_v7"))
sys.path.insert(0, str(EP.parents[1]/"pipeline"))
from engine import render_helpers as rh
from voice_subs import t_ass

BLEND = EP/"scene.blend"
QA = EP/"qa_stills"
AUDIO = EP/"audio"
OUT = EP/"output"


def make_overlay(cuts):
    ass = (AUDIO/"subs.ass").read_text(encoding="utf-8")
    rows = []
    def event(start, end, content, layer=2):
        rows.append(f"Dialogue: {layer},{t_ass(start)},{t_ass(end)},SafeCenterPop,,0,0,0,,{content}")
    def label(start, end, x, y, value, size=43, color="FFFFFF"):
        event(start,end,rf"{{\an5\pos({x},{y})\fnArial\fs{size}\bord4\shad0\1c&H{color}&}}"+value)
    def panel(start, end, x, y, w, h, color):
        event(start,end,rf"{{\an7\pos({x},{y})\bord0\shad0\1c&H{color}&\p1}}m 0 0 l {w} 0 {w} {h} 0 {h}{{\p0}}",1)
    words = json.loads((AUDIO/"words.json").read_text(encoding="utf-8"))
    def onset(token):
        return next(w["start"] for w in words if w["word"].strip(".,!?").lower() == token)

    # Use the occurrence inside the barrier scene, after the earlier "my avatar."
    leave_start = next(w["start"] for w in words
                       if w["start"] >= cuts[8]["t0"] and w["word"].lower() == "my")
    vanish = round(onset("disappeared")*24)/24
    panel(leave_start,vanish,170,165,740,250,"22232B")
    panel(leave_start,vanish,170,165,740,7,"555969")
    label(leave_start,vanish,540,224,"ESCAPE MENU",53)
    panel(leave_start,vanish,222,275,636,104,"201DBF")
    label(leave_start,vanish,540,327,"Leave Game",54)
    flash_end = vanish+1/24
    panel(vanish,flash_end,170,165,740,250,"2114FF")
    label(vanish,flash_end,550,327,"Leave Game",54)
    for x,y,dx,dy,w,h in (
        (184,170,-115,-70,161,32),(402,211,-24,-91,252,26),
        (700,179,116,-47,178,36),(222,281,-122,56,178,53),
        (436,279,11,118,224,47),(698,319,146,68,146,45),
        (328,371,-73,96,178,23),(615,378,68,118,194,27),
    ):
        shard = rf"{{\an7\move({x},{y},{x+dx},{y+dy})\bord0\shad0\1c&H3327FF&\fad(0,130)\p1}}"
        shard += f"m 0 0 l {w} 0 {w-15} {h} 13 {h-5}" + r"{\p0}"
        event(flash_end,flash_end+.20,shard)
    start,end = cuts[10]["speech_start"],edit["duration_sec"]
    bubble = ("m 26 0 l 744 0 b 758 0 770 12 770 26 l 770 86 "
              "b 770 100 758 112 744 112 l 412 112 380 138 388 112 26 112 "
              "b 12 112 0 100 0 86 l 0 26 b 0 12 12 0 26 0")
    event(start,end,r"{\an7\pos(155,205)\fscy76\bord0\shad0\1c&HF9F9F9&\p1}"+bubble+r"{\p0}",1)
    event(start,end,r"{\an5\pos(540,247)\fnArial\fs43\bord0\shad0\1c&H191919&}Hey traveler... want a rare badge?")
    path = AUDIO/"composite.ass"
    path.write_text(ass.rstrip()+"\n"+"\n".join(rows)+"\n",encoding="utf-8")
    return path


def make_mix(cuts, duration):
    rate = 24000
    voice,_ = sf.read(AUDIO/"voice.mp3",dtype="float32")
    t = np.arange(round(duration*rate))/rate
    tau = 2*np.pi
    env = np.minimum(1,t*6)*np.minimum(1,np.maximum(0,(duration-t)*4))
    bed = .034*(np.sin(tau*48*t + .35*np.sin(tau*.16*t))+.35*np.sin(tau*72*t))*env
    bed += .014*np.sin(tau*92*t)*(0.5+0.5*np.cos(tau*1.85*t))**6*env
    gap = cuts[10]["speech_start"]
    bed *= np.clip((gap-.30-t)*90,0,1)+np.clip((t-cuts[10]["speech_end"])*3,0,1)
    mix = bed
    mix[:min(len(voice),len(t))] += .88*voice[:len(t)]

    def cue(when, length, volume, frequencies, sweep=0):
        ix = round(when*rate)
        count = min(round(length*rate),len(t)-ix)
        if count <= 0:
            return
        dt = np.arange(count)/rate
        tone = sum(np.sin(tau*(f*dt+sweep*dt**2/2)) for f in frequencies)/len(frequencies)
        contour = np.minimum(1,dt*390)*np.exp(-5*dt/length)
        mix[ix:ix+count] += volume*tone*contour

    words = json.loads((AUDIO/"words.json").read_text(encoding="utf-8"))
    def onset(token,index):
        return next(w["start"] for w in words
                    if cuts[index]["t0"] <= w["start"] <= cuts[index]["speech_end"]
                    and w["word"].lower().strip(".,!?") == token)

    cue(onset("clicked",4),.13,.19,(630,1080,1450),-340)
    cue(onset("instantly",4),.51,.36,(170,239,291,558),1010)
    cue(onset("disappeared",8),.23,.29,(112,129,244,370),-270)
    cue((cuts[8]["frame"]+34)/24,.31,.42,(49,81,137),-32)
    cue(cuts[9]["t0"]+.14,.6,.29,(740,1164,1435))
    for idx in (7,9):
        for step in range(7):
            cue(cuts[idx]["t0"]+.21+step*(.29 if idx==7 else .44),.15,.1,(74,145,293),-80)
    cue(cuts[10]["speech_end"],.69,.38,(56,73,161,241),-24)
    path = AUDIO/"mix.wav"
    sf.write(path,np.clip(mix,-.98,.98),rate)
    return path


def check_flicker(frames):
    from PIL import Image
    plan = json.loads((QA/"shot_plan.json").read_text(encoding="utf-8"))
    shot = next(shot for shot in plan if shot["camera"].startswith("06 "))
    first = (shot["start"] + shot["end"]) // 2
    # Stationary relief shot. Sample sidewall away from the speaking mouth.
    region = (972,64,1068,370)
    crops = []
    for frame in range(first,first+5):
        with Image.open(frames/f"f{frame:05d}.png") as png:
            crops.append(np.asarray(png.crop(region),dtype=np.int16))
    delta = np.abs(np.diff(crops,axis=0))
    results = {"shot":6,"frames":[first,first+4],"region_xyxy":region,
               "mean_rgb_delta_8bit":float(delta.mean()),
               "p99_rgb_delta_8bit":float(np.percentile(delta,99))}
    (QA/"flicker_check.json").write_text(json.dumps(results,indent=2),encoding="utf-8")
    print(results,flush=True)


def review_checks():
    cuts = edit["cuts"]
    ass = make_overlay(cuts)
    make_mix(cuts,edit["duration_sec"])
    plan = json.loads((QA/"shot_plan.json").read_text(encoding="utf-8"))
    shot = next(shot for shot in plan if shot["camera"].startswith("06 "))
    first = (shot["start"]+shot["end"])//2
    barrier = round(next(w["start"] for w in json.loads((AUDIO/"words.json").read_text(encoding="utf-8")) if w["word"].lower() == "invisible")*24)+9
    loop = round((cuts[10]["speech_start"]+.72)*24)
    folder = QA/"flicker_frames"
    folder.mkdir(exist_ok=True)
    rh._blender(BLEND,mode="frames",out=str(folder),pct=100,samples=16,
                frames=[*range(first,first+5),barrier,loop])
    check_flicker(folder)
    for frame,name in ((barrier,"barrier_ui"),(loop,"loop_ui")):
        subprocess.run(["ffmpeg","-y","-v","error","-i",str(folder/f"f{frame:05d}.png"),
                        "-vf",f"setpts=PTS+{frame/24}/TB,ass={ass.name}",
                        "-frames:v","1",str(QA/f"{name}.png")],cwd=AUDIO,check=True)


def run_final():
    gate = QA/"qa_gate.json"
    if (not gate.exists() or gate.stat().st_mtime_ns < BLEND.stat().st_mtime_ns
            or json.loads(gate.read_text(encoding="utf-8"))["count"]):
        rh.run_gate(BLEND,QA)
    if not (QA/"contact_sheet.png").is_file() or (QA/"contact_sheet.png").stat().st_mtime_ns < BLEND.stat().st_mtime_ns:
        raise RuntimeError("Run shot QA before final export")
    duration = edit["duration_sec"]
    ass = make_overlay(edit["cuts"])
    mix = make_mix(edit["cuts"],duration)
    frames = OUT/"frames"
    frames.mkdir(exist_ok=True)
    rh._blender(BLEND,mode="anim",out=str(frames),pct=100,samples=16)
    check_flicker(frames)
    final = OUT/"final_013.pending.mp4"
    subprocess.run(["ffmpeg","-y","-v","error","-framerate","24","-start_number","0",
                    "-i",str(frames/"f%05d.png"),"-i",str(mix),"-frames:v",str(edit["end_frame"]+1),
                    "-vf",f"ass={ass.name}","-c:v","libx264","-preset","medium","-crf","19",
                    "-pix_fmt","yuv420p","-threads","4","-af","loudnorm=I=-14:TP=-1.5:LRA=11",
                    "-c:a","aac","-b:a","192k","-movflags","+faststart",str(final)],cwd=AUDIO,check=True)
    info = rh.probe(final)
    assert (info["w"],info["h"],info["fps"]) == (1080,1920,24),info
    assert abs(info["dur"]-duration)<.05,info
    assert abs(info["audio_dur"]-duration)<.1,info
    assert rh.mean_luma(final)>8,info
    final.replace(OUT/"final_013.mp4")
    print(info,flush=True)


edit = json.loads((AUDIO/"cuts.json").read_text(encoding="utf-8"))
if __name__ == "__main__":
    {
        "gate":lambda: print(rh.run_gate(BLEND,QA)),
        "qa":lambda: print(rh.render_qa_stills(BLEND,None,QA)),
        "checks":review_checks,
        "final":run_final,
    }[sys.argv[1]]()
