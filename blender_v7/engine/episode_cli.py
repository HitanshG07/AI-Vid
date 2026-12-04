"""V7.4 universal episode runner: agents only write story.yaml + scripts/01_world.py, 02_cast.py, 03_animate.py.

    python -m blender_v7.engine.episode_cli scaffold <id> <slug>
    python -m blender_v7.engine.episode_cli <episode_dir> preview [--engine CYCLES|EEVEE]
    python -m blender_v7.engine.episode_cli <episode_dir> final   [--engine CYCLES|EEVEE] [--resume]
    python -m blender_v7.engine.episode_cli <episode_dir> package
    python -m blender_v7.engine.episode_cli <episode_dir> publish [--now]     (owner command only)
Run with normal Python (never inside Blender). scene.blend = <episode_dir>/scene.blend (built by 01-03).
"""
import argparse
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

from . import ROOT, V7, assert_story_dir
from . import render_helpers as rh

PACK_LIMIT_MB = 35.0
NEVER_PACK = (".blend", ".blend1")


# ---------------------------------------------------------------- scaffold
STORY_STUB = """id: "{id}"
slug: {slug}
title: ""
format: short_dense          # short_dense (28-38 s, default) | epic_cinema (90-150 s)
voice: fish_manual           # fish_manual (1.00x) | kokoro | kokoro_rant
renderer: cycles_optix
logline: ""
beats: []
"""


def scaffold(ep_id, slug):
    ep = ROOT / "stories" / f"{ep_id}_{slug}"
    if ep.exists():
        raise SystemExit(f"{ep} already exists")
    (ep / "scripts").mkdir(parents=True)
    (ep / "story.yaml").write_text(STORY_STUB.format(id=ep_id, slug=slug), encoding="utf-8")
    tpl = V7 / "episodes" / "_template" / "scripts"
    for name in ("_common.py", "01_world.py", "02_cast.py", "03_animate.py"):
        if (tpl / name).exists():
            shutil.copyfile(tpl / name, ep / "scripts" / name)
    (ep / "HANDOFF.md").write_text(f"# Episode {ep_id} {slug}\nSTATUS: DRAFT\n\nRender/package/publish: "
                                   f"`python -m blender_v7.engine.episode_cli stories/{ep.name} preview|final|package`\n",
                                   encoding="utf-8")
    print(f"SCAFFOLD {ep}")
    return ep


# ---------------------------------------------------------------- render
def _blend(ep):
    b = ep / "scene.blend"
    if not b.exists():
        raise SystemExit(f"{b} missing: run scripts/01_world.py .. 03_animate.py first")
    return b


def preview(ep, engine=None):
    blend = _blend(ep)
    qa = ep / "qa_stills"
    gj = qa / "qa_gate.json"
    if gj.exists() and gj.stat().st_mtime > blend.stat().st_mtime and json.loads(gj.read_text()).get("count") == 0:
        lines = []
        print("GATE skipped: qa_gate.json is clean and newer than scene.blend")
    else:
        lines = rh.run_gate(blend, qa, step=2)               # V7.4.3: preview gates every 2nd frame; final keeps step=1
    out = ep / "output"
    out.mkdir(exist_ok=True)
    mp4 = out / "preview.mp4"
    if mp4.exists():
        shutil.move(str(mp4), out / "preview_prev.mp4")      # never lose the previous preview
    secs = rh.render_preview(blend, mp4, engine)
    _mux_preview(ep, mp4)
    sheet = rh.render_qa_stills(blend, None, qa)
    luma = rh.mean_luma(mp4, min(1.0, rh.probe(mp4)["dur"] / 2))
    print(f"PREVIEW {mp4} ({secs:.0f}s) luma={luma:.0f} gate=0 issues={len(lines)} sheet={sheet}")
    return mp4


def _mux_preview(ep, mp4):
    """V7.4.3: preview.mp4 at 540x960 with review_mix.wav (fallback voice.mp3) + burned subs.ass, for audio/caption audit."""
    audio = next((p for p in (ep / "audio" / "review_mix.wav", ep / "audio" / "voice.mp3") if p.exists()), None)
    vf = "scale=540:960" + (",subtitles=audio/subs.ass" if (ep / "audio" / "subs.ass").exists() else "")
    tmp = mp4.with_name("_preview_mux.mp4")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4)] + (["-i", str(audio)] if audio else []) +           ["-map", "0:v"] + (["-map", "1:a", "-c:a", "aac", "-b:a", "128k", "-shortest"] if audio else []) +           ["-vf", vf, "-c:v", "libx264", "-crf", "24", "-preset", "veryfast", "-pix_fmt", "yuv420p", str(tmp)]
    subprocess.run(cmd, check=True, cwd=ep)                    # cwd=ep keeps the subtitles path free of 'C:' escaping
    tmp.replace(mp4)


def final(ep, engine=None, resume=False):
    blend = _blend(ep)
    mp4, info = rh.render_final_and_composite(blend, ep, resume=resume, engine=engine)
    thumb = ep / "output" / "thumbnail.jpg"
    print(f"FINAL {mp4} {info} thumbnail={'ok' if thumb.exists() else 'MISSING'}")
    return mp4


