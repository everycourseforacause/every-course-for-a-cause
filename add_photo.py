#!/usr/bin/env python3
"""Add photos to a club's page.

    python add_photo.py wyndham IMG_1234.HEIC IMG_1235.jpg --alt "The 9th green at sunset"

Each photo is turned upright, shrunk to 1600 px on its long side (plus a 640 px thumbnail),
saved as a JPEG under assets/photos/<club-id>/, and stripped of everything but the
picture: no GPS location, camera details or timestamps go onto the website.
The photo is then listed under the club's "photos" in data/clubs.json; run build.py after.
Needs Pillow (pip install pillow), plus pillow-heif for iPhone HEIC photos.
"""
import argparse
import json
import pathlib
import sys

from PIL import Image, ImageOps

try:
    import pillow_heif
    pillow_heif.register_heif_opener()
except ImportError:
    pass

ROOT = pathlib.Path(__file__).resolve().parent
FULL, THUMB = 1600, 640


def save(img, path, size):
    im = img.copy()
    im.thumbnail((size, size), Image.LANCZOS)
    # A fresh image carries no EXIF, so nothing about where or when the photo was taken goes up.
    clean = Image.new("RGB", im.size)
    clean.paste(im)
    clean.save(path, "JPEG", quality=82, optimize=True, progressive=True)
    return clean.size


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("club", help="the club's id, as in its page address, e.g. wyndham")
    ap.add_argument("files", nargs="+", type=pathlib.Path)
    ap.add_argument("--alt", default="", help="a short description of the photo, for screen readers and Google")
    a = ap.parse_args()

    data = ROOT / "data" / "clubs.json"
    clubs = json.loads(data.read_text(encoding="utf-8"))
    club = next((c for c in clubs if c["id"] == a.club), None)
    if not club:
        sys.exit(f"No club with the id {a.club!r}. Ids are the last part of a club page's address.")
    photos = club.setdefault("photos", [])
    folder = ROOT / "assets" / "photos" / club["id"]
    folder.mkdir(parents=True, exist_ok=True)

    n = max([int(p["file"].rsplit("-", 1)[-1]) for p in photos] + [0])
    for f in a.files:
        n += 1
        name = f'{club["id"]}-{n}'
        with Image.open(f) as img:
            img = ImageOps.exif_transpose(img).convert("RGB")
            w, h = save(img, folder / f"{name}.jpg", FULL)
            save(img, folder / f"{name}-sm.jpg", THUMB)
        alt = a.alt or f'{club["name"]}'
        photos.append({"file": name, "w": w, "h": h, "alt": alt})
        kb = (folder / f"{name}.jpg").stat().st_size // 1024
        print(f"added {name}.jpg ({w}x{h}, {kb} KB) from {f.name}")

    # one club per line, the way the trip desk writes the file
    data.write_text("[\n" + ",\n".join(json.dumps(c, ensure_ascii=False) for c in clubs) + "\n]\n",
                    encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
