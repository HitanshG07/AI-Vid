"""Re-cut Ep 1 shot durations to audio/words.json (run after build_ep01_audio.py changes the voice timing).

Each shot starts at an anchor word (n-th occurrence) + offset; the last spoken shot holds 0.6 s after "back." and the
title card adds 1.6 s.  python stories/stillpoint_ep01_pier9/scripts/sync_ep01_shots.py
"""
import json
from pathlib import Path

EP = Path(__file__).resolve().parents[1]
words = json.loads((EP / "audio" / "words.json").read_text(encoding="utf-8"))
clips = {c["clip"]: c for c in json.loads((EP / "audio" / "timeline.json").read_text(encoding="utf-8"))}
clip = lambda n, edge="start", off=0.0: clips[n][edge] + off

def at(word, n=1, edge="start", off=0.0):
    hits = [w for w in words if w["word"].strip('"').lower() == word.lower()]
    return hits[n - 1][edge] + off

# shot id -> start time (s01 starts at 0)
STARTS = {
    "s02_kova_warns": clip("kova_line_1", off=-0.05), "s03_freeze": clip("kova_line_1", "end", 0.07), "s04_rule_wide": clip("kova_vo_1", off=-0.02),
    "s05_cost": at("doesn't", 1, off=-0.2), "s06_maren_runs_in": clip("maren_01", off=-0.07), "s07_kova_defends": clip("kova_line_2", off=-0.06),
    "s08_slate_hand": clip("maren_02", off=-0.1), "s09_piece_by_piece": at("Piece", 1, off=-0.08), "s10_dad": at("think", 1, off=-0.3),
    "s11_rory_statue": clip("rory_02", off=-0.05), "s12_dead_stone": clip("maren_03", off=-0.1), "s13_monument_wide": at("Nothing", 2, off=0.2),
    "s14_eyes_wake": clip("maren_03", "end", -0.4), "s15_chimed_back": clip("kova_line_3", off=-0.07),
}
END_SPOKEN = clip("kova_line_3", "end", 0.6)
TITLE = 1.6

p = EP / "story.json"
s = json.loads(p.read_text(encoding="utf-8"))
ids = [x["id"] for x in s["shots"]]
for i, sh in enumerate(s["shots"]):
    if sh["id"] == "s16_title_card":
        sh["dur"] = TITLE; continue
    t0 = 0.0 if i == 0 else STARTS[sh["id"]]
    t1 = STARTS.get(ids[i + 1], END_SPOKEN) if ids[i + 1] != "s16_title_card" else END_SPOKEN
    sh["dur"] = round(t1 - t0, 3)
    for h in sh.get("held_props", []):          # props with no hold_at just hang/sit: drop_at pinned to the shot end
        if "hold_at" not in h: h["drop_at"] = sh["dur"]
p.write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding="utf-8")
print("total", round(sum(x["dur"] for x in s["shots"]), 3), [(x["id"], x["dur"]) for x in s["shots"]])
