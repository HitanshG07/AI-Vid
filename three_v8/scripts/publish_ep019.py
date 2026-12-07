"""Publish Episode 019 (stories/019_100_hearts_infinite/) to YouTube (@studversetales)."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline"))

from config_loader import load_config
from upload_queue import add_to_playlist, get_youtube_client, resolve_playlist_id, set_thumbnail

SDIR = ROOT / "stories" / "019_100_hearts_infinite"
VIDEO = SDIR / "output" / "final_60fps.mp4"
THUMB = SDIR / "output" / "thumbnail.jpg"
RECEIPT = SDIR / "youtube_receipt.json"

TITLE = "In This World, Everyone Starts With 100 Hearts… I Only Had 1 Left 💔✨"
DESCRIPTION = (
    "In this world, everyone is born with 100 hearts over their head — give one away, "
    "and you never get it back. When I was down to my very last heart, nobody expected "
    "what happened on the rooftop…\n\n"
    "Subscribe to StudVerse Tales for more Roblox animated stories!\n\n"
    "#roblox #robloxstory #robloxshorts #shorts #studversetales #robloxanimation"
)
TAGS = [
    "roblox",
    "roblox story",
    "roblox shorts",
    "roblox animation",
    "studverse tales",
    "100 hearts",
    "roblox sad story",
    "roblox twist",
]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    assert VIDEO.exists(), f"Missing video: {VIDEO}"
    assert THUMB.exists(), f"Missing thumbnail: {THUMB}"

    cfg = load_config()
    yt_cfg = cfg["automation"]["youtube"]
    yt = get_youtube_client(yt_cfg)

    vid_id = None
    if RECEIPT.exists():
        vid_id = json.loads(RECEIPT.read_text(encoding="utf-8")).get("id")

    from googleapiclient.http import MediaFileUpload

    body = {
        "snippet": {
            "title": TITLE,
            "description": DESCRIPTION,
            "tags": TAGS,
            "categoryId": "20",  # Gaming (matches Ep 017/018)
            "defaultLanguage": "en",
            "defaultAudioLanguage": "en",
        },
        "status": {
            "privacyStatus": "private",
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": False,
        },
    }

    if vid_id:
        print(f"[RESUME] Existing receipt id={vid_id}; updating metadata")
        yt.videos().update(part="snippet", body={"id": vid_id, "snippet": body["snippet"]}).execute()
    else:
        print(f"[UPLOAD] Inserting {VIDEO.name} ({VIDEO.stat().st_size / 1e6:.2f} MB)...")
        media = MediaFileUpload(str(VIDEO), chunksize=8 * 1024 * 1024, resumable=True, mimetype="video/mp4")
        req = yt.videos().insert(part="snippet,status", body=body, media_body=media)
        resp = None
        while resp is None:
            status, resp = req.next_chunk()
            if status:
                print(f"  progress {int(status.progress() * 100)}%")
        vid_id = resp["id"]
        RECEIPT.write_text(json.dumps({
            "id": vid_id,
            "url": f"https://youtube.com/shorts/{vid_id}",
            "watch_url": f"https://www.youtube.com/watch?v={vid_id}",
            "title": TITLE,
            "categoryId": "20",
        }, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"[UPLOADED PRIVATE] id={vid_id}")

    thumb_ok = set_thumbnail(yt, vid_id, THUMB, SDIR)

    pname = yt_cfg.get("playlist_name", "")
    if pname or yt_cfg.get("playlist_id"):
        pid = resolve_playlist_id(yt, pname, yt_cfg.get("playlist_id", "")) if pname else yt_cfg.get("playlist_id")
        if pid:
            added = add_to_playlist(yt, pid, vid_id)
            print(f"[PLAYLIST] '{pname}' ({pid}): {'added' if added else 'already present'}")

    pstat = ""
    for _ in range(30):
        st = yt.videos().list(part="processingDetails", id=vid_id).execute()
        pstat = st["items"][0].get("processingDetails", {}).get("processingStatus", "")
        print(f"[PROCESSING] status={pstat}")
        if pstat == "succeeded":
            break
        if pstat in ("failed", "terminated"):
            raise RuntimeError(f"YouTube processing failed: {pstat}")
        time.sleep(8)
    if pstat != "succeeded":
        raise RuntimeError(f"Timed out waiting for processing: {pstat}")

    yt.videos().update(part="status", body={
        "id": vid_id,
        "status": {
            "privacyStatus": "public",
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": False,
        },
    }).execute()

    verify = yt.videos().list(part="status,processingDetails,snippet", id=vid_id).execute()["items"][0]
    rec_data = json.loads(RECEIPT.read_text(encoding="utf-8"))
    rec_data.update({
        "privacyStatus": verify["status"]["privacyStatus"],
        "selfDeclaredMadeForKids": verify["status"]["selfDeclaredMadeForKids"],
        "processingStatus": verify["processingDetails"]["processingStatus"],
        "thumbnail_ok": thumb_ok,
    })
    RECEIPT.write_text(json.dumps(rec_data, indent=2, ensure_ascii=False), encoding="utf-8")
    print("[PUBLIC CONFIRMED]", json.dumps(rec_data, ensure_ascii=False))
    if not thumb_ok:
        raise RuntimeError("thumbnail_ok is False")


if __name__ == "__main__":
    main()
