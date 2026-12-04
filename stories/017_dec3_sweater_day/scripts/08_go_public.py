"""Owner request (2026-12-03): make Episode 017 public immediately instead of the scheduled 19:00 IST slot."""

import json
import sys
from pathlib import Path

EP = Path(__file__).resolve().parents[1]
ROOT = EP.parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
from db import PipelineDB  # noqa: E402
from upload_queue import get_youtube_client, load_config  # noqa: E402

db = PipelineDB(ROOT / "ledger" / "pipeline.db")
vid = db.get_episode("017")["youtube_video_id"]
if not vid:
    raise SystemExit("Episode 017 has no youtube_video_id yet; upload has not finished.")
yt = get_youtube_client(load_config()["automation"]["youtube"])
status = yt.videos().list(part="status", id=vid).execute()["items"][0]["status"]
yt.videos().update(part="status", body={"id": vid, "status": {
    "privacyStatus": "public",
    "selfDeclaredMadeForKids": False,
    "containsSyntheticMedia": status.get("containsSyntheticMedia", True),
}}).execute()
now = yt.videos().list(part="status", id=vid).execute()["items"][0]["status"]
if now["privacyStatus"] != "public":
    raise SystemExit(f"Flip failed: {now}")
db.set_status("017", "SCHEDULED", publish_at="")
db.close()
receipt = json.loads((EP / "youtube_receipt.json").read_text(encoding="utf-8"))
print(f"PUBLIC: https://youtube.com/shorts/{vid}  thumbnail_ok={receipt.get('thumbnail_ok')}")
