"""Smoke 2 timed render: blender --gpu-backend opengl -b smoke.blend -s 1 -e 300 -a, polling VRAM. Writes result json."""
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from engine import BLENDER_EXE

D = ROOT / "tools" / "smoke2"
frames = D / "frames"; frames.mkdir(parents=True, exist_ok=True)


def vram():
    return int(subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                              capture_output=True, text=True).stdout.split()[0])


base = vram()
t = time.perf_counter()
p = subprocess.Popen([BLENDER_EXE, "--gpu-backend", "opengl", "-b", str(D / "smoke.blend"), "-o", str(frames / "f####"),
                      "-F", "PNG", "-s", "1", "-e", "300", "-a"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
peak = base
while p.poll() is None:
    peak = max(peak, vram()); time.sleep(0.5)
wall = time.perf_counter() - t
n = len(list(frames.glob("f*.png")))
res = {"rc": p.returncode, "frames": n, "wall_s": round(wall, 1), "s_per_frame": round(wall / max(n, 1), 3),
       "vram_base_mb": base, "vram_peak_mb": peak, "vram_peak_delta_mb": peak - base,
       "pass_speed": wall / max(n, 1) <= 1.3, "pass_vram": peak <= 5.8 * 1024}
(D / "smoke2_result.json").write_text(json.dumps(res, indent=1))
print(json.dumps(res, indent=1))
