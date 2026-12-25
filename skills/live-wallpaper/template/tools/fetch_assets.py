"""Download every CC0 Poly Haven asset the coast-road scene uses (about 330 MB) into ../assets/polyhaven/.

  python tools/fetch_assets.py            download (files already complete are skipped, md5-checked)
  python tools/fetch_assets.py --list     print each file, its size and the total, without downloading

The car (assets/model/car.glb) and the driver (assets/human/eric/eric.glb) come from Sketchfab and need the user's
own Sketchfab login: see the wallpaper-car and wallpaper-driver skills.
"""
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

PH = Path(__file__).resolve().parent.parent / "assets" / "polyhaven"
UA = {"User-Agent": "live-wallpaper-asset-fetch/1.0"}
TOTAL = [0, 0]                                                            # files, bytes

HDRI = {"qwantani_sunset_puresky": "8k"}                                  # dusk sky with a low sun
TEXTURES = {"asphalt_02": "4k", "concrete_wall_003": "2k"}                # road, median barrier
MAPS = ("Diffuse", "Rough", "Displacement", "nor_gl")
MODELS = ["island_tree_02", "tree_small_02", "shrub_01", "shrub_02", "shrub_04",
          "grass_medium_01", "grass_medium_02", "boulder_01"]             # scattered by env.py, 2k glTF


def api(path):
    req = urllib.request.Request("https://api.polyhaven.com/" + path, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


def get(url, dest, md5, size, dry):
    TOTAL[0] += 1
    TOTAL[1] += size
    if dry:
        print(f"{size / 1e6:8.1f} MB  {dest.relative_to(PH.parent.parent)}  {url}")
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and hashlib.md5(dest.read_bytes()).hexdigest() == md5:
        print("ok (cached)", dest.name, flush=True)
        return
    tmp, h = dest.with_suffix(dest.suffix + ".part"), hashlib.md5()
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r, open(tmp, "wb") as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)
            h.update(chunk)
    if h.hexdigest() != md5:
        sys.exit(f"checksum mismatch: {dest}")
    tmp.replace(dest)
    print("downloaded", dest.name, dest.stat().st_size, flush=True)


def main(dry):
    for a, res in HDRI.items():
        f = api("files/" + a)["hdri"][res]["hdr"]
        get(f["url"], PH / a / f"{a}_{res}.hdr", f["md5"], f["size"], dry)
    for a, res in TEXTURES.items():
        files = api("files/" + a)
        for m in MAPS:
            f = files[m][res]["jpg"]
            get(f["url"], PH / a / Path(f["url"]).name, f["md5"], f["size"], dry)
    for a in MODELS:
        g = api("files/" + a)["gltf"]["2k"]["gltf"]
        get(g["url"], PH / a / f"{a}.gltf", g["md5"], g["size"], dry)          # env.py loads <name>/<name>.gltf
        for rel, v in g.get("include", {}).items():
            get(v["url"], PH / a / rel, v["md5"], v["size"], dry)
    print(f"{TOTAL[0]} files, {TOTAL[1] / 1e6:.0f} MB", "(--list: nothing downloaded)" if dry else "ALL DONE", flush=True)


if __name__ == "__main__":
    main("--list" in sys.argv)