# ---------------------------------------------------------------- package
def _pack_files(ep):
    """(path, arcname) candidates in priority order; .blend/.blend1/frames never included."""
    out, qa, audio = ep / "output", ep / "qa_stills", ep / "audio"
    must = [out / "preview.mp4", out / "thumbnail.jpg", qa / "contact_sheet.png", qa / "qa_gate.json",
            qa / "shot_plan.json", audio / "words.json", audio / "subs.ass", ep / "story.yaml", ep / "HANDOFF.md"]
    must += sorted((ep / "scripts").glob("*.py"))
    stills = sorted(qa.glob("shot*_mid.png"))
    keep = [p for p in must if p.exists()]
    return keep, stills


def _zip(path, files, ep, preview_override=None):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            if f.suffix in NEVER_PACK or "frames" in f.parts:
                continue
            src = preview_override if (preview_override and f.name == "preview.mp4") else f
            z.write(src, f.relative_to(ep))
    return path.stat().st_size / 1e6


def package(ep, limit_mb=PACK_LIMIT_MB):
    """Lean audit pack <ep>/ep<ID>_audit_pack.zip, guaranteed < limit_mb. If too big: drop the extra shot stills
    first; if STILL too big, re-encode the preview COPY at crf 28 (the preview itself is never dropped)."""
    ep_id = ep.name.split("_")[0]
    dst = ep / f"ep{ep_id}_audit_pack.zip"
    keep, stills = _pack_files(ep)
    mb = _zip(dst, keep + stills, ep)
    if mb >= limit_mb:
        mb = _zip(dst, keep, ep)
    if mb >= limit_mb:
        prev = ep / "output" / "preview.mp4"
        small = ep / "output" / "_preview_pack_crf28.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(prev), "-c:v", "libx264", "-crf", "28",
                        "-preset", "slow", "-c:a", "aac", "-b:a", "96k", str(small)], check=True)
        mb = _zip(dst, keep, ep, preview_override=small)
        small.unlink(missing_ok=True)
    if mb >= limit_mb:
        raise SystemExit(f"{dst.name} is {mb:.1f} MB even after shrinking (limit {limit_mb} MB)")
    with zipfile.ZipFile(dst) as z:
        assert not any(n.endswith(NEVER_PACK) or "/frames/" in n for n in z.namelist())
    print(f"PACKAGE {dst} {mb:.1f} MB")
    return dst, mb


# ---------------------------------------------------------------- publish (owner command only)
def publish(ep, now=False):
    import yaml
    sys.path.insert(0, str(ROOT / "pipeline"))
    from db import PipelineDB
    ep_id, slug = ep.name.split("_", 1)
    final_mp4 = ep / f"{ep_id}_FINAL.mp4"
    if not final_mp4.exists():
        cands = sorted((ep / "output").glob("final_*.mp4"))
        if not cands:
            raise SystemExit("no output/final_*.mp4: run `final` first")
        shutil.copyfile(cands[-1], final_mp4)
    db = PipelineDB(ROOT / "ledger" / "pipeline.db")
    if not db.get_episode(ep_id):
        title = (yaml.safe_load((ep / "story.yaml").read_text(encoding="utf-8")) or {}).get("title", "")
        db.upsert_episode(ep_id, slug, str(ep), status="RENDERED", title=title) if "title" in _cols(db) else \
            db.upsert_episode(ep_id, slug, str(ep), status="RENDERED")
        print(f"LEDGER registered {ep_id}")
    db.close()
    subprocess.run([sys.executable, str(ROOT / "pipeline" / "upload_queue.py"), "--approve", ep_id, "--episode", ep_id],
                   check=True, cwd=ROOT)
    rec = ep / "youtube_receipt.json"
    ok = json.loads(rec.read_text(encoding="utf-8")).get("thumbnail_ok") if rec.exists() else None
    print(f"THUMBNAIL_OK {ok}")
    if now:
        from upload_queue import get_youtube_client, load_config
        db = PipelineDB(ROOT / "ledger" / "pipeline.db")
        vid = db.get_episode(ep_id)["youtube_video_id"]
        yt = get_youtube_client(load_config()["automation"]["youtube"])
        st = yt.videos().list(part="status", id=vid).execute()["items"][0]["status"]
        yt.videos().update(part="status", body={"id": vid, "status": {
            "privacyStatus": "public", "selfDeclaredMadeForKids": st.get("selfDeclaredMadeForKids", False),
            "containsSyntheticMedia": st.get("containsSyntheticMedia", True)}}).execute()
        db.set_status(ep_id, "SCHEDULED", publish_at="")
        db.close()
        print(f"PUBLIC https://youtube.com/shorts/{vid}")


def _cols(db):
    return {r[1] for r in db.conn.execute("PRAGMA table_info(episodes)").fetchall()}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "scaffold":
        p = argparse.ArgumentParser(prog="episode_cli scaffold")
        p.add_argument("cmd"), p.add_argument("id"), p.add_argument("slug")
        a = p.parse_args(argv)
        return scaffold(a.id, a.slug)
    p = argparse.ArgumentParser(prog="episode_cli")
    p.add_argument("episode_dir")
    p.add_argument("cmd", choices=("preview", "final", "package", "publish"))
    p.add_argument("--engine", choices=("CYCLES", "EEVEE"), default="EEVEE")   # V7.4.4: EEVEE Next default, CYCLES opt-in
    p.add_argument("--resume", action="store_true")
    p.add_argument("--now", action="store_true")
    a = p.parse_args(argv)
    ep = assert_story_dir(Path(a.episode_dir).resolve())
    if a.cmd == "preview":
        return preview(ep, a.engine)
    if a.cmd == "final":
        return final(ep, a.engine, a.resume)
    if a.cmd == "package":
        return package(ep)
    return publish(ep, a.now)


if __name__ == "__main__":
    main()
