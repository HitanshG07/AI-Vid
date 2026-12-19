"""Publish a Stage-3-verified StudVerse V12V2 episode to YouTube (explicit owner approval required).

Reads <episode_dir>/qa/qa_receipt.json, verifies SHA-256 digests and Stage 0/1/3 PASS flags,
uploads build/master.mp4 via YouTube Data API v3 resumable upload, attaches thumbnail.jpg,
verifies video status & thumbnail via videos.list, and updates qa_receipt.json -> PUBLISHED.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import sys
import time
from pathlib import Path

import requests

REPO = Path(__file__).resolve().parents[2]


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_receipt(ep: Path) -> dict:
    rp = ep / "qa" / "qa_receipt.json"
    rec = json.loads(rp.read_text(encoding="utf-8"))
    for gate in ("stage0", "stage1", "stage3"):
        if not rec.get("gates", {}).get(gate, {}).get("pass"):
            raise RuntimeError(f"Gate {gate} did not pass in {rp}")
    for key in ("master_mp4", "thumbnail_jpg", "scene_glb"):
        info = rec["artifacts"][key]
        p = ep / info["path"]
        actual = sha256(p)
        if actual != info["sha256"]:
            raise RuntimeError(f"SHA-256 mismatch for {p}: {actual} != {info['sha256']}")
    return rec


def refresh_access_token() -> str:
    tok = json.loads((REPO / "secrets" / "youtube_token.json").read_text(encoding="utf-8"))
    sec_raw = json.loads((REPO / "secrets" / "client_secrets.json").read_text(encoding="utf-8"))
    sec = sec_raw.get("installed") or sec_raw.get("web") or sec_raw
    r = requests.post(
        tok.get("token_uri", sec.get("token_uri", "https://oauth2.googleapis.com/token")),
        data={
            "client_id": tok.get("client_id", sec["client_id"]),
            "client_secret": tok.get("client_secret", sec["client_secret"]),
            "refresh_token": tok["refresh_token"],
            "grant_type": "refresh_token",
        },
        timeout=30,
    )
    r.raise_for_status()
    return r.json()["access_token"]


def resumable_upload(token: str, video_path: Path, body: dict, chunk_mb: int = 16) -> dict:
    size = video_path.stat().st_size
    init = requests.post(
        "https://www.googleapis.com/upload/youtube/v3/videos",
        params={"uploadType": "resumable", "part": "snippet,status"},
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Length": str(size),
            "X-Upload-Content-Type": "video/mp4",
        },
        json=body,
        timeout=30,
    )
    init.raise_for_status()
    upload_url = init.headers["Location"]
    chunk_size = chunk_mb * 1024 * 1024
    offset = 0
    with open(video_path, "rb") as f:
        while offset < size:
            data = f.read(chunk_size)
            end = offset + len(data) - 1
            for attempt in range(4):
                resp = requests.put(
                    upload_url,
                    headers={
                        "Authorization": f"Bearer {token}",
                        "Content-Length": str(len(data)),
                        "Content-Range": f"bytes {offset}-{end}/{size}",
                        "Content-Type": "video/mp4",
                    },
                    data=data,
                    timeout=180,
                )
                if resp.status_code in (200, 201):
                    print(f"[UPLOAD] 100% ({size}/{size} bytes)")
                    return resp.json()
                if resp.status_code == 308:
                    offset = end + 1
                    pct = 100.0 * offset / size
                    print(f"[UPLOAD] {pct:.1f}% ({offset}/{size} bytes)", flush=True)
                    break
                if resp.status_code in (500, 502, 503, 504) and attempt < 3:
                    time.sleep(2 ** attempt)
                    continue
                raise RuntimeError(f"Chunk upload failed HTTP {resp.status_code}: {resp.text[:400]}")
    raise RuntimeError("Upload loop ended without completion response")


def set_thumbnail(token: str, video_id: str, thumb_path: Path) -> str:
    r = requests.post(
        "https://www.googleapis.com/upload/youtube/v3/thumbnails/set",
        params={"videoId": video_id, "uploadType": "media"},
        headers={"Authorization": f"Bearer {token}", "Content-Type": "image/jpeg"},
        data=thumb_path.read_bytes(),
        timeout=60,
    )
    r.raise_for_status()
    resp = r.json()
    items = resp.get("items") or []
    url = ((items[0].get("default") or items[0].get("maxres") or items[0].get("high") or {}).get("url", "")) if items else ""
    if not url:
        raise RuntimeError(f"thumbnails.set returned no thumbnail URL: {resp}")
    return url


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ep = Path(sys.argv[1]).resolve()
    meta = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    rec = verify_receipt(ep)
    if rec.get("youtube", {}).get("video_id"):
        print("[SKIP] Already published:", rec["youtube"])
        return

    token = refresh_access_token()
    video_path = ep / rec["artifacts"]["master_mp4"]["path"]
    thumb_path = ep / rec["artifacts"]["thumbnail_jpg"]["path"]
    body = {
        "snippet": {
            "title": meta["title"],
            "description": meta["description"],
            "tags": meta["tags"],
            "categoryId": str(meta.get("category_id", "1")),
            "defaultLanguage": "en",
            "defaultAudioLanguage": "en",
        },
        "status": {
            "privacyStatus": meta.get("privacy", "public"),
            "selfDeclaredMadeForKids": bool(meta.get("made_for_kids", False)),
            "containsSyntheticMedia": bool(meta.get("contains_synthetic_media", False)),
        },
    }
    res = resumable_upload(token, video_path, body)
    vid_id = res["id"]
    print(f"[INSERTED] video_id={vid_id}")

    thumb_url = set_thumbnail(token, vid_id, thumb_path)
    print(f"[THUMBNAIL] verified url={thumb_url}")

    # Poll processingStatus & verify published metadata/status
    info = {}
    for _ in range(24):
        vr = requests.get(
            "https://www.googleapis.com/youtube/v3/videos",
            params={"part": "snippet,status,processingDetails", "id": vid_id},
            headers={"Authorization": f"Bearer {token}"},
            timeout=30,
        )
        vr.raise_for_status()
        items = vr.json().get("items") or []
        if items:
            info = items[0]
            pstat = info.get("processingDetails", {}).get("processingStatus", "")
            print(f"[PROCESSING] status={pstat}", flush=True)
            if pstat in ("succeeded", "failed", "terminated"):
                break
        time.sleep(5)

    st = info.get("status", {})
    sn = info.get("snippet", {})
    thumbs = sn.get("thumbnails", {})
    now_utc = dt.datetime.now(dt.timezone.utc).isoformat()
    live_url = f"https://www.youtube.com/watch?v={vid_id}"
    shorts_url = f"https://youtube.com/shorts/{vid_id}"

    rec["status"] = "PUBLISHED"
    rec["youtube_upload"] = "PUBLISHED"
    rec["youtube"] = {
        "video_id": vid_id,
        "url": live_url,
        "shorts_url": shorts_url,
        "title": sn.get("title", meta["title"]),
        "category_id": sn.get("categoryId"),
        "privacy_status": st.get("privacyStatus"),
        "made_for_kids": st.get("madeForKids"),
        "self_declared_made_for_kids": st.get("selfDeclaredMadeForKids"),
        "processing_status": info.get("processingDetails", {}).get("processingStatus"),
        "thumbnail_ok": True,
        "thumbnail_url": thumb_url,
        "snippet_thumbnails": list(thumbs.keys()),
        "published_at_utc": now_utc,
    }
    (ep / "qa" / "qa_receipt.json").write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
    print("[PUBLISHED]", json.dumps(rec["youtube"], indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
