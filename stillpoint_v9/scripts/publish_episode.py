"""Upload ONE finished V8 story to YouTube (STILLPOINT or standalone Shorts). Run ONLY after the owner says "approve".

usage: python three_v8/scripts/publish_episode.py <story_dir> [--now] [--date YYYY-MM-DD]

Safety invariant (never relaxed):
  * always inserted as privacyStatus "private", selfDeclaredMadeForKids False, containsSyntheticMedia False
  * waits for processingStatus == "succeeded"
  * default: stays private with publishAt = 19:00 IST (+05:30) on --date, or the next upcoming 19:00 IST slot
  * ONLY --now flips it to "public" immediately
Metadata: <story_dir>/publish.json {title, description, tags, playlist_name} overrides story.json meta.title / meta.publish.
Playlist: "STILLPOINT" when meta.series == "stillpoint", else "StudVerse Stories" (unless playlist_name is given).
Writes <story_dir>/youtube_receipt.json."""
from __future__ import annotations
import argparse, datetime as dt, json, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "pipeline"))
from config_loader import load_config  # noqa: E402
from upload_queue import get_youtube_client, set_thumbnail, find_thumbnail, resolve_playlist_id, add_to_playlist  # noqa: E402

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))


def publish_at(date: str | None, now: dt.datetime | None = None) -> str:
    now = now or dt.datetime.now(IST)
    if date:
        slot = dt.datetime.combine(dt.date.fromisoformat(date), dt.time(19, 0), IST)
        if slot <= now + dt.timedelta(minutes=15):
            sys.exit(f"--date {date} 19:00 IST is not in the future")
    else:
        slot = now.replace(hour=19, minute=0, second=0, microsecond=0)
        if slot <= now + dt.timedelta(minutes=15):
            slot += dt.timedelta(days=1)
    return slot.isoformat()          # e.g. 2026-12-08T19:00:00+05:30


def metadata(sdir: Path) -> dict:
    story = json.loads((sdir / "story.json").read_text(encoding="utf-8"))
    meta = story["meta"]
    pub = {**meta.get("publish", {})}
    if (sdir / "publish.json").exists():
        pub.update(json.loads((sdir / "publish.json").read_text(encoding="utf-8")))
    series = meta.get("series", "standalone")
    return {"title": (pub.get("title") or meta["title"])[:100], "description": pub.get("description", meta["title"]),
            "tags": pub.get("tags", []), "series": series,
            "playlist": pub.get("playlist_name") or ("STILLPOINT" if series == "stillpoint" else "StudVerse Stories")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("story_dir"); ap.add_argument("--now", action="store_true"); ap.add_argument("--date")
    a = ap.parse_args()
    sdir = Path(a.story_dir).resolve()
    if sdir.parent.name != "stories":
        sys.exit(f"refusing: {sdir} is not inside the repo-root stories/ folder")
    video = next(iter(sorted((sdir / "output").glob("final_*.mp4"))), None)
    if not video:
        sys.exit(f"no output/final_*.mp4 in {sdir}")
    m = metadata(sdir)
    when = None if a.now else publish_at(a.date)
    print(f"[PUBLISH] {video.name}  '{m['title']}'  playlist={m['playlist']}  " + ("PUBLIC NOW" if a.now else f"scheduled {when}"))

    from googleapiclient.http import MediaFileUpload
    cfg = load_config(); yt = get_youtube_client(cfg["automation"]["youtube"])
    status = {"privacyStatus": "private", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": False}
    body = {"snippet": {"title": m["title"], "description": m["description"], "tags": m["tags"], "categoryId": "20"}, "status": status}
    req = yt.videos().insert(part="snippet,status", body=body, media_body=MediaFileUpload(str(video), chunksize=-1, resumable=True))
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    vid = resp["id"]
    print(f"[PUBLISH] uploaded {vid} (private); waiting for processing")
    for _ in range(120):
        items = yt.videos().list(part="processingDetails", id=vid).execute().get("items", [])
        ps = items[0]["processingDetails"].get("processingStatus") if items else None
        if ps == "succeeded":
            break
        if ps in ("failed", "rejected", "terminated"):
            sys.exit(f"processing {ps} for {vid}")
        time.sleep(10)
    else:
        sys.exit(f"processing did not finish for {vid}; video left private")
    final = {**status, "privacyStatus": "public"} if a.now else {**status, "publishAt": when}
    yt.videos().update(part="status", body={"id": vid, "status": final}).execute()
    receipt = {"id": vid, "url": f"https://youtube.com/shorts/{vid}", "watch_url": f"https://www.youtube.com/watch?v={vid}",
               "title": m["title"], "series": m["series"], "privacyStatus": final["privacyStatus"], "publishAt": final.get("publishAt"),
               "selfDeclaredMadeForKids": False, "processingStatus": "succeeded"}
    (sdir / "youtube_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    set_thumbnail(yt, vid, find_thumbnail(sdir), sdir)          # adds thumbnail_ok to the receipt
    pid = resolve_playlist_id(yt, m["playlist"])
    if pid:
        add_to_playlist(yt, pid, vid)
    else:
        print(f"[WARN] playlist '{m['playlist']}' not found on the channel; create it once in YouTube Studio")
    print(json.dumps(json.loads((sdir / "youtube_receipt.json").read_text(encoding="utf-8")), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
