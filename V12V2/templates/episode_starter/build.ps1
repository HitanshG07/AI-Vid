# V12V2 episode pipeline up to the Gate-0.5 HARD STOP. Run from the repo root:
#   powershell -File V12V2/templates/episode_starter/build.ps1 stories/<ID>_<slug>
param([Parameter(Mandatory = $true)][string]$Ep)
$ErrorActionPreference = 'Stop'
$BL = 'tools/blender-5.2.5/blender.exe'; $PYA = 'venvs/audio_cpu/Scripts/python.exe'
function Step($name, [scriptblock]$cmd) { Write-Host "== $name"; & $cmd; if ($LASTEXITCODE -ne 0) { throw "$name failed ($LASTEXITCODE)" } }
$EpAbs = (Resolve-Path $Ep).Path
Step 'audio'   { & $PYA V12V2/engine/audio_master_v12.py all $EpAbs }
Step 'stage0'  { & python V12V2/qa/stage0_lint.py $EpAbs }
Step 'build'   { & $BL -b --factory-startup --gpu-backend opengl --python V12V2/engine/build_episode.py -- $EpAbs }
Step 'gate05'  { Push-Location V12V2/v12_renderer; try { & node render_v12.mjs --build "$EpAbs/build" --mode gate05 } finally { Pop-Location } }
Step 'stage1'  { & $BL -b "$EpAbs/build/scene.blend" --gpu-backend opengl --python V12V2/qa/stage1_geometry_qa.py -- $EpAbs --exit }
Step 'audit'   { & $PYA V12V2/qa/gate05_audit_sheet.py $EpAbs }
Write-Host "HARD STOP: review $EpAbs/qa/audit.jpg + $EpAbs/build/gate05.mp4 and get owner approval before --mode full."
