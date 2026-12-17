#!/bin/bash
# Download (analysis-only) + measure every Short in videos.csv. Skips ones already measured.
cd "$(dirname "$0")"
PY=../../venvs/audio_cpu/Scripts/python.exe
tail -n +2 videos.csv | cut -d, -f1 | tr -d "" | while read -r id; do
  [ -f "measure/$id/metrics.json" ] && continue
  [ -f "_raw/$id.mp4" ] || timeout 600 $PY -m yt_dlp -q --js-runtimes node --remote-components ejs:npm \
      -f "bv*[height<=1080][ext=mp4]+ba[ext=m4a]/b[height<=1080][ext=mp4]/b" --merge-output-format mp4 \
      -o "_raw/%(id)s.%(ext)s" "https://www.youtube.com/shorts/$id" >> run_all.log 2>&1 </dev/null
  if [ -f "_raw/$id.mp4" ]; then
    $PY measure.py "_raw/$id.mp4" "measure/$id" >> run_all.log 2>&1 </dev/null && echo "OK $id" || echo "MEASURE_FAIL $id"
  else echo "DL_FAIL $id"; fi
  sleep 3
done
echo ALL_DONE
