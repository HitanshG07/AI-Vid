"""Puddle shimmer metric on Smoke 2 frames: road ROI (bottom 20%) downsampled 32x (averages out rain streaks);
shimmer = 95th pct frame-to-frame mean-abs change of the blurred ROI, in 8-bit levels."""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

frames = sorted(Path(sys.argv[1]).glob("f*.png"))
prev, diffs = None, []
for f in frames:
    im = Image.open(f).convert("L")
    w, h = im.size
    roi = np.asarray(im.crop((0, int(h * 0.80), w, h)).resize((w // 32, int(h * 0.20) // 32), Image.BOX), np.float32)
    if prev is not None:
        diffs.append(float(np.abs(roi - prev).mean()))
    prev = roi
d = np.array(diffs)
print(f"SHIMMER p95={np.percentile(d, 95):.3f} max={d.max():.3f} mean={d.mean():.3f} levels over {len(frames)} frames")
Image.open(frames[len(frames) // 2]).resize((390, 693), Image.LANCZOS).save(Path(sys.argv[1]).parent / "phone_390.png")
