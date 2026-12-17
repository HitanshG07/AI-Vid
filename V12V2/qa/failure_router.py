"""Route every QA failure to the file that owns the fix.

  python V12V2/qa/failure_router.py <episode_dir>   -> prints groups, writes <ep>/qa/routed.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

OWNERS = {
    "L1": ["engine/layers/layer_timing_camera.py", "engine/camera_presets.py"],
    "L2": ["engine/layers/layer_rig_anim.py", "engine/anim_library_v12.py", "engine/gltf_r6_rig_v12.py"],
    "L3": ["engine/layers/layer_set_lighting.py", "engine/set_dressing_kit.py"],
    "L4": ["engine/layers/layer_vfx_props.py", "engine/vfx_presets.py", "engine/hero_props_v12.py"],
    "audio": ["engine/audio_master_v12.py"],
    "export": ["engine/export_v12_glb.py", "engine/blender_compat.py"],
    "render": ["v12_renderer/render_v12.mjs", "v12_renderer/viewer.js"],
    "calibration": ["calibration/run_calibration.py", "v12_renderer/viewer.js"],
    "story": ["story.json"],
}


def collect(ep: Path) -> list:
    srcs = {"stage0": ep / "qa" / "stage0.json", "stage1": ep / "qa" / "stage1.json",
            "stage3": ep / "qa" / "stage3.json", "build": ep / "build" / "build_report.json",
            "calibration": Path(__file__).resolve().parents[1] / "calibration" / "calibration.json"}
    out = []
    for name, p in srcs.items():
        if not p.exists():
            continue
        for f in json.loads(p.read_text(encoding="utf-8")).get("failures", []):
            out.append({**f, "source": name, "layer": f.get("layer", "calibration" if name == "calibration" else "story")})
    return out


def route(ep: Path) -> dict:
    groups = {}
    for f in collect(ep):
        groups.setdefault(f["layer"], {"files": OWNERS.get(f["layer"], ["?"]), "failures": []})["failures"].append(f)
    return groups


if __name__ == "__main__":
    ep = Path(sys.argv[1]).resolve()
    g = route(ep)
    (ep / "qa").mkdir(exist_ok=True)
    (ep / "qa" / "routed.json").write_text(json.dumps(g, indent=1), encoding="utf-8")
    if not g:
        print("ROUTER: 0 failures")
    for layer, v in g.items():
        print(f"[{layer}] -> {', '.join(v['files'])}  ({len(v['failures'])})")
        for f in v["failures"]:
            print(f"    {f['source']}: {f.get('check')} {f.get('detail', f.get('value', ''))}")
    sys.exit(1 if g else 0)
