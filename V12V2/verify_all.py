"""One-command V12V2 self-check (Windows 11 + RTX 4060, or any machine with the toolchain):

  venvs/audio_cpu/Scripts/python.exe V12V2/verify_all.py [episode_dir] [--full] [--no-calib] [--audio]
          [--blender tools/blender-5.2.5/blender.exe]

Steps: unit tests -> (audio) -> Stage 0 -> Blender build -> gate05 render -> Stage 1 -> audit sheet ->
calibration (Cycles vs WebGL) -> (--full: 1080x1920 master + Stage 3 + thumbnail) -> routed failures.
Writes <episode>/qa/verify_report.json. Exit 1 if any gate fails. Never weakens a gate: thresholds live in the gates.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
PY = sys.executable


def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


BLENDER = str(REPO / arg("--blender", "tools/blender-5.2.5/blender.exe"))
pos = [a for a in sys.argv[1:] if not a.startswith("--") and a != arg("--blender")]
EP = Path(pos[0]).resolve() if pos else ROOT / "showcase" / "bus_stop_street"
STEPS = []


def run(name, cmd, cwd=REPO, required=True, timeout=3600):
    t = time.time()
    print(f"\n=== {name}\n$ {' '.join(map(str, cmd))}", flush=True)
    r = subprocess.run([str(c) for c in cmd], cwd=cwd, capture_output=True, text=True, timeout=timeout)
    tail = "\n".join((r.stdout + r.stderr).strip().splitlines()[-12:])
    print(tail)
    ok = r.returncode == 0
    STEPS.append({"step": name, "ok": ok, "sec": round(time.time() - t, 1), "required": required, "tail": tail[-1500:]})
    return ok


def blender(script, *a, blend=None):
    cmd = [BLENDER, "-b"] + ([blend] if blend else ["--factory-startup"]) + ["--gpu-backend", "opengl",
                                                                          "--python-exit-code", "1", "--python",
                                                                          script, "--"] + list(a)
    return cmd


def main():
    for stale in ("stage0.json", "stage1.json", "stage3.json", "routed.json", "verify_report.json"):
        (EP / "qa" / stale).unlink(missing_ok=True)          # never route yesterday's failures
    tests = ROOT / "tests"
    if tests.exists() and any(tests.glob("test_*.py")):
        run("unit tests", [PY, "-m", "pytest", "-q", str(tests)])
    audio = ROOT / "engine" / "audio_master_v12.py"
    if "--audio" in sys.argv or not (EP / "audio" / "words.json").exists():
        run("audio vo + words", [PY, audio, "vo", EP])
    run("stage0 lint (story)", [PY, ROOT / "qa" / "stage0_lint.py", EP, "--no-audio"])
    run("blender build", blender(ROOT / "engine" / "build_episode.py", EP))
    rep = json.loads((EP / "build" / "build_report.json").read_text())
    STEPS[-1]["ok"] = STEPS[-1]["ok"] and not rep["failures"] and rep["glb_ok"]
    run("audio mix (footfall foley) + captions", [PY, audio, "mix", EP])
    run("captions", [PY, audio, "captions", EP])
    run("stage0 lint (+loudness)", [PY, ROOT / "qa" / "stage0_lint.py", EP])
    run("render gate05", ["node", "render_v12.mjs", "--build", EP / "build", "--mode", "gate05"], cwd=ROOT / "v12_renderer")
    run("stage1 geometry", blender(ROOT / "qa" / "stage1_geometry_qa.py", EP, "--exit", blend=EP / "build" / "scene.blend"))
    if (ROOT / "qa" / "gate05_audit_sheet.py").exists():
        run("gate05 audit sheet", [PY, ROOT / "qa" / "gate05_audit_sheet.py", EP])
    if "--no-calib" not in sys.argv and (ROOT / "calibration" / "run_calibration.py").exists():
        run("calibration", [PY, ROOT / "calibration" / "run_calibration.py"], timeout=5400)
    if "--full" in sys.argv:
        run("render full master", ["node", "render_v12.mjs", "--build", EP / "build", "--mode", "full"],
            cwd=ROOT / "v12_renderer", timeout=5400)
        if (ROOT / "qa" / "stage3_final_qa.py").exists():
            run("stage3 final", [PY, ROOT / "qa" / "stage3_final_qa.py", EP])
        if (ROOT / "tools" / "make_thumbnail_v12.py").exists():
            run("thumbnail", [PY, ROOT / "tools" / "make_thumbnail_v12.py", EP], required=False)
    if (ROOT / "qa" / "failure_router.py").exists():
        run("failure router", [PY, ROOT / "qa" / "failure_router.py", EP], required=False)
    timing = {}
    for mode in ("gate05", "full"):
        p = EP / "build" / f"render_report_{mode}.json"
        if p.exists():
            r = json.loads(p.read_text())
            timing[mode] = {"render_s": r.get("render_s"), "frames": r.get("frames"), "gpu": r.get("gpu")}
    ok = all(s["ok"] for s in STEPS if s["required"])
    out = {"episode": str(EP), "pass": ok, "steps": STEPS, "render_timing": timing,
           "glb_mb": round(rep["glb_bytes"] / 1e6, 2), "duration_s": rep["duration"]}
    (EP / "qa").mkdir(exist_ok=True)
    (EP / "qa" / "verify_report.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("\n" + "\n".join(f"{'PASS' if s['ok'] else 'FAIL'}  {s['step']:<28} {s['sec']:>7}s" for s in STEPS))
    print("VERIFY_ALL", "PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
