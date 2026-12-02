"""Package and verify the exact episode review files."""

import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

EP = Path(__file__).resolve().parents[1]
scene_mtime = (EP / "scene.blend").stat().st_mtime
for name in ("qa_stills/qa_gate.json", "qa_stills/contact_sheet.png", "output/thumbnail.jpg"):
    if (EP / name).stat().st_mtime < scene_mtime:
        raise SystemExit(f"Regenerate {name} for the current scene.")
gate = json.loads((EP / "qa_stills" / "qa_gate.json").read_text())
if gate["count"]:
    raise SystemExit(f"Scene gate reports {gate['count']} issues.")

files = [
    "output/thumbnail.jpg",
    "qa_stills/contact_sheet.png", "qa_stills/qa_gate.json", "qa_stills/shot_plan.json",
    "audio/raw_transcript.txt", "audio/narration.txt", "audio/cuts.json",
    "audio/subs.ass", "audio/voice.mp3", "HANDOFF.md",
    *(path.relative_to(EP).as_posix() for path in sorted((EP / "scripts").glob("*.py"))),
]
output = EP / "ep016_audit_pack.zip"
staging = output.with_suffix(".tmp")
with ZipFile(staging, "w", ZIP_DEFLATED, compresslevel=8) as archive:
    for name in files:
        archive.write(EP / name, name)
with ZipFile(staging) as archive:
    if archive.namelist() != files or archive.testzip() is not None:
        raise SystemExit("Audit ZIP failed its content check.")
if staging.stat().st_size >= 35_000_000:
    raise SystemExit("Audit ZIP exceeds 35 MB.")
staging.replace(output)
print(f"{output} ({output.stat().st_size / 1_000_000:.2f} MB, {len(files)} entries)")
