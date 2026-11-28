"""Check every frame, render contact sheet and export the approved review files."""
import json

import sys
from pathlib import Path

EP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EP.parent.parent / "blender_v7"))

from engine import render_helpers as rh

def main():
    blend = EP / "scene.blend"
    qa = EP / "qa_stills"
    mode = sys.argv[1] if len(sys.argv) > 1 else "qa"
    if mode == "gate":
        rh.run_gate(blend,qa)
    elif mode == "qa":
        print(rh.render_qa_stills(blend,None,qa))
    elif mode == "final":
        if not (qa/"contact_sheet.png").is_file():
            raise RuntimeError("Render and review the QA contact sheet before exporting.")
        from retro_score import write_score
        sys.path.insert(0,str(EP.parents[1]/"pipeline"))
        import finish_video
        score = EP/"audio"/"midnight_diner.wav"
        edit = json.loads((EP/"audio"/"cuts.json").read_text(encoding="utf-8"))
        write_score(score,edit["duration_sec"],edit["cuts"][3]["t0"])
        load_config = finish_video.load_config

        def episode_mix(*args,**kwargs):
            cfg = load_config(*args,**kwargs)
            cfg["audio"]["bgm_moods"]["midnight_diner"] = str(score)
            return cfg

        finish_video.load_config = episode_mix
        beats_path = EP / "beats.json"
        original = beats_path.read_bytes()
        beats = json.loads(original)
        plan = rh.shot_plan(blend,qa)
        cues = (
            (1, 39, "tick"),
            (2, 17, "thud"), (2, 21, "railing_snap"), (3, 0, "heartbeat"),
            (4, 15, "glass_clink"), (7, 0, "ding"), (7, 13, "heartbeat_fast"),
            (8, 6, "rope_creak"), (8, 19, "footsteps_wood"),
            (10, -12, "bell_clang_loud"), (10, 14, "thud"),
            (11, round(edit["cuts"][9]["speech_end"]*24)-plan[11]["start"], "drone_smash")
        )
        beats["beats"] += [{"start":(plan[shot]["start"]+offset)/24,"sfx":sound}
                           for shot,offset,sound in cues]
        thumbnail = EP/"output"/"thumbnail.jpg"
        original_thumbnail = thumbnail.read_bytes()
        try:
            beats_path.write_text(json.dumps(beats),encoding="utf-8")
            final, info = rh.render_final_and_composite(blend,EP,bgm_mood="midnight_diner")
        finally:
            beats_path.write_bytes(original)
            thumbnail.write_bytes(original_thumbnail)
            finish_video.load_config = load_config
        target = EP/"output"/"final_012.mp4"
        final.replace(target)
        print(target,info,flush=True)
    else:
        raise SystemExit("Expected gate, qa or final")

if __name__ == "__main__":
    main()
