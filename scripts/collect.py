"""Har kuni Apify orqali Instagram Reels va Facebook Ads Library ma'lumotini yig'adi.

GitHub Actions ichida ishlaydi. Kerakli maxfiy kalit: APIFY_TOKEN.
Natija: raw/YYYY-MM-DD/instagram.json, ads.json, meta.json
Faqat Python standart kutubxonasi ishlatiladi.
"""

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta

API = "https://api.apify.com/v2"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TASHKENT = timezone(timedelta(hours=5))

MAX_STR = 1000   # juda uzun matnlarni qisqartirish
MAX_LIST = 10    # juda uzun ro'yxatlarni qisqartirish
MAX_DEPTH = 6


def trim(value, depth=0):
    """Apify javobini repo uchun ixchamlashtiradi, maydon nomlarini o'zgartirmaydi."""
    if depth > MAX_DEPTH:
        return None
    if isinstance(value, str):
        return value if len(value) <= MAX_STR else value[:MAX_STR] + "…"
    if isinstance(value, list):
        return [trim(v, depth + 1) for v in value[:MAX_LIST]]
    if isinstance(value, dict):
        return {k: trim(v, depth + 1) for k, v in value.items()}
    return value


def request(method, url, token, body=None, timeout=60):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", f"Bearer {token}")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode())


def run_actor(actor, run_input, token, max_wait_s=900):
    """Actorni ishga tushiradi, tugashini kutadi va natijalarni qaytaradi."""
    run = request("POST", f"{API}/acts/{actor}/runs", token, run_input)["data"]
    run_id = run["id"]
    waited = 0
    status = run["status"]
    while status in ("READY", "RUNNING") and waited < max_wait_s:
        time.sleep(15)
        waited += 15
        status = request("GET", f"{API}/actor-runs/{run_id}", token)["data"]["status"]
    if status != "SUCCEEDED":
        raise RuntimeError(f"{actor} yakunlanmadi: holati {status}")
    dataset_id = run["defaultDatasetId"]
    items = request(
        "GET",
        f"{API}/datasets/{dataset_id}/items?clean=true&format=json",
        token,
        timeout=120,
    )
    return items


def ads_library_url(country, query):
    params = {
        "active_status": "active",
        "ad_type": "all",
        "country": country,
        "media_type": "video",
        "q": f'"{query}"',
        "search_type": "keyword_exact_phrase",
    }
    return "https://www.facebook.com/ads/library/?" + urllib.parse.urlencode(params)


def main():
    token = os.environ.get("APIFY_TOKEN")
    if not token:
        print("APIFY_TOKEN topilmadi. GitHub Secrets'ga qo'shing.")
        sys.exit(1)

    with open(os.path.join(ROOT, "config.json"), encoding="utf-8") as f:
        cfg = json.load(f)

    today = datetime.now(TASHKENT).strftime("%Y-%m-%d")
    out_dir = os.path.join(ROOT, "raw", today)
    os.makedirs(out_dir, exist_ok=True)
    meta = {"date": today, "collected_at": datetime.now(TASHKENT).isoformat(), "errors": []}

    # 1) Instagram Reels (heshteg bo'yicha)
    ig = cfg["instagram"]
    try:
        items = run_actor(
            ig["actor"],
            {
                "hashtags": ig["hashtags"],
                "resultsType": "reels",
                "resultsLimit": ig["results_per_hashtag"],
            },
            token,
        )
        items = [trim(i) for i in items]
        with open(os.path.join(out_dir, "instagram.json"), "w", encoding="utf-8") as f:
            json.dump(items, f, ensure_ascii=False, indent=1)
        meta["instagram_count"] = len(items)
    except Exception as e:  # bitta manba ishlamasa, ikkinchisi davom etadi
        meta["errors"].append(f"instagram: {e}")

    # 2) Facebook Ads Library (faol, video, oxirgi 2 oyda boshlangan reklamalar)
    ads = cfg["ads_library"]
    try:
        items = run_actor(
            ads["actor"],
            {
                "startUrls": [{"url": ads_library_url(s["country"], s["q"])} for s in ads["searches"]],
                "resultsLimit": ads["results_per_search"] * len(ads["searches"]),
                "activeStatus": "active",
                "onlyAdsNewerThan": ads["newer_than"],
            },
            token,
        )
        items = [trim(i) for i in items]
        with open(os.path.join(out_dir, "ads.json"), "w", encoding="utf-8") as f:
            json.dump(items, f, ensure_ascii=False, indent=1)
        meta["ads_count"] = len(items)
    except Exception as e:
        meta["errors"].append(f"ads_library: {e}")

    with open(os.path.join(out_dir, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)

    print(json.dumps(meta, ensure_ascii=False))
    if len(meta["errors"]) == 2:
        sys.exit(1)  # ikkala manba ham ishlamadi


if __name__ == "__main__":
    main()
