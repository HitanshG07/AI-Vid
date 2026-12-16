"""Lean author story + audio manifest -> compiled timeline (pure Python, no bpy).

    compile_story(story, audio_manifest) -> compiled dict (validated against schema/story_compiled.schema.json)

Timing: each spoken shot lasts its WAV + 0.04 s tail; silent shots use hold_sec. Dialogue audio starts 0.10 s
(3 frames) before its shot's cut (J-cut) except the first line. Formats: micro_punch 20-30 s, sprint 31-56 s,
feature 56.1-80 s (owner-approved 2026-12-16), epic 100-165 s; 80.1-99.9 s is a hard reject. Cameras: lens by shot type (85 close, 50 medium/OTS, 24/35 wide),
alternating sides of the line of action with >= 30 deg yaw delta between consecutive cuts.
"""
FPS = 30
JCUT_F = 3                                   # 0.10 s
TAIL_S = 0.04                                # snappy: next cut 0.04 s after the line ends
FORMATS = {"micro_punch": (20.0, 30.0), "sprint": (31.0, 56.0), "feature": (56.1, 80.0), "epic": (100.0, 165.0)}   # feature: owner-approved 2026-12-16 (V11.1)
DEADZONE = (80.1, 99.9)
LENS = {"close_up": 85, "insert": 85, "medium": 50, "medium_ots": 50, "wide_environmental": 35, "wide_establishing": 24}
SIDE_YAW = {"close_up": 22, "insert": 10, "medium": 28, "medium_ots": 34, "wide_environmental": 12, "wide_establishing": 0}
NDC = {"v_top": (0.16, 0.28), "v_eye": (0.30, 0.42), "u": (0.08, 0.84)}


class CompileError(ValueError):
    pass


def sec2f(s):
    return int(round(s * FPS))


def compile_story(story, audio):
    by_shot = {l["shot"]: l for l in audio["lines"]}
    cast = story["cast"]
    shots, t, side, prev_yaw = [], 0, 1, None
    for i, s in enumerate(story["shots"], 1):
        line = by_shot.get(i)
        if s.get("speaker") and s.get("line") and not line:
            raise CompileError(f"shot {i}: no audio for line")
        dur_f = sec2f(line["sec"] + TAIL_S) if line else sec2f(s.get("hold_sec", 1.0))
        typ = s["shot"]
        lens = LENS[typ]
        yaw = side * SIDE_YAW[typ]
        if prev_yaw is not None and abs(yaw - prev_yaw) < 30:     # enforce >= 30 deg between consecutive cuts
            yaw = prev_yaw + (30 if yaw >= prev_yaw else -30) * (1 if abs(prev_yaw) < 45 else -1)
        speaker = s.get("speaker")
        shot = {
            "index": i, "type": typ, "start": t, "end": t + dur_f - 1, "frames": dur_f,
            "speaker": speaker, "target": s.get("target"),
            "lip_sync_character_id": speaker if speaker in cast else None,
            "line": s.get("line"), "emotion": s.get("emotion", "neutral"),
            "acting": s.get("acting", []), "prop": s.get("prop"), "sfx": s.get("sfx", []),
            "location": s.get("location", story["defaults"]["location"]),
            "mark": s.get("mark"), "weather": s.get("weather", story["defaults"].get("weather", "none")),
            "camera": {"lens_mm": lens, "yaw_deg": yaw, "side": side, "dof": typ in ("close_up", "insert")},
        }
        if line:
            shot["audio"] = {"wav": line["wav"], "start": max(0, t - (JCUT_F if shots else 0)), "sec": line["sec"],
                             "lipsync": line.get("lipsync")}
        shots.append(shot)
        t += dur_f
        prev_yaw = yaw
        if speaker or typ.startswith("wide"):
            side = -side                                          # flip across the line of action each cut
    total = t / FPS
    lo, hi = FORMATS[story["format"]]
    if DEADZONE[0] <= total <= DEADZONE[1]:
        raise CompileError(f"duration {total:.1f}s is in the banned {DEADZONE[0]}-{DEADZONE[1]} s deadzone")
    if not lo <= total <= hi:
        raise CompileError(f"duration {total:.1f}s outside {story['format']} [{lo}, {hi}]")
    for a, b in zip(shots, shots[1:]):
        if abs(a["camera"]["yaw_deg"] - b["camera"]["yaw_deg"]) < 30:
            raise CompileError(f"shots {a['index']}->{b['index']}: yaw delta < 30 deg")
    return {"episode_id": story["episode_id"], "fps": FPS, "frames": t, "duration_sec": round(total, 3),
            "format": story["format"], "series": story["series"], "cast": cast, "defaults": story["defaults"],
            "ndc_bounds": NDC, "shots": shots}


if __name__ == "__main__":
    st = {"episode_id": "ep999_t", "format": "sprint", "series": "standalone", "cast": {"A": {}, "B": {}},
          "defaults": {"location": "hub_school_campus", "weather": "none"},
          "shots": [{"shot": "medium", "speaker": "A", "line": "x"}, {"shot": "close_up", "speaker": "B", "line": "y"},
                    {"shot": "wide_environmental", "hold_sec": 1.0}] * 4}
    au = {"lines": [{"shot": i + 1, "wav": "w", "sec": 3.5} for i in range(12) if i % 3 != 2]}
    c = compile_story(st, au)
    assert c["shots"][1]["audio"]["start"] == c["shots"][1]["start"] - 3          # J-cut
    assert c["shots"][0]["lip_sync_character_id"] == "A" and c["shots"][2]["lip_sync_character_id"] is None
    assert all(abs(a["camera"]["yaw_deg"] - b["camera"]["yaw_deg"]) >= 30 for a, b in zip(c["shots"], c["shots"][1:]))
    assert 31 <= c["duration_sec"] <= 56
    for bad_sec, fmt in ((7.0, "sprint"), (12.0, "sprint")):         # 61 s deadzone, 101 s outside sprint
        au2 = {"lines": [dict(l, sec=bad_sec) for l in au["lines"]]}
        try:
            compile_story(dict(st, format=fmt), au2); raise SystemExit("deadzone/format not enforced")
        except CompileError as e:
            assert "deadzone" in str(e) or "outside" in str(e)
    print("STORY_COMPILER_OK", c["duration_sec"], "s")
