"""Semantic emotion name -> atlas cell. Pure Python."""
import json
from pathlib import Path

MAP = json.loads((Path(__file__).resolve().parents[1] / "assets" / "faces" / "emotion_map.json").read_text())
ROWS, COLS = MAP["_rows"], MAP["_cols"]


def cell(face: str) -> tuple:
    """(col, row) for a semantic face name ('gentle_smile') or a raw '<emotion>_<mouth>' atlas name."""
    if face in MAP["faces"]:
        emo, mouth = MAP["faces"][face]
    else:
        emo, _, mouth = face.partition("_")
        if emo == "void":
            emo, mouth = "void_awe", face.split("_", 2)[2]
    return COLS.index(mouth), ROWS.index(emo)


def family(face: str) -> str:
    for fam, names in MAP["families"].items():
        if face in names:
            return fam
    return "neutral"
