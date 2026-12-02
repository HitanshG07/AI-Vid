"""Run the episode gate and render review stills or the Cycles OptiX final."""

import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

EP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EP.parents[1] / "blender_v7"))
from engine import BLENDER_EXE, render_helpers

QA = EP / "qa_stills"
SCENE = EP / "scene.blend"


def render_frames(paths, percent=50):
    run_render({"percent": percent, "frames": {str(f): str(p) for f, p in paths.items()}})


def run_render(config):
    payload = json.dumps(config)
    cache = EP / "optix_cache"
    cache.mkdir(exist_ok=True)
    subprocess.run([BLENDER_EXE, "-b", str(SCENE), "--factory-startup", "--python-exit-code", "1",
                    "--python", str(Path(__file__).resolve()), "--", payload], check=True, cwd=EP,
                   env={**os.environ, "OPTIX_CACHE_PATH": str(cache)})


def gate():
    config = json.dumps({"mode": "gate", "out": str(QA), "step": 1, "occlusion": True})
    subprocess.run([BLENDER_EXE, "-b", str(SCENE), "--factory-startup", "-t", "2",
                    "--python-exit-code", "1", "--python", str(render_helpers.WORKER), "--", config],
                   check=True)


def blender_worker(config):
    import bpy

    scene = bpy.context.scene
    preferences = bpy.context.preferences.addons["cycles"].preferences
    preferences.compute_device_type = "OPTIX"
    preferences.refresh_devices()
    for device in preferences.devices:
        device.use = device.type == "OPTIX" and "4060" in device.name
    if not any(d.use for d in preferences.devices):
        raise RuntimeError("RTX 4060 OptiX device unavailable")
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    scene.cycles.denoiser = "OPTIX"
    scene.render.resolution_percentage = config["percent"]
    scene.render.use_persistent_data = True
    if "animation" in config:
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_mode = "RGB"
        scene.render.image_settings.compression = 10
        scene.render.filepath = str(Path(config["animation"]) / "frame_")
        bpy.ops.render.render(animation=True)
        return
    for frame, path in config["frames"].items():
        scene.frame_set(int(frame))
        scene.render.image_settings.file_format = "JPEG" if path.endswith(".jpg") else "PNG"
        scene.render.image_settings.quality = 93
        scene.render.image_settings.compression = 45
        scene.render.filepath = path
        bpy.ops.render.render(write_still=True)


