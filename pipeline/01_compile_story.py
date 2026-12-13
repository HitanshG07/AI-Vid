"""Compile a story after audio: python pipeline/01_compile_story.py stories/<dir>
Reads story.json + audio/audio_manifest.json -> compiled.json. Fails closed on format/deadzone/yaw/max-hold."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "pipeline"))
from engine.story_compiler import CompileError, compile_story  # noqa: E402
from stage0_story_lint import DEFAULT_HOLD, MAX_HOLD  # noqa: E402


def main(story_dir):
    d = Path(story_dir)
    story = json.loads((d / "story.json").read_text(encoding="utf-8"))
    audio = json.loads((d / "audio" / "audio_manifest.json").read_text(encoding="utf-8"))
    try:
        c = compile_story(story, audio)
    except CompileError as e:
        sys.exit(f"COMPILE_FAIL {e}")
    over = [(s["index"], s["type"], round(s["frames"] / 30, 2)) for s in c["shots"]
            if s["frames"] / 30 > MAX_HOLD.get(s["type"], DEFAULT_HOLD) + 0.15]   # 0.15 s = the speech tail
    if over:
        sys.exit(f"COMPILE_FAIL max hold exceeded (split these lines): {over}")
    (d / "compiled.json").write_text(json.dumps(c, indent=1), encoding="utf-8")
    print(f"COMPILE_OK {c['duration_sec']}s {len(c['shots'])} shots {c['frames']} frames")


if __name__ == "__main__":
    main(sys.argv[1])
