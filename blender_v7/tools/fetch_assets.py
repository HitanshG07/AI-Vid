"""On-demand 3D assets (our own implementation).

    python blender_v7/tools/fetch_assets.py polyfork search <word> [<word> ...]
    python blender_v7/tools/fetch_assets.py polyfork get <slug>
    python blender_v7/tools/fetch_assets.py roblox <asset_id> [<asset_id> ...]

polyfork  free CC BY 4.0 .glb models from https://polyfork.dev -> assets_cache/custom/polyfork/<slug>.glb,
          each download is credited in assets_cache/custom/CREDITS.md (CC BY needs attribution).
roblox    assets you are allowed to use, via Roblox Open Cloud Asset Delivery. Needs ROBLOX_API_KEY (an Open Cloud
          key with the legacy-asset:manage scope) in the environment or in C:\\AI-Vid\\.env. The key is never printed.
          -> assets_cache/custom/roblox/<id>.<ext> (raw asset: .rbxm model / mesh / image as delivered).
Place .glb results with world_helpers.load_kit_asset(<path inside v38_pack>) after copying, or import directly.
"""
import json
import os
import re
import sys
import urllib.request
from datetime import date
from pathlib import Path

V7 = Path(__file__).resolve().parent.parent
CUSTOM = V7 / "assets_cache" / "custom"
UA = {"User-Agent": "AI-Vid-asset-fetch/1.0"}
POLYFORK = "https://polyfork.dev"


def _get(url, headers=None, timeout=60):
    req = urllib.request.Request(url, headers={**UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(), r.headers.get("Content-Type", "")


def polyfork_search(words, limit=25):
    seen = []
    for w in words:
        html, _ = _get(f"{POLYFORK}/assets?q={urllib.request.quote(w)}")
        for slug in re.findall(r'href="/asset/([A-Za-z0-9_\-]+)"', html.decode("utf-8", "replace")):
            if slug not in seen:
                seen.append(slug)
    return seen[:limit]


def _credit(line):
    CUSTOM.mkdir(parents=True, exist_ok=True)
    f = CUSTOM / "CREDITS.md"
    if not f.exists():
        f.write_text("# Fetched assets and their licences\n", encoding="utf-8")
    with f.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def polyfork_get(slug):
    if not re.fullmatch(r"[A-Za-z0-9_\-]+", slug):
        raise ValueError(f"bad slug {slug!r}")
    data, _ = _get(f"{POLYFORK}/cdn/{slug}.glb", timeout=180)
    if data[:4] != b"glTF":
        raise ValueError(f"{slug}: not a .glb ({len(data)} bytes)")
    out = CUSTOM / "polyfork" / f"{slug}.glb"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    _credit(f"- polyfork/{slug}.glb — {POLYFORK}/asset/{slug} — CC BY 4.0 — fetched {date.today()}")
    return out


def _roblox_key():
    key = os.environ.get("ROBLOX_API_KEY")
    if not key:
        env = V7.parent / ".env"
        if env.exists():
            for line in env.read_text(encoding="utf-8").splitlines():
                if line.strip().startswith("ROBLOX_API_KEY="):
                    key = line.split("=", 1)[1].strip().strip('"').strip("'")
    if not key:
        raise SystemExit("ROBLOX_API_KEY not set (environment or C:\\AI-Vid\\.env); create an Open Cloud key with "
                         "the legacy-asset:manage scope at create.roblox.com/credentials")
    return key


EXT = {"application/octet-stream": "bin", "image/png": "png", "image/jpeg": "jpg", "model/gltf-binary": "glb"}


def roblox_get(asset_id):
    if not str(asset_id).isdigit():
        raise ValueError(f"bad asset id {asset_id!r}")
    meta, _ = _get(f"https://apis.roblox.com/asset-delivery-api/v1/assetId/{asset_id}",
                   headers={"x-api-key": _roblox_key()})
    loc = json.loads(meta).get("location")
    if not loc:
        raise RuntimeError(f"{asset_id}: no download location (not authorised for this key, or not ready)")
    data, ctype = _get(loc, timeout=180)
    ext = EXT.get(ctype.split(";")[0], "bin")
    if data[:8] == b"<roblox!":
        ext = "rbxm"
    elif data[:12].startswith(b"version "):
        ext = "mesh"
    out = CUSTOM / "roblox" / f"{asset_id}.{ext}"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    _credit(f"- roblox/{asset_id}.{ext} — roblox.com asset {asset_id} via Open Cloud — check the creator's terms — "
            f"fetched {date.today()}")
    return out


def main(argv):
    if len(argv) >= 3 and argv[0] == "polyfork" and argv[1] == "search":
        for s in polyfork_search(argv[2:]):
            print(s)
    elif len(argv) == 3 and argv[0] == "polyfork" and argv[1] == "get":
        print(polyfork_get(argv[2]))
    elif len(argv) >= 2 and argv[0] == "roblox":
        for a in argv[1:]:
            print(roblox_get(a))
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