def qa():
    from PIL import Image, ImageDraw, ImageFont

    plan = render_helpers.shot_plan(SCENE, QA)
    rows = []
    for shot in plan:
        first, last = shot["start"], shot["end"]
        rows.append([(frame, QA / f"shot{shot['shot']:02d}_{tag}.png", tag)
                     for frame, tag in ((first, "start"), ((first + last) // 2, "mid"), (last, "end"))])
    paths = {frame: path for row in rows for frame, path, _ in row}
    reveal = plan[6]["start"] + 13
    for frame in (*range(reveal - 2, reveal + 3), reveal + 16):
        paths.setdefault(frame, QA / f"reveal_{frame:03d}.png")
    words = json.loads((EP / "audio" / "words.json").read_text())
    zero = round(next(row["end"] for row in words if row["word"].lower() == "stay.") * 24)
    for center in (plan[1]["start"] + 24, plan[1]["start"] + 52, zero):
        for frame in range(center - 1, center + 2):
            paths.setdefault(frame, QA / f"counter_{frame:03d}.png")
    render_frames(paths)
    tile_w, tile_h, pad, header = 270, 480, 8, 28
    sheet = Image.new("RGB", (3 * (tile_w + pad) + pad, len(rows) * (tile_h + pad + header) + pad), "#191c22")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.truetype("arialbd.ttf", 17)
    for i, row in enumerate(rows):
        for j, (frame, path, tag) in enumerate(row):
            x, y = pad + j * (tile_w + pad), pad + i * (tile_h + pad + header)
            draw.text((x, y + 2), f"Shot {i + 1:02d}  {tag}  {frame}", font=font, fill="#f4dc99")
            with Image.open(path) as source:
                sheet.paste(source.resize((tile_w, tile_h), Image.Resampling.LANCZOS), (x, y + header))
    sheet.save(QA / "contact_sheet.png", optimize=True)


def final():
    report = QA / "qa_gate.json"
    if report.stat().st_mtime < SCENE.stat().st_mtime or json.loads(report.read_text())["count"]:
        raise SystemExit("The current scene needs a passing gate before export.")
    audio = EP / "audio"
    timing = json.loads((audio / "cuts.json").read_text())
    approved = json.loads((audio / "approved_visual_cuts.json").read_text())
    fps, frames = timing["fps"], timing["end_frame"]
    if fps != approved["fps"] or fps != 24:
        raise SystemExit("Final export requires 24 fps dialogue and approved visuals.")
    source_edges = [cut["frame"] for cut in approved["cuts"]] + [approved["end_frame"]]
    target_edges = [cut["frame"] for cut in timing["cuts"]] + [frames]
    if len(source_edges) != len(target_edges) or any(a >= b for a, b in zip(target_edges, target_edges[1:])):
        raise SystemExit("Dialogue timing does not match the approved shot structure.")
    output = EP / "output"
    output.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="export_", dir=output) as folder:
        directory = Path(folder)
        run_render({"percent": 100, "animation": str(directory)})
        if sum(1 for _ in directory.glob("frame_*.png")) != approved["end_frame"]:
            raise RuntimeError("Rendered frame count differs from the approved timeline.")
        retimed = directory / "retimed"
        retimed.mkdir()
        for source_start, source_end, target_start, target_end in zip(
            source_edges, source_edges[1:], target_edges, target_edges[1:]
        ):
            source_span = source_end - source_start
            target_span = target_end - target_start
            for i in range(target_span):
                source_frame = source_start + min(source_span - 1, int((i + .5) * source_span / target_span))
                os.link(directory / f"frame_{source_frame:04d}.png", retimed / f"frame_{target_start + i:04d}.png")
        encoded = directory / "final_016.mp4"
        subprocess.run([
            "ffmpeg", "-hide_banner", "-nostdin", "-y", "-framerate", str(fps),
            "-start_number", "0", "-i", str(retimed / "frame_%04d.png"),
            "-i", "audio/review_mix.wav", "-map", "0:v:0", "-map", "1:a:0",
            "-vf", "ass=audio/subs.ass,format=yuv420p", "-c:v", "h264_nvenc",
            "-preset", "p6", "-tune", "hq", "-rc", "vbr", "-cq", "18", "-b:v", "0",
            "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "192k",
            "-ar", "48000", "-t", str(frames / fps), "-movflags", "+faststart", str(encoded),
        ], cwd=EP, check=True)
        metadata = render_helpers.probe(encoded)
        if (metadata["w"], metadata["h"], metadata["fps"]) != (1080, 1920, fps):
            raise RuntimeError(f"Unexpected final video format: {metadata}")
        if abs(metadata["dur"] - frames / fps) > 1 / fps or metadata["audio_dur"] is None or abs(
            metadata["audio_dur"] - metadata["dur"]
        ) > 1 / fps:
            raise RuntimeError(f"Unexpected final stream duration: {metadata}")
        encoded.replace(output / "final_016.mp4")


if __name__ == "__main__":
    if "--" in sys.argv:
        blender_worker(json.loads(sys.argv[sys.argv.index("--") + 1]))
    else:
        mode = sys.argv[1]
        QA.mkdir(exist_ok=True)
        if mode == "gate":
            gate()
        elif mode == "qa":
            qa()
        elif mode == "final":
            final()
        else:
            raise SystemExit("Choose gate, qa, or final.")
