"""Stage 6/7 (normal Python, not Blender):
    python scripts/04_render.py gate     -> engine.qa_gate (0 issues required)
    python scripts/04_render.py qa       -> qa_stills/contact_sheet.png
    python scripts/04_render.py preview  -> output/preview.mp4
    python scripts/04_render.py final    -> output/final_<ep>.mp4 + thumbnail.jpg (frames purged)
"""
import sys
from pathlib import Path

EP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(EP.parent.parent / "blender_v7"))   # stories/<ep> -> AI-Vid/blender_v7
from engine import render_helpers as rh  # noqa: E402

mode = sys.argv[1] if len(sys.argv) > 1 else "qa"
blend = EP / "scene.blend"
if mode == "gate":
    lines = rh.run_gate(blend, EP / "qa_stills")
    print("GATE_PASS: 0 issues", lines)
elif mode == "qa":
    print(rh.render_qa_stills(blend, None, EP / "qa_stills"))
elif mode == "preview":
    (EP / "output").mkdir(exist_ok=True)
    print(f"preview in {rh.render_preview(blend, EP / 'output' / 'preview.mp4'):.0f}s")
else:
    print(rh.render_final_and_composite(blend, EP, bgm_mood=sys.argv[2] if len(sys.argv) > 2 else "mystery"))
