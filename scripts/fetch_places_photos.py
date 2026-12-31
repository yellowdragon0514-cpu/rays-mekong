#!/usr/bin/env python3
"""
Fetch real venue photos for Rays Mekong Research using Google Places API (New).
Usage:
  export GOOGLE_PLACES_API_KEY="YOUR_KEY_HERE"
  python3 scripts/fetch_places_photos.py --limit 50
"""
import argparse, json, os, time, urllib.request, urllib.parse, urllib.error
from PIL import Image
from io import BytesIO

REPO = "/Users/ray/rays-mekong"
OUT_DIR = os.path.join(REPO, "assets", "places")
os.makedirs(OUT_DIR, exist_ok=True)

def get_place_photos_via_details(api_key, place_id):
    url = f"https://places.googleapis.com/v1/places/{urllib.parse.quote(place_id)}"
    req = urllib.request.Request(url, method="GET", headers={
        "X-Goog-Api-Key": api_key,
        "X-Goog-FieldMask": "id,photos"
    })
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data.get("photos") or []

def search_place_photo(api_key, name, area, debug=False):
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
    if not photos and p.get("id"):
        if debug:
            print(f"  [DEBUG] searchText had no photos for {p.get('displayName',{}).get('text')}; trying Place Details...")
        photos = get_place_photos_via_details(api_key, p["id"])
    if not photos:
        if debug:
            print(f"  [DEBUG] Still no photos for place id={p.get('id')}")
        return None, loc
    photo_name = photos[0]["name"]
    media_url = f"https://places.googleapis.com/v1/{photo_name}/media?maxWidthPx=800&key={urllib.parse.quote(api_key)}"
    with urllib.request.urlopen(media_url, timeout=20) as mresp:
        img_bytes = mresp.read()
    return img_bytes, loc

def process_file(json_path, api_key, remaining, debug=False):
    data = json.load(open(json_path, encoding="utf-8"))
    updated = 0
    consec_errors = 0
    for item in data:
        if remaining <= 0:
            break
        if item.get("realPhoto") and os.path.exists(os.path.join(REPO, item["realPhoto"])):
            continue
        try:
            img_bytes, loc = search_place_photo(api_key, item["name"], item.get("area", "Phnom Penh"), debug=debug)
            consec_errors = 0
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
                print(f"[OK] {item['name']} -> {rel}", flush=True)
            else:
                print(f"[SKIP] No photo: {item['name']}", flush=True)
            time.sleep(0.15)
        except urllib.error.HTTPError as e:
            body = ""
            try:
                body = e.read().decode("utf-8", errors="ignore")[:300]
            except Exception:
                pass
            print(f"[HTTP {e.code}] {item['name']}: {body}", flush=True)
            consec_errors += 1
            if e.code in (401, 403) or consec_errors >= 5:
                print("[STOP] Stopping early due to API error.", flush=True)
                break
        except Exception as e:
            print(f"[ERR] {item['name']}: {e}", flush=True)
            consec_errors += 1
            if consec_errors >= 5:
                print("[STOP] Stopping early due to repeated errors.", flush=True)
                break
    if updated > 0:
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    return updated, remaining

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=50, help="Max photos to fetch per run")
    parser.add_argument("--debug", action="store_true", help="Print debug details")
    args = parser.parse_args()
    api_key = os.environ.get("GOOGLE_PLACES_API_KEY", "").strip()
    if not api_key:
        print("ERROR: Set GOOGLE_PLACES_API_KEY first.")
        return
    rem = args.limit
    u1, rem = process_file(os.path.join(REPO, "data", "restaurants.json"), api_key, rem, debug=args.debug)
    u2, rem = process_file(os.path.join(REPO, "data", "city_guide.json"), api_key, rem, debug=args.debug)
    print(f"Done! Downloaded {u1 + u2} real photos.")
    if u1 + u2 > 0:
        os.utime(os.path.join(REPO, "data", "articles.json"), None)
        print("Triggered auto-publish!")

if __name__ == "__main__":
    main()
