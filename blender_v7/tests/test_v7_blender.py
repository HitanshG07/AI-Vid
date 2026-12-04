"""V7 Blender smoke tests (0 API calls). Run: python blender_v7/tests/test_v7_blender.py [--keep]
1 Blender is 4.2.x            2 add-ons installed + enabled (MCP, Starter Rigs), GPU device set
3 smoke scene builds (fallback R6 + Starter rig, fill lights, 2 hard cuts, no key on cut)
4 3-still QA contact sheet    5 2 s 1080x1920 24 fps 16-sample final: size/fps/non-black + render time
6 cleanup_episode refuses unapproved, slims approved     7 audio cut-frame maths
8 catalog hair: OBJ -> linked .blend, Head-bone parent, fit, face clear, turns with head, box fallback
V7.2: 9 lip-sync DSP  10 fish_manual split/stitch + punchy captions  11 engine (kits, glb hair, outfit, faces,
walk/turn/wave)  12 QA gate (forced clips caught, allow works)  13 2 s smoke: kit room + hair + outfit + lip-sync,
gate 0 issues, full final render
V7.3: 14 engine (12 acting presets pass the gate, living camera never keys a cut, dolly/track/ots, emotion-locked
lip-sync, 2D decals, ceiling/floor cover every frustum, hair chest nudge, crowd outfits unique)
15 3 s smoke: Cycles OptiX + Punchy, 3 x 1.0 s living-camera cuts, crouch/cross-arms/look-at, 2-speaker lip-sync,
crowd, gate 0, final render kept in tests/_smoke_v73/output/
V7.4: 16 engine (Cycles RTX profile, compositor, 2-object particles, vfx, orbit + floor clamp, girl_long cap, BACK)
17 tools (episode_cli package < 35 MB without .blend, trim_dead_pauses, rant filter)
18 3 s sunny street smoke: load < 15 s, gate 0, final render + benchmark.json in tests/_smoke_v74/
"""
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

V7 = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(V7))
from engine import BLENDER_EXE, FPS, RES, sec_to_frame  # noqa: E402
from engine import render_helpers as rh  # noqa: E402

KEEP = "--keep" in sys.argv
results = []


def check(name, fn):
    t = time.time()
    try:
        info = fn()
        results.append((name, True, info))
        print(f"PASS {name} ({time.time() - t:.1f}s) {info or ''}")
    except Exception as e:  # noqa: BLE001
        results.append((name, False, str(e)))
        print(f"FAIL {name}: {e}")


