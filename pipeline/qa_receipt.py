"""Signed QA receipt (fail closed).
    python pipeline/qa_receipt.py sign   stories/<dir>     -> qa/qa_receipt.json (only if every stage passed)
    python pipeline/qa_receipt.py verify stories/<dir>     -> exit 1 on any problem
Receipt = SHA-256 of final.mp4, thumbnail.jpg, compiled.json, stage reports + HMAC-SHA-256 over the canonical body with a
local key (secrets/qa_receipt.key). Any later change to the video/thumbnail or a hand-edited receipt breaks verification."""
import hashlib
import hmac
import json
import secrets
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEY = ROOT / "secrets" / "qa_receipt.key"
FILES = ("output/final.mp4", "output/thumbnail.jpg", "story.json", "compiled.json", "qa/stage0.json", "qa/stage1.json",
         "qa/stage2.json", "qa/stage2_rois.json", "qa/stage3.json", "qa/finish.json", "qa/gate05_approved.json")


class ReceiptError(RuntimeError):
    pass


def _key():
    if not KEY.exists():
        KEY.parent.mkdir(parents=True, exist_ok=True)
        KEY.write_text(secrets.token_hex(32))
    return bytes.fromhex(KEY.read_text().strip())


def _sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _canon(body):
    return json.dumps(body, sort_keys=True, separators=(",", ":")).encode()


def stage_results(d):
    s0 = json.loads((d / "qa" / "stage0.json").read_text())
    s1 = json.loads((d / "qa" / "stage1.json").read_text())
    s2 = json.loads((d / "qa" / "stage2.json").read_text())
    s3 = json.loads((d / "qa" / "stage3.json").read_text())
    g = json.loads((d / "qa" / "gate05_approved.json").read_text())
    return {"stage0": bool(s0["pass"]), "stage1": not s1["issues"], "stage2": not s2["issues"], "stage3": bool(s3["pass"]),
            "gate05": bool(g.get("approved"))}


def sign(story_dir):
    d = Path(story_dir).resolve()
    for f in FILES:
        if not (d / f).exists():
            raise ReceiptError(f"missing {f}")
    st = stage_results(d)
    if not all(st.values()):
        raise ReceiptError(f"refusing to sign: {st}")
    if (d / "output" / "thumbnail.jpg").stat().st_size < 10_000:
        raise ReceiptError("thumbnail.jpg empty")
    body = {"episode": d.name, "signed_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "stages": st,
            "sha256": {f: _sha(d / f) for f in FILES}}
    rec = {**body, "hmac_sha256": hmac.new(_key(), _canon(body), hashlib.sha256).hexdigest()}
    (d / "qa" / "qa_receipt.json").write_text(json.dumps(rec, indent=1), encoding="utf-8")
    return rec


def verify(story_dir):
    d = Path(story_dir).resolve()
    p = d / "qa" / "qa_receipt.json"
    if not p.exists():
        raise ReceiptError("no qa/qa_receipt.json - run the QA pipeline")
    rec = json.loads(p.read_text(encoding="utf-8"))
    mac = rec.pop("hmac_sha256", "")
    if not hmac.compare_digest(mac, hmac.new(_key(), _canon(rec), hashlib.sha256).hexdigest()):
        raise ReceiptError("receipt signature invalid (edited or foreign)")
    if not all(rec["stages"].values()):
        raise ReceiptError(f"stages not all passed: {rec['stages']}")
    for f, h in rec["sha256"].items():
        if not (d / f).exists() or _sha(d / f) != h:
            raise ReceiptError(f"{f} changed since QA (hash mismatch)")
    if (d / "output" / "thumbnail.jpg").stat().st_size < 10_000:
        raise ReceiptError("thumbnail.jpg empty")
    return rec


if __name__ == "__main__":
    cmd, sd = sys.argv[1], sys.argv[2]
    try:
        r = sign(sd) if cmd == "sign" else verify(sd)
        print(f"RECEIPT_{cmd.upper()}_OK {r['episode']} stages={r['stages']}")
    except ReceiptError as e:
        sys.exit(f"RECEIPT_{cmd.upper()}_FAIL {e}")
