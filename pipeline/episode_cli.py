"""V10 end-to-end runner (stops at the first failing stage; never uploads):
    python pipeline/episode_cli.py stories/<dir> [--from STEP]
Steps: stage0 audio compile scene stage1 stage2 render thumb finish stage3 receipt
Upload is a separate owner command after "approve": python pipeline/upload_queue.py --approve <id> --episode <id>."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = str(ROOT / "venvs" / "audio_cpu" / "Scripts" / "python.exe")
BL = str(ROOT / "tools" / "blender-5.2.5" / "blender.exe")


def steps(d):
    c, q, b = str(d / "compiled.json"), str(d / "qa"), str(d / "scene.blend")
    return [
        ("stage0", [PY, "pipeline/stage0_story_lint.py", str(d)]),
        ("audio", [PY, "audio/00_audio.py", str(d)]),
        ("compile", [PY, "pipeline/01_compile_story.py", str(d)]),
        ("scene", [BL, "--gpu-backend", "opengl", "-b", "--factory-startup", "--python-exit-code", "1", "--python",
                   "engine/scene_builder.py", "--", c, b]),
        ("stage1", [BL, "-b", b, "--python", "pipeline/stage1_asset_preflight.py", "--", q]),
        ("stage2", [BL, "--gpu-backend", "opengl", "-b", b, "--python", "engine/qa_gate.py", "--", c, q]),
        ("render", [PY, "pipeline/render_episode.py", str(d)]),
        ("thumb", [PY, "pipeline/thumbnail.py", str(d)]),
        ("finish", [PY, "pipeline/finish_video.py", str(d)]),
        ("stage3", [PY, "pipeline/stage3_pixel_audio_qa.py", str(d)]),
        ("receipt", [PY, "pipeline/qa_receipt.py", "sign", str(d)]),
    ]


def main():
    d = Path(sys.argv[1]).resolve()
    start = sys.argv[sys.argv.index("--from") + 1] if "--from" in sys.argv else None
    go = start is None
    for name, cmd in steps(d):
        go = go or name == start
        if not go:
            continue
        print(f"== {name}", flush=True)
        r = subprocess.run(cmd, cwd=ROOT)
        if r.returncode:
            sys.exit(f"EPISODE_STOP at {name} (exit {r.returncode}) - fix and rerun with --from {name}")
    print(f"EPISODE_READY {d.name}: awaiting owner review (Checkpoint c). No upload performed.")


if __name__ == "__main__":
    main()