def blender_py(expr):
    r = subprocess.run([BLENDER_EXE, "-b", "--python-exit-code", "1", "--python-expr", expr],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    return r.stdout


def t_version():
    out = subprocess.run([BLENDER_EXE, "--version"], capture_output=True, text=True).stdout
    line = next(l for l in out.splitlines() if l.startswith("Blender"))
    assert line.startswith("Blender 4.2."), line
    return line


def t_addons():
    out = blender_py(
        "import addon_utils,bpy;"
        "mods=['mcp_for_blender_addon','Roblox Starter Rigs'];"
        "print('ADDONS',[(m,addon_utils.check(m)[1]) for m in mods]);"
        "p=bpy.context.preferences.addons['cycles'].preferences;p.get_devices();"
        "print('GPU',p.compute_device_type,[d.name for d in p.devices if d.use])")
    line = next(l for l in out.splitlines() if l.startswith("ADDONS"))
    assert "False" not in line, line
    gpu = next(l for l in out.splitlines() if l.startswith("GPU"))
    assert "OPTIX" in gpu or "CUDA" in gpu, gpu
    return f"{line} | {gpu}"


def t_scene(blend):
    def run():
        r = subprocess.run([BLENDER_EXE, "-b", "--factory-startup", "--python-exit-code", "1", "--python",
                            str(V7 / "tests" / "smoke_scene.py"), "--", str(blend)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        assert r.returncode == 0 and "SMOKE_OK" in r.stdout, (r.stdout + r.stderr)[-3000:]
        return next(l for l in r.stdout.splitlines() if l.startswith("SMOKE_OK")).split(" planted ")[1]
    return run


def t_qa(blend, out):
    def run():
        sheet = rh.render_qa_stills(blend, None, out)
        from PIL import Image
        im = Image.open(sheet)
        stills = sorted(p.name for p in out.glob("shot*.png"))
        assert len(stills) == 6, stills
        return f"{sheet.name} {im.size} {stills}"
    return run


def t_final(blend, ep):
    def run():
        # synthetic 2 s "voice" + words so the real finish_video path (voice, BGM, captions, 24 fps) runs
        audio = ep / "audio"
        audio.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=220:duration=2",
                        "-ac", "2", str(audio / "voice.mp3")], check=True)
        (audio / "words.json").write_text(json.dumps([{"word": "hello", "start": 0.1, "end": 0.6},
                                                      {"word": "world", "start": 0.7, "end": 1.4}]))
        sys.path.insert(0, str(V7.parent / "pipeline"))
        import voice_subs
        (audio / "subs.ass").write_text(voice_subs.build_ass(json.loads((audio / "words.json").read_text()),
                                                             "SafeCenterPop"), encoding="utf-8")
        final, info = rh.render_final_and_composite(blend, ep)
        assert info["audio_dur"] and abs(info["audio_dur"] - info["dur"]) < 0.5, info
        assert (info["w"], info["h"]) == RES and abs(info["fps"] - FPS) < 0.01
        assert abs(info["dur"] - 2.0) < 0.1, info
        luma = rh.mean_luma(final, 1.0)
        assert luma > 8, luma
        assert not (ep / "output" / "frames").exists(), "frames not purged"
        assert (ep / "output" / "thumbnail.jpg").exists()
        return f"{info} luma={luma:.0f}"
    return run


def t_cleanup():
    with tempfile.TemporaryDirectory() as td:
        ep = Path(td) / "999_test"
        for p in ("scripts/01_world.py", "audio/voice.mp3", "output/frames/f00000.png", "output/thumbnail.jpg",
                  "output/final_999_test.mp4", "scene.blend", "story.yaml"):
            (ep / p).parent.mkdir(parents=True, exist_ok=True)
            (ep / p).write_bytes(b"x")
        (ep / "HANDOFF.md").write_text("STATUS: RENDERED\n")
        try:
            rh.cleanup_episode(ep)
            raise AssertionError("cleaned an unapproved episode")
        except PermissionError:
            pass
        (ep / "HANDOFF.md").write_text("STATUS: APPROVED\n")
        gone = rh.cleanup_episode(ep)
        left = sorted(str(p.relative_to(ep)).replace("\\", "/") for p in ep.rglob("*") if p.is_file())
        assert left == ["HANDOFF.md", "audio/voice.mp3", "output/thumbnail.jpg", "scripts/01_world.py", "story.yaml"], left
        return f"removed {gone}"


def t_frames():
    assert sec_to_frame(0) == 0 and sec_to_frame(1.0) == 24 and sec_to_frame(2.52) == 60 and sec_to_frame(0.02) == 0
    return "frame = round(sec * 24)"


def t_hair():
    import os
    with tempfile.TemporaryDirectory() as td:
        r = subprocess.run([BLENDER_EXE, "-b", "--factory-startup", "--python-exit-code", "1", "--python",
                            str(V7 / "tests" / "hair_check.py")], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", env={**os.environ, "AIVID_HAIR_DIR": td})
        assert r.returncode == 0 and "HAIR_OK" in r.stdout, (r.stdout + r.stderr)[-3000:]
        return next(l for l in r.stdout.splitlines() if l.startswith("HAIR_OK"))


def t_lipsync():
    r = subprocess.run([sys.executable, "-m", "engine.lipsync_dsp"], cwd=V7, capture_output=True, text=True)
    assert r.returncode == 0 and "LIPSYNC_OK" in r.stdout, r.stdout + r.stderr
    return r.stdout.strip()


def t_fish_captions():
    from engine.audio_bridge import split_for_fish, stitch_fish
    t = "One knock is fine. Two knocks are bad. Three knocks? Run! Four knocks means it already knows your name."
    parts = split_for_fish(t)
    assert len(parts) == 2 and " ".join(parts) == t, parts
    with tempfile.TemporaryDirectory() as td:
        inbox = Path(td) / "audio" / "fish_inbox"
        inbox.mkdir(parents=True)
        for i, f in enumerate((300, 500), 1):
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"sine=frequency={f}:duration=1",
                            str(inbox / f"chunk{i}.mp3")], check=True)
        out = stitch_fish(td)
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                    str(out)], capture_output=True, text=True).stdout)
        assert abs(dur - 2.0) < 0.15, dur
    sys.path.insert(0, str(V7.parent / "pipeline"))
    import voice_subs
    mw, mc, mcs, mv = voice_subs.CAPTION_MODES["punchy_2word"]
    assert mv is None, mv
    words = [{"word": w, "start": i * 0.23, "end": i * 0.23 + 0.2} for i, w in enumerate(t.replace("?", "? ").split())]
    cards = voice_subs.chunk_words(words, mw, mc, mcs)
    assert all(len(c) <= 2 for c in cards), [len(c) for c in cards]
    return f"split {[len(p) for p in parts]} chars, stitched {dur:.2f}s, {len(cards)} punchy cards"


