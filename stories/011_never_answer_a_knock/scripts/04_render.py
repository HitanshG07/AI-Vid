"""Stage 6/7 (normal Python, not Blender):
    python scripts/04_render.py qa       -> qa_stills/contact_sheet.png + stage3_world_check.png
    python scripts/04_render.py preview  -> output/preview.mp4
    python scripts/04_render.py final    -> output/final_<ep>.mp4 + clean un-subtitled thumbnail.jpg
"""
import json
import sys
from pathlib import Path

EP = Path(__file__).resolve().parent.parent
ROOT = EP.parent.parent
sys.path.insert(0, str(EP.parent.parent / "blender_v7"))
from engine import render_helpers as rh  # noqa: E402

mode = sys.argv[1] if len(sys.argv) > 1 else "qa"
blend = EP / "scene.blend"
if mode == "qa":
    sheet = rh.render_qa_stills(blend, None, EP / "qa_stills")
    print(sheet)
elif mode == "preview":
    (EP / "output").mkdir(exist_ok=True)
    print(f"preview in {rh.render_preview(blend, EP / 'output' / 'preview.mp4'):.0f}s")
else:
    final_mp4, info = rh.render_final_and_composite(blend, EP, bgm_mood=sys.argv[2] if len(sys.argv) > 2 else "mystery")
    # Clean un-subtitled thumbnail directly from Shot 19 glowing red-eyes Blender frame (no captions/progress bar)
    plan = json.loads((EP / "qa_stills" / "shot_plan.json").read_text()) if (EP / "qa_stills" / "shot_plan.json").exists() else rh.shot_plan(blend, EP / "output")
    s19 = next((s for s in plan if s["shot"] == 19), None)
    thumb_fr = (s19["start"] + s19["end"]) // 2 if s19 else 980
    rh._blender(blend, mode="frames", out=str(EP / "output"), pct=100, samples=16, frames=[thumb_fr])
    raw_thumb = EP / "output" / f"f{thumb_fr:05d}.png"
    sys.path.insert(0, str(ROOT / "pipeline"))
    import make_thumbnail as mt  # noqa: E402
    from PIL import Image  # noqa: E402
    img = mt.grade(Image.open(raw_thumb).convert("RGB"))
    img = mt.draw_headline(img, [("NEVER", False), ("ANSWER", False), ("AFTER", True), ("MIDNIGHT", True)])
    thumb = EP / "output" / "thumbnail.jpg"
    img.save(thumb, quality=92, optimize=True)
    raw_thumb.unlink(missing_ok=True)
    print(f"FINAL: {final_mp4} | {info} | THUMB: {thumb}")
