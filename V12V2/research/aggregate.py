"""Roll measure/<id>/metrics.json into style_stats.json + STYLE_STATS.md (median [p10-p90] per group).

  venvs/audio_cpu/Scripts/python.exe V12V2/research/aggregate.py
Groups: SensBloxx, others, all, ours (measure/_ours_*). Every number traces back to measure/<id>/metrics.json.
"""
import csv
import json
from pathlib import Path

import numpy as np

R = Path(__file__).resolve().parent
vids = {r["id"]: r for r in csv.DictReader(open(R / "videos.csv", encoding="utf-8"))}

METRICS = {
    "duration_s": lambda m: m["duration"],
    "n_shots": lambda m: m["n_shots"],
    "cuts_per_min": lambda m: m["cuts_per_min"],
    "shot_dur_median_s": lambda m: m["shot_dur_median"],
    "shot_dur_p10_s": lambda m: m["shot_dur_p10"],
    "shot_dur_p90_s": lambda m: m["shot_dur_p90"],
    "first_cut_s": lambda m: m["first_cut_s"],
    "pct_static": lambda m: m["motion_mix"].get("static", 0) / m["n_shots"],
    "pct_push_pull": lambda m: (m["motion_mix"].get("push", 0) + m["motion_mix"].get("pull", 0)) / m["n_shots"],
    "pct_pan_tilt": lambda m: (m["motion_mix"].get("pan", 0) + m["motion_mix"].get("tilt", 0)) / m["n_shots"],
    "pct_handheld": lambda m: m["motion_mix"].get("handheld", 0) / m["n_shots"],
    "L_mean": lambda m: m["color_mean"]["L_mean"],
    "L_contrast": lambda m: m["color_mean"]["L_contrast"],
    "chroma": lambda m: m["color_mean"]["chroma"],
    "warm_frac": lambda m: m["color_mean"]["warm_frac"],
    "cool_frac": lambda m: m["color_mean"]["cool_frac"],
    "vignette_corner_over_centre": lambda m: m["color_mean"]["vignette"],
    "caption_presence": lambda m: m["captions"].get("presence"),
    "caption_y_centre": lambda m: m["captions"].get("y_centre_median"),
    "caption_height": lambda m: m["captions"].get("height_median"),
    "lufs": lambda m: m["audio"]["lufs"],
    "true_peak": lambda m: m["audio"]["true_peak"],
    "lra": lambda m: m["audio"]["lra"],
    "audio_drops_per_min": lambda m: len(m["audio"]["drops"]) / m["duration"] * 60,
    "onsets_per_min": lambda m: m["audio"]["onsets_per_min"],
    "wpm": lambda m: m["speech"]["wpm"],
    "first_word_s": lambda m: m["speech"]["first_word_s"],
    "sentence_words_median": lambda m: m["speech"]["sentence_words_median"],
}


def load():
    rows = []
    for p in sorted((R / "measure").glob("*/metrics.json")):
        vid = p.parent.name
        m = json.loads(p.read_text())
        group = "ours" if vid.startswith("_ours") else ("SensBloxx" if vids.get(vid, {}).get("channel") == "SensBloxx"
                                                       else "others")
        row = {"id": vid, "group": group, "views": int(vids.get(vid, {}).get("views") or 0)}
        for k, f in METRICS.items():
            try:
                v = f(m)
                row[k] = None if v is None else float(v)
            except (KeyError, TypeError, ZeroDivisionError):
                row[k] = None
        rows.append(row)
    return rows


def stat(vals):
    v = np.array([x for x in vals if x is not None and np.isfinite(x)])
    if not len(v):
        return None
    return {"median": round(float(np.median(v)), 3), "p10": round(float(np.percentile(v, 10)), 3),
            "p90": round(float(np.percentile(v, 90)), 3), "n": int(len(v))}


def main():
    rows = load()
    groups = {"SensBloxx": [r for r in rows if r["group"] == "SensBloxx"],
              "others": [r for r in rows if r["group"] == "others"],
              "all_refs": [r for r in rows if r["group"] != "ours"],
              "ours": [r for r in rows if r["group"] == "ours"]}
    out = {g: {k: stat([r[k] for r in rs]) for k in METRICS} for g, rs in groups.items()}
    # correlation with views (Spearman) across reference videos
    refs = groups["all_refs"]
    corr = {}
    for k in METRICS:
        pairs = [(r[k], r["views"]) for r in refs if r[k] is not None and r["views"]]
        if len(pairs) >= 8:
            a = np.argsort(np.argsort([p[0] for p in pairs]))
            b = np.argsort(np.argsort([p[1] for p in pairs]))
            corr[k] = round(float(np.corrcoef(a, b)[0, 1]), 2)
    out["spearman_vs_views"] = corr
    out["rows"] = rows
    (R / "style_stats.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    fmt = lambda s: "—" if not s else f"{s['median']:g} [{s['p10']:g}–{s['p90']:g}] n={s['n']}"  # noqa: E731
    lines = ["# Measured style stats (median [p10–p90])", "",
             f"Reference videos measured: {len(refs)} (SensBloxx {len(groups['SensBloxx'])}, others "
             f"{len(groups['others'])}). Source: research/measure/<id>/metrics.json.", "",
             "| metric | SensBloxx | others | all refs | ours | rho vs views |", "|---|---|---|---|---|---|"]
    for k in METRICS:
        lines.append(f"| {k} | {fmt(out['SensBloxx'][k])} | {fmt(out['others'][k])} | {fmt(out['all_refs'][k])} | "
                     f"{fmt(out['ours'][k])} | {corr.get(k, '—')} |")
    (R / "STYLE_STATS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
