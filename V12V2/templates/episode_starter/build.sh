#!/bin/sh
# V12V2 episode pipeline up to the Gate-0.5 HARD STOP. Run from the repo root:
#   sh V12V2/templates/episode_starter/build.sh stories/<ID>_<slug>
set -e
EP="$(cd "$1" && pwd)"
BL=tools/blender-5.2.5/blender.exe
PYA=venvs/audio_cpu/Scripts/python.exe
echo "== audio";  "$PYA" V12V2/engine/audio_master_v12.py all "$EP"
echo "== stage0"; python V12V2/qa/stage0_lint.py "$EP"
echo "== build";  "$BL" -b --factory-startup --gpu-backend opengl --python V12V2/engine/build_episode.py -- "$EP"
echo "== gate05"; (cd V12V2/v12_renderer && node render_v12.mjs --build "$EP/build" --mode gate05)
echo "== stage1"; "$BL" -b "$EP/build/scene.blend" --gpu-backend opengl --python V12V2/qa/stage1_geometry_qa.py -- "$EP" --exit
echo "== audit";  "$PYA" V12V2/qa/gate05_audit_sheet.py "$EP"
echo "HARD STOP: review $EP/qa/audit.jpg + $EP/build/gate05.mp4 and get owner approval before --mode full."