def _blender_check(script, token, env_extra=None):
    import os
    r = subprocess.run([BLENDER_EXE, "-b", "--factory-startup", "--python-exit-code", "1", "--python",
                        str(V7 / "tests" / script)], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env={**os.environ, **(env_extra or {})})
    assert r.returncode == 0 and token in r.stdout, (r.stdout + r.stderr)[-3000:]
    return next(l for l in r.stdout.splitlines() if l.startswith(token))


def t_v72_engine():
    with tempfile.TemporaryDirectory() as td:
        return _blender_check("v72_check.py", "V72_OK", {"AIVID_TMP": td})


def t_gate():
    return _blender_check("gate_check.py", "GATE_OK")


def t_v72_smoke(keep_dir):
    def run():
        ep = keep_dir
        audio = ep / "audio"
        audio.mkdir(parents=True, exist_ok=True)
        src = V7.parent / "stories" / "011_never_answer_a_knock" / "audio"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src / "voice.mp3"), "-t", "2", "-ac", "2",
                        str(audio / "voice.mp3")], check=True)
        words = [w for w in json.loads((src / "words.json").read_text(encoding="utf-8")) if w["end"] <= 2.0]
        (audio / "words.json").write_text(json.dumps(words))
        sys.path.insert(0, str(V7.parent / "pipeline"))
        import voice_subs
        mw, mc, mcs, mv = voice_subs.CAPTION_MODES["punchy_2word"]
        (audio / "subs.ass").write_text(voice_subs.build_ass(words, "SafeCenterPop", mw, mc, margin_v=mv or 560, min_card_sec=mcs),
                                        encoding="utf-8")
        from engine.lipsync_dsp import write_mouth_json
        mj = write_mouth_json(ep, FPS)
        outfit = ep / "outfit"
        outfit.mkdir(exist_ok=True)
        for kind in ("shirt", "pants"):
            shutil.copyfile(V7 / "assets_cache" / "outfits" / "012" / f"{kind}_striped_hoodie.png", outfit / f"{kind}.png")
        blend = ep / "scene.blend"
        r = subprocess.run([BLENDER_EXE, "-b", "--factory-startup", "--python-exit-code", "1", "--python",
                            str(V7 / "tests" / "smoke_v72.py"), "--", str(blend), str(mj), str(outfit)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        assert r.returncode == 0 and "SMOKE72_OK" in r.stdout, (r.stdout + r.stderr)[-3000:]
        gate_line = next(l for l in r.stdout.splitlines() if l.startswith("SMOKE72_GATE"))
        assert gate_line.split()[1] == "0", gate_line
        rh.render_qa_stills(blend, None, ep / "qa_stills")
        final, info = rh.render_final_and_composite(blend, ep)          # gate=True: refuses on any clip
        assert (info["w"], info["h"]) == RES and abs(info["dur"] - 2.0) < 0.1, info
        size_mb = blend.stat().st_size / 1e6
        return f"{gate_line} | scene.blend {size_mb:.1f} MB | {info}"
    return run


def t_v73_engine():
    return _blender_check("v73_check.py", "V73_OK")


def t_v73_smoke(keep_dir):
    """3 s V7.3 clip: Cycles OptiX + Punchy, 3 living-camera cuts, acting, 2-speaker lip-sync, crowd, gate 0."""
    def run():
        ep = keep_dir
        audio = ep / "audio"
        audio.mkdir(parents=True, exist_ok=True)
        src = V7.parent / "stories" / "011_never_answer_a_knock" / "audio"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src / "voice.mp3"), "-t", "3", "-ac", "2",
                        str(audio / "voice.mp3")], check=True)
        words = [w for w in json.loads((src / "words.json").read_text(encoding="utf-8")) if w["end"] <= 3.0]
        (audio / "words.json").write_text(json.dumps(words))
        sys.path.insert(0, str(V7.parent / "pipeline"))
        import voice_subs
        mw, mc, mcs, mv = voice_subs.CAPTION_MODES["punchy_2word"]
        (audio / "subs.ass").write_text(voice_subs.build_ass(words, "SafeCenterPop", mw, mc, margin_v=mv or 560, min_card_sec=mcs),
                                        encoding="utf-8")
        from engine.lipsync_dsp import write_mouth_json
        mj = write_mouth_json(ep, FPS)
        blend = ep / "scene.blend"
        r = subprocess.run([BLENDER_EXE, "-b", "--factory-startup", "--python-exit-code", "1", "--python",
                            str(V7 / "tests" / "smoke_v73.py"), "--", str(blend), str(mj), str(ep / "work")],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        assert r.returncode == 0 and "SMOKE73_OK" in r.stdout, (r.stdout + r.stderr)[-3000:]
        gate_line = next(l for l in r.stdout.splitlines() if l.startswith("SMOKE73_GATE"))
        eng = next(l for l in r.stdout.splitlines() if l.startswith("SMOKE73_ENGINE"))
        assert gate_line.split()[1] == "0", gate_line
        assert "AgX - Punchy" in eng, eng
        rh.render_qa_stills(blend, None, ep / "qa_stills")
        final, info = rh.render_final_and_composite(blend, ep, keep_frames=False)     # gate=True: refuses on any clip
        assert (info["w"], info["h"]) == RES and abs(info["dur"] - 3.0) < 0.1, info
        return f"{eng} | {gate_line} | {final.name} {info}"
    return run


def t_v74_engine():
    return _blender_check("v74_check.py", "V74_OK")


def t_v74_tools():
    """Plain-Python V7.4 checks: episode_cli package (no .blend, < 35 MB) + trim_dead_pauses keeps sr/channels."""
    from engine import audio_bridge as ab, episode_cli as cli
    with tempfile.TemporaryDirectory() as td:
        ep = Path(td) / "998_pack_test"
        for d in ("output", "qa_stills", "audio", "scripts", "output/frames"):
            (ep / d).mkdir(parents=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=s=270x480:d=1", "-pix_fmt",
                        "yuv420p", str(ep / "output" / "preview.mp4")], check=True)
        for p in ("output/thumbnail.jpg", "qa_stills/contact_sheet.png", "qa_stills/shot01_mid.png"):
            (ep / p).write_bytes(b"x" * 1000)
        (ep / "qa_stills" / "qa_gate.json").write_text("{}")
        (ep / "scripts" / "01_world.py").write_text("# stub")
        (ep / "scene.blend").write_bytes(b"B" * 5000)
        (ep / "scene.blend1").write_bytes(b"B" * 5000)
        (ep / "output" / "frames" / "f00000.png").write_bytes(b"P" * 5000)
        z, mb = cli.package(ep)
        import zipfile
        names = zipfile.ZipFile(z).namelist()
        assert mb < 35 and "output/preview.mp4" in names and not any(n.endswith((".blend", ".blend1")) or "frames" in n
                                                                      for n in names), names
        # tiny limit -> stills dropped, then preview re-encoded (never dropped)
        z2, mb2 = cli.package(ep, limit_mb=0.05)
        assert "output/preview.mp4" in zipfile.ZipFile(z2).namelist()
        # pause trimmer: tone / 1.2 s gap / tone -> gap trimmed, sample rate + channels unchanged
        mp3 = Path(td) / "t.mp3"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono:d=0.5",
                        "-f", "lavfi", "-i", "sine=f=300:r=44100:d=1", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono:d=1.2",
                        "-f", "lavfi", "-i", "sine=f=500:r=44100:d=1", "-filter_complex", "[0][1][2][3]concat=n=4:v=0:a=1",
                        "-ac", "1", "-c:a", "libmp3lame", str(mp3)], check=True)
        sr0, ch0, d0 = ab._probe_audio(mp3)
        _, removed = ab.trim_dead_pauses(mp3)
        sr1, ch1, d1 = ab._probe_audio(mp3)
        assert (sr1, ch1) == (sr0, ch0) and removed > 0.9 and 2.0 < d1 < 2.9, (removed, d1)
        assert ab.rant_filter(44100) == "asetrate=59976,aresample=44100,atempo=0.919"
        return f"package {mb:.2f} MB / tiny-limit {mb2:.3f} MB | trim removed {removed}s ({d0:.2f}->{d1:.2f}s)"


