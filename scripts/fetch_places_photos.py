#!/usr/bin/env python3
"""
Fetch real venue photos for Rays Mekong research using Google Places API (New).
Usage:
  export GOOGLE_PLACES_API_KEY="YOUR_KEY_HERE"
  python3 scripts/fetch_places_photos.py --limit 50
"""
import argparse, json, os, time, urllib.request, urllib.parse
from PIL import Image
from io import BytesIO

REPO = "/Users/ray/rays-mekong"
OUT_DIR = os.path.join(REPO, "assets", "places")
os.makedirs(OUT_DIR, exist_ok=True)

def search_place_photo(api_key, name, area):
    url = "https://places.googleapis.com/v1/places:searchText"
    payload = json.dumps({
        "textQuery": f"{name} {area} Phnom Penh Cambodia",
        "maxResultCount": 1
    }).encode("utf-8")
    req = urllib.request.Request(url, data=payload, method="POST", headers={
        "Content-Type": "application/json",
        "X-Goog-Api-Key": api_key,
        "X-Goog-FieldMask": "places.id,places.displayName,places.photos,places.location"
    })
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    places = data.get("places") or []
    if not places:
        return None, None
    p = places[0]
    loc = p.get("location")
    photos = p.get("photos") or []
    if not photos:
        return None, loc
    photo_name = photos[0]["name"]
    media_url = f"https://places.googleapis.com/v1/{photo_name}/media?maxWidthPx=800&key={urllib.parse.quote(api_key)}"
    with urllib.request.urlopen(media_url, timeout=20) as mresp:
        img_bytes = mresp.read()
    return img_bytes, loc

def process_file(json_path, api_key, remaining):
    data = json.load(open(json_path, encoding="utf-8"))
    updated = 0
    for item in data:
        if remaining <= 0:
            break
        if item.get("realPhoto") and os.path.exists(os.path.join(REPO, item["realPhoto"])):
            continue
        try:
            img_bytes, loc = search_place_photo(api_key, item["name"], item.get("area", "Phnom Penh"))
            if loc:
                item["lat"] = round(float(loc["latitude"]), 6)
                item["lng"] = round(float(loc["longitude"]), 6)
            if img_bytes:
                im = Image.open(BytesIO(img_bytes)).convert("RGB")
                if im.width > 800:
                    im = im.resize((800, int(im.height * 800 / im.width)), Image.LANCZOS)
                rel = f"assets/places/{item['id']}.jpg"
                im.save(os.path.join(REPO, rel), "JPEG", quality=82, optimize=True)
                item["realPhoto"] = rel
                updated += 1
                remaining -= 1
                print(f"[OK] {item['name']} -> {rel}")
            else:
                print(f"[SKIP] No photo: {item['name']}")
            time.sleep(0.25)
        except Exception as e:
            print(f"[ERR] {item['name']}: {e}")
    if updated > 0:
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    return updated, remaining

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=50, help="Max photos to fetch per run (default 50 for free-tier safety)")
    args = parser.parse_args()
    api_key = os.environ.get("GOOGLE_PLACES_API_KEY", "").strip()
    if not api_key:
        print("ERROR: Set GOOGLE_PLACES_API_KEY first. Example:\n  export GOOGLE_PLACES_API_KEY='your_key'\n  python3 scripts/fetch_places_photos.py --limit 50")
        return
    rem = args.limit
    u1, rem = process_file(os.path.join(REPO, "data", "restaurants.json"), api_key, rem)
    u2, rem = process_file(os.path.join(REPO, "data", "city_guide.json"), api_key, rem)
    print(f"Done! Downloaded {u1 + u2} real photos.")
    if u1 + u2 > 0:
        os.utime(os.path.join(REPO, "data", "articles.json"), None)
        print("Triggered auto-publish!")

if __name__ == "__main__":
    main()