def t_v74_smoke(keep_dir):
    """3 s V7.4 street: load time + render time benchmark, gate 0, final render."""
    def run():
        ep = keep_dir
        audio = ep / "audio"
        audio.mkdir(parents=True, exist_ok=True)
        src = V7.parent / "stories" / "011_never_answer_a_knock" / "audio"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src / "voice.mp3"), "-t", "3", "-ac", "2",
                        str(audio / "voice.mp3")], check=True)
        words = [w for w in json.loads((src / "words.json").read_text(encoding="utf-8")) if w["end"] <= 3.0]
        (audio / "words.json").write_text(json.dumps(words))
        sys.path.insert(0, str(V7.parent / "pipeline"))
        import voice_subs
        mw, mc, mcs, mv = voice_subs.CAPTION_MODES["punchy_2word"]
        (audio / "subs.ass").write_text(voice_subs.build_ass(words, "SafeCenterPop", mw, mc, margin_v=mv or 560, min_card_sec=mcs),
                                        encoding="utf-8")
        from engine.lipsync_dsp import write_mouth_json
        mj = write_mouth_json(ep, FPS)
        blend = ep / "scene.blend"
        r = subprocess.run([BLENDER_EXE, "-b", "--factory-startup", "--python-exit-code", "1", "--python",
                            str(V7 / "tests" / "smoke_v74.py"), "--", str(blend), str(mj), str(ep / "work")],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        assert r.returncode == 0 and "SMOKE74_OK" in r.stdout, (r.stdout + r.stderr)[-3000:]
        gate_line = next(l for l in r.stdout.splitlines() if l.startswith("SMOKE74_GATE"))
        assert gate_line.split()[1] == "0", gate_line
        t = time.time()                                        # scene load benchmark: open scene.blend + eval frame 0
        subprocess.run([BLENDER_EXE, "-b", str(blend), "--python-expr",
                        "import bpy; bpy.context.scene.frame_set(0); bpy.context.evaluated_depsgraph_get()"],
                       capture_output=True, check=True)
        load_s = time.time() - t
        assert load_s < 15, f"scene load {load_s:.1f}s"
        rh.render_qa_stills(blend, None, ep / "qa_stills")
        final, info = rh.render_final_and_composite(blend, ep)
        assert (info["w"], info["h"]) == RES and abs(info["dur"] - 3.0) < 0.1, info
        (ep / "benchmark.json").write_text(json.dumps({"scene_load_s": round(load_s, 1), **info}, indent=1))
        return f"{gate_line} | load {load_s:.1f}s | render {info['render_seconds']}s | {final.name}"
    return run


def main():
    tmp = Path(tempfile.mkdtemp(prefix="v7smoke_"))
    blend, qa, ep = tmp / "smoke.blend", tmp / "qa_stills", tmp / "ep_smoke"
    check("1 blender 4.2", t_version)
    check("2 add-ons + GPU", t_addons)
    check("3 smoke scene", t_scene(blend))
    if blend.exists():
        check("4 qa contact sheet", t_qa(blend, qa))
        check("5 final 2s 1080x1920", t_final(blend, ep))
    check("6 cleanup_episode", t_cleanup)
    check("7 cut frames", t_frames)
    check("8 catalog hair", t_hair)
    check("9 lip-sync DSP", t_lipsync)
    check("10 fish_manual + punchy captions", t_fish_captions)
    check("11 V7.2 engine", t_v72_engine)
    check("12 QA gate", t_gate)
    smoke72 = V7 / "tests" / "_smoke_v72"
    check("13 V7.2 smoke render", t_v72_smoke(smoke72))
    check("14 V7.3 engine (acting / living camera / lip-sync / sets)", t_v73_engine)
    check("15 V7.3 3s dynamic smoke render", t_v73_smoke(V7 / "tests" / "_smoke_v73"))
    check("16 V7.4 engine (render profile / compositor / particles / vfx / cameras / hair / easing)", t_v74_engine)
    check("17 V7.4 tools (episode_cli package, pause trimmer, rant filter)", t_v74_tools)
    check("18 V7.4 3s street smoke render + load/render benchmark", t_v74_smoke(V7 / "tests" / "_smoke_v74"))
    ok = all(r[1] for r in results)
    print(f"\n{sum(r[1] for r in results)}/{len(results)} passed")
    if KEEP:
        print("kept:", tmp)
    else:
        shutil.rmtree(tmp, ignore_errors=True)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
