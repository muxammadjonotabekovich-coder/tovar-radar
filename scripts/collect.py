"""Har kuni ma'lumot yig'adi (GitHub Actions ichida ishlaydi).

Manbalar:
  - Apify: Instagram Reels, TikTok videolar, Facebook Ads Library (APIFY_TOKEN kerak)
  - To'g'ridan-to'g'ri (bepul): Google Trends, Reddit, raqobatchi Shopify do'konlar

Natija:
  raw/YYYY-MM-DD/*.json            — xom ma'lumot (Claude tahlili uchun)
  raw/competitors/state.json       — raqobatchi do'konlarning oxirgi holati
  docs/data/feeds/YYYY-MM-DD.json  — mini ilova uchun tayyor ro'yxatlar
  docs/data/feeds/latest.json

Faqat Python standart kutubxonasi ishlatiladi.
"""

import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta

API = "https://api.apify.com/v2"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TASHKENT = timezone(timedelta(hours=5))
NOW = datetime.now(TASHKENT)
TODAY = NOW.strftime("%Y-%m-%d")
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")

MAX_STR = 1000   # juda uzun matnlarni qisqartirish (havolalar qisqartirilmaydi)
MAX_LIST = 10
MAX_DEPTH = 6

NOT_STORES = (
    "facebook.com", "instagram.com", "fb.me", "amazon.", "walmart.", "etsy.com", "ebay.",
    "tiktok.com", "youtube.com", "google.", "apple.com", "linktr.ee", "bit.ly", "wa.me",
)


# ---------------------------------------------------------------- yordamchilar

def trim(value, depth=0):
    """Javobni repo uchun ixchamlashtiradi, maydon nomlarini o'zgartirmaydi."""
    if depth > MAX_DEPTH:
        return None
    if isinstance(value, str):
        if value.startswith("http"):
            return value
        return value if len(value) <= MAX_STR else value[:MAX_STR] + "…"
    if isinstance(value, list):
        return [trim(v, depth + 1) for v in value[:MAX_LIST]]
    if isinstance(value, dict):
        return {k: trim(v, depth + 1) for k, v in value.items()}
    return value


def http_get(url, timeout=30, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def get_json(url, timeout=30, headers=None):
    return json.loads(http_get(url, timeout, headers).decode("utf-8", "replace"))


def save(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)


def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def parse_date(value):
    """ISO sana, unix soniya yoki None -> datetime (UTC)."""
    if value is None or value == "":
        return None
    try:
        if isinstance(value, (int, float)):
            return datetime.fromtimestamp(float(value), timezone.utc)
        s = str(value).replace("Z", "+00:00")
        d = datetime.fromisoformat(s)
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def days_since(value):
    d = parse_date(value)
    return None if d is None else max(0, (NOW - d).days)


def domain_of(url):
    if not url:
        return None
    url = url.strip()
    if "://" not in url:
        url = "https://" + url
    host = urllib.parse.urlparse(url).netloc.lower()
    host = host.split(":")[0]
    for p in ("www.", "shop.", "order.", "secure.", "cc.", "get.", "try."):
        if host.startswith(p) and host.count(".") >= 2:
            host = host[len(p):]
    return host or None


# ---------------------------------------------------------------- Apify

def apify(method, path, token, body=None, timeout=60):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(API + path, data=data, method=method)
    req.add_header("Authorization", f"Bearer {token}")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode())


def run_actor(actor, run_input, token, max_wait_s=900):
    run = apify("POST", f"/acts/{actor}/runs", token, run_input)["data"]
    waited, status = 0, run["status"]
    while status in ("READY", "RUNNING") and waited < max_wait_s:
        time.sleep(15)
        waited += 15
        status = apify("GET", f"/actor-runs/{run['id']}", token)["data"]["status"]
    if status != "SUCCEEDED":
        raise RuntimeError(f"{actor} yakunlanmadi: holati {status}")
    return apify("GET", f"/datasets/{run['defaultDatasetId']}/items?clean=true&format=json",
                 token, timeout=120)


def apify_usage(token):
    """Oylik sarf va limit ($)."""
    d = apify("GET", "/users/me/limits", token)["data"]
    used = (d.get("current") or {}).get("monthlyUsageUsd")
    limit = (d.get("limits") or {}).get("maxMonthlyUsageUsd")
    return {"used_usd": round(used or 0, 2), "limit_usd": limit}


def ads_library_url(country, query):
    params = {
        "active_status": "active", "ad_type": "all", "country": country,
        "media_type": "video", "q": f'"{query}"', "search_type": "keyword_exact_phrase",
    }
    return "https://www.facebook.com/ads/library/?" + urllib.parse.urlencode(params)


# ---------------------------------------------------------------- tayyor ro'yxatlar (feed)

def feed_instagram(items):
    out = []
    for i in items:
        views = i.get("videoPlayCount") or i.get("videoViewCount") or i.get("igPlayCount")
        out.append({
            "url": i.get("url"),
            "image": i.get("displayUrl") or ((i.get("images") or [None])[0]),
            "video": i.get("videoUrl"),
            "caption": (i.get("caption") or "")[:220],
            "views": views,
            "likes": i.get("likesCount"),
            "comments": i.get("commentsCount"),
            "shares": i.get("sharesCount"),
            "author": i.get("ownerUsername"),
            "posted": (i.get("timestamp") or "")[:10] or None,
            "age_days": days_since(i.get("timestamp")),
            "hashtag": (i.get("inputUrl") or "").rstrip("/").split("/")[-1] or None,
        })
    return rank_videos(out)


def feed_tiktok(items):
    out = []
    for i in items:
        author = i.get("authorMeta") or {}
        video = i.get("videoMeta") or {}
        created = i.get("createTimeISO") or i.get("createTime")
        out.append({
            "url": i.get("webVideoUrl"),
            "image": video.get("coverUrl") or video.get("originalCoverUrl"),
            "caption": (i.get("text") or "")[:220],
            "views": i.get("playCount"),
            "likes": i.get("diggCount"),
            "comments": i.get("commentCount"),
            "shares": i.get("shareCount"),
            "author": author.get("name") or author.get("nickName"),
            "posted": (parse_date(created) or NOW).strftime("%Y-%m-%d") if created else None,
            "age_days": days_since(created),
            "is_ad": bool(i.get("isAd")),
            "shop": bool(i.get("hasTikTokShopProduct")),
            "video": (i.get("mediaUrls") or [None])[0],
            "id": i.get("id"),
            "hashtag": (i.get("searchHashtag") or {}).get("name")
                       if isinstance(i.get("searchHashtag"), dict) else i.get("input"),
        })
    return rank_videos(out)


def rank_videos(rows):
    """Tezlik: kuniga o'rtacha ko'rish. Yangi va tez o'sayotgan video yuqorida."""
    for r in rows:
        age = max(1, r.get("age_days") or 30)
        r["views_per_day"] = int((r.get("views") or 0) / age)
        # ko'rish soni yo'q bo'lsa, like bo'yicha saralash (taxminan 1 like = 25 ko'rish)
        r["_rank"] = r["views_per_day"] or int((r.get("likes") or 0) * 25 / age)
    rows = [r for r in rows if r.get("url")]
    seen, uniq = set(), []
    for r in sorted(rows, key=lambda r: r["_rank"], reverse=True):
        if r["url"] not in seen:
            seen.add(r["url"])
            uniq.append(r)
    for r in uniq:
        r.pop("_rank", None)
    return uniq


def feed_ads(items):
    ads, per_domain = [], {}
    for a in items:
        s = a.get("snapshot") or {}
        videos = s.get("videos") or []
        v = videos[0] if videos else {}
        images = s.get("images") or []
        cards = s.get("cards") or []
        link = s.get("linkUrl") or (cards[0].get("linkUrl") if cards else None)
        dom = domain_of(link) or domain_of(s.get("caption"))
        start = a.get("startDateFormatted") or a.get("startDate")
        body = (s.get("body") or {}).get("text") if isinstance(s.get("body"), dict) else s.get("body")
        if not body and cards:
            body = cards[0].get("body")
        ad_id = a.get("adArchiveID") or a.get("adArchiveId")
        title = s.get("title") or (cards[0].get("title") if cards else None)
        if title and "{{" in title:
            title = None  # katalog reklamasining shabloni
        if body and "{{" in body:
            body = None
        row = {
            "page": a.get("pageName") or s.get("pageName"),
            "domain": dom,
            "link": link,
            "title": title,
            "text": (body or "")[:300],
            "cta": s.get("ctaText"),
            "start": (str(start) or "")[:10] if start else None,
            "days": days_since(start),
            "active": a.get("isActive"),
            "copies": a.get("collationCount") or 1,
            "platforms": a.get("publisherPlatform") or [],
            "video": v.get("videoSdUrl") or v.get("videoHdUrl"),
            "image": v.get("videoPreviewImageUrl")
                     or (images[0].get("originalImageUrl") if images else None)
                     or (cards[0].get("videoPreviewImageUrl") or cards[0].get("originalImageUrl") if cards else None),
            "library": f"https://www.facebook.com/ads/library/?id={ad_id}" if ad_id else None,
            "country": parse_country(a.get("inputUrl")),
        }
        ads.append(row)
        if dom:
            p = per_domain.setdefault(dom, {"domain": dom, "page": row["page"], "ads": 0, "copies": 0,
                                            "oldest_days": 0, "newest_days": None})
            p["ads"] += 1
            p["copies"] += row["copies"]
            if row["days"] is not None:
                p["oldest_days"] = max(p["oldest_days"], row["days"])
                p["newest_days"] = row["days"] if p["newest_days"] is None else min(p["newest_days"], row["days"])
    # bir xil reklamaning takrorlarini olib tashlash
    seen, uniq = set(), []
    for r in sorted(ads, key=lambda r: (r["days"] or 0), reverse=True):
        key = (r["domain"], r["title"], r["text"][:80])
        if key not in seen:
            seen.add(key)
            uniq.append(r)
    sellers = sorted(per_domain.values(), key=lambda p: (p["ads"], p["oldest_days"]), reverse=True)
    return {
        "long_running": [r for r in uniq if (r["days"] or 0) >= 30][:40],
        "new": sorted([r for r in uniq if r["days"] is not None and r["days"] < 30],
                      key=lambda r: r["days"])[:30],
        "advertisers": sellers[:40],
    }


def parse_country(url):
    try:
        return urllib.parse.parse_qs(urllib.parse.urlparse(url).query).get("country", [None])[0]
    except Exception:
        return None


# ---------------------------------------------------------------- bepul manbalar

def google_trends(geos):
    ns = {"ht": "https://trends.google.com/trending/rss"}
    out = []
    for geo in geos:
        xml = http_get(f"https://trends.google.com/trending/rss?geo={geo}")
        root = ET.fromstring(xml)
        for item in root.iter("item"):
            news = item.find("ht:news_item", ns)
            out.append({
                "geo": geo,
                "term": (item.findtext("title") or "").strip(),
                "traffic": (item.findtext("ht:approx_traffic", namespaces=ns) or "").strip(),
                "news_title": news.findtext("ht:news_item_title", namespaces=ns) if news is not None else None,
                "news_url": news.findtext("ht:news_item_url", namespaces=ns) if news is not None else None,
                "link": "https://trends.google.com/trends/explore?geo=" + geo + "&date=now%207-d&q="
                        + urllib.parse.quote((item.findtext("title") or "").strip()),
            })
    return out


def reddit(subs, limit):
    out, errors = [], []
    for sub in subs:
        url = f"https://www.reddit.com/r/{sub}/top.json?t=week&limit={limit}&raw_json=1"
        try:
            data = get_json(url, headers={"User-Agent": "tovar-radar/1.0 (product research)"})
        except Exception as e:
            errors.append(f"r/{sub}: {e}")
            continue
        for c in (data.get("data") or {}).get("children", []):
            d = c.get("data") or {}
            thumb = d.get("thumbnail") or ""
            out.append({
                "sub": sub,
                "title": d.get("title"),
                "ups": d.get("ups"),
                "comments": d.get("num_comments"),
                "link": "https://www.reddit.com" + (d.get("permalink") or ""),
                "url": d.get("url"),
                "image": thumb if thumb.startswith("http") else None,
                "age_days": days_since(d.get("created_utc")),
            })
    out.sort(key=lambda r: r.get("ups") or 0, reverse=True)
    return out, errors


def shopify_products(domain):
    """Shopify do'konning ochiq /products.json ro'yxati. Shopify bo'lmasa xato beradi."""
    items, page = [], 1
    while page <= 2:
        data = get_json(f"https://{domain}/products.json?limit=250&page={page}", timeout=25)
        batch = data.get("products")
        if batch is None:
            raise ValueError("Shopify emas")
        items.extend(batch)
        if len(batch) < 250:
            break
        page += 1
    out = {}
    for p in items:
        variants = p.get("variants") or []
        prices = [float(v["price"]) for v in variants if v.get("price")]
        compare = [float(v["compare_at_price"]) for v in variants if v.get("compare_at_price")]
        images = p.get("images") or []
        out[str(p["id"])] = {
            "title": p.get("title"),
            "handle": p.get("handle"),
            "price": min(prices) if prices else None,
            "compare_at": max(compare) if compare else None,
            "created": (p.get("created_at") or "")[:10] or None,
            "image": images[0].get("src") if images else None,
            "type": p.get("product_type") or None,
        }
    return out


def competitors(cfg_comp, ad_domains, state):
    """Raqobatchi do'konlarni tekshiradi: yangi tovar va narx o'zgarishi."""
    stores = state.setdefault("stores", {})
    manual = [domain_of(u) for u in cfg_comp.get("stores", []) if domain_of(u)]
    for d in manual:
        stores.setdefault(d, {"source": "siz qo'shgan"})
        stores[d]["source"] = "siz qo'shgan"
    # reklamadan topilgan yangi domenlarni tekshirish
    checked_new = 0
    for d in ad_domains:
        if not d or any(x in d for x in NOT_STORES) or d in stores:
            continue
        if checked_new >= cfg_comp.get("max_new_checks_per_day", 15):
            break
        stores[d] = {"source": "reklamadan topildi"}
        checked_new += 1

    max_stores = cfg_comp.get("max_stores", 40)
    result, errors = [], []
    active = [d for d in manual]
    active += [d for d, s in stores.items() if d not in active and s.get("is_shopify") is not False]
    # Shopify bo'lmaganlarni 14 kunda bir marta qayta tekshirish
    for d, s in stores.items():
        if d not in active and s.get("is_shopify") is False:
            ds = days_since(s.get("checked"))
            if ds is None or ds >= 14:
                active.append(d)
    for d in active[:max_stores]:
        s = stores[d]
        try:
            prods = shopify_products(d)
        except Exception as e:
            s["is_shopify"] = False
            s["checked"] = TODAY
            s.pop("products", None)
            if s.get("source") == "siz qo'shgan":
                errors.append(f"{d}: {e}")
            continue
        old = s.get("products")
        s["is_shopify"] = True
        s["checked"] = TODAY
        if not s.get("currency"):
            s["currency"] = store_currency(d)
        new_items, price_changes = [], []
        if old is not None:
            for pid, p in prods.items():
                if pid not in old:
                    new_items.append(p)
                elif real_change(old[pid].get("price"), p.get("price")):
                    price_changes.append({**p, "old_price": old[pid].get("price")})
        # bir xil nomli tovarlarni bitta qilib ko'rsatish
        seen_t = set()
        price_changes = [x for x in price_changes if not (x["title"] in seen_t or seen_t.add(x["title"]))]
        recent = sorted([p for p in prods.values() if p.get("created") and days_since(p["created"]) is not None
                         and days_since(p["created"]) <= 30],
                        key=lambda p: p["created"], reverse=True)
        s["products"] = prods
        s.setdefault("first_tracked", TODAY)
        url = f"https://{d}"
        result.append({
            "domain": d,
            "url": url,
            "source": s.get("source"),
            "first_tracked": s["first_tracked"],
            "products_count": len(prods),
            "currency": s.get("currency") or "USD",
            "new_today": [with_link(url, p) for p in new_items][:20],
            "price_changes": [with_link(url, p) for p in price_changes][:20],
            "recent_30d": [with_link(url, p) for p in recent][:10],
            "products": [with_link(url, p) for p in newest_first(prods)][:40],
            "price_min": min(prices) if (prices := [p["price"] for p in prods.values() if p.get("price")]) else None,
            "price_max": max(prices) if prices else None,
            "price_avg": round(sum(prices) / len(prices), 2) if prices else None,
        })
    result.sort(key=lambda r: (len(r["new_today"]) + len(r["price_changes"]), len(r["recent_30d"])), reverse=True)
    return result, errors


def real_change(old, new):
    """Kurs tebranishi emas, haqiqiy narx o'zgarishi: kamida 3% va $0.5."""
    if old is None or new is None:
        return False
    return abs(new - old) >= 0.5 and abs(new - old) / max(old, 0.01) >= 0.03


def store_currency(domain):
    try:
        return get_json(f"https://{domain}/meta.json", timeout=15).get("currency")
    except Exception:
        return None


def newest_first(prods):
    return sorted(prods.values(), key=lambda p: p.get("created") or "", reverse=True)


def with_link(store_url, p):
    return {**p, "link": f"{store_url}/products/{p.get('handle')}" if p.get("handle") else store_url}


# ---------------------------------------------------------------- videolarni saqlash

def gh_api(method, url, token, body=None, data=None, ctype=None, timeout=120):
    req = urllib.request.Request(url, method=method, data=data if data is not None else
                                 (json.dumps(body).encode() if body is not None else None))
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Accept", "application/vnd.github+json")
    if ctype or body is not None:
        req.add_header("Content-Type", ctype or "application/json")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
        return json.loads(raw) if raw else {}


def mirror_videos(jobs, apify_token, keep_days=5, max_mb=40):
    """Videolarni GitHub Releases'ga yuklaydi, shunda ular O'zbekistonda ham, havolasi eskirgandan
    keyin ham ochiladi (TikTok O'zbekistonda yopiq, Instagram/Facebook havolalari 1–3 kunda eskiradi).
    jobs: [(row, name)] — row["video"] manba, muvaffaqiyatli bo'lsa row["video"] almashtiriladi."""
    gh = os.environ.get("GITHUB_TOKEN")
    repo = os.environ.get("GITHUB_REPOSITORY")
    if not gh or not repo or not jobs:
        return {"mirrored": 0, "skipped": "GITHUB_TOKEN yo'q" if not gh else None}
    api = f"https://api.github.com/repos/{repo}"
    tag = f"videos-{TODAY}"
    try:
        rel = gh_api("GET", f"{api}/releases/tags/{tag}", gh)
    except urllib.error.HTTPError:
        rel = gh_api("POST", f"{api}/releases", gh, {
            "tag_name": tag, "name": f"Videolar {TODAY}", "prerelease": True,
            "body": "Tovar Radar: shu kunning reklama va trend videolari (avtomatik)."})
    existing = {a["name"]: a["browser_download_url"] for a in rel.get("assets", [])}
    upload = rel["upload_url"].split("{")[0]

    def work(job):
        row, name = job
        fname = re.sub(r"[^A-Za-z0-9_.-]", "_", name)[:80] + ".mp4"
        if fname in existing:
            row["video"] = existing[fname]
            return True
        src = row.get("video")
        if not src:
            return False
        try:
            headers = {"Authorization": f"Bearer {apify_token}"} if "api.apify.com" in src and apify_token else {}
            blob = http_get(src, timeout=90, headers=headers)
            if len(blob) < 20_000 or len(blob) > max_mb * 1_000_000:
                return False
            asset = gh_api("POST", f"{upload}?name={fname}", gh, data=blob, ctype="video/mp4", timeout=300)
            row["video"] = asset["browser_download_url"]
            row["video_saved"] = True
            return True
        except Exception as e:
            print("video:", name, e)
            return False

    with ThreadPoolExecutor(6) as ex:
        ok = sum(ex.map(work, jobs))

    # eski kunlarning videolarini o'chirish
    try:
        for r in gh_api("GET", f"{api}/releases?per_page=50", gh):
            t = r.get("tag_name", "")
            if t.startswith("videos-") and (days_since(t[7:]) or 0) > keep_days:
                gh_api("DELETE", f"{api}/releases/{r['id']}", gh)
                gh_api("DELETE", f"{api}/git/refs/tags/{t}", gh)
    except Exception as e:
        print("eski videolarni o'chirish:", e)
    return {"mirrored": ok, "total": len(jobs)}


# ---------------------------------------------------------------- asosiy

def main():
    cfg = load(os.path.join(ROOT, "config.json"), {})
    out_dir = os.path.join(ROOT, "raw", TODAY)
    os.makedirs(out_dir, exist_ok=True)
    meta = {"date": TODAY, "collected_at": NOW.isoformat(), "errors": [], "skipped": []}
    feed = {"date": TODAY, "collected_at": NOW.isoformat()}
    token = os.environ.get("APIFY_TOKEN")

    # Apify oylik sarfini tekshirish
    budget_ok = True
    if token:
        try:
            usage = apify_usage(token)
            feed["apify"] = usage
            stop = cfg.get("apify_stop_at_usd", 4.5)
            if usage["used_usd"] >= stop:
                budget_ok = False
                meta["skipped"].append(f"Apify oylik sarf ${usage['used_usd']} — ${stop} dan oshdi, "
                                       "Instagram va TikTok bugun o'tkazib yuborildi")
        except Exception as e:
            meta["errors"].append(f"apify_usage: {e}")
    else:
        meta["errors"].append("APIFY_TOKEN topilmadi")

    # 1) Instagram Reels
    ig = cfg.get("instagram") or {}
    if token and budget_ok and ig.get("enabled", True):
        try:
            items = run_actor(ig["actor"], {"hashtags": ig["hashtags"], "resultsType": "reels",
                                            "resultsLimit": ig["results_per_hashtag"]}, token)
            items = [trim(i) for i in items]
            save(os.path.join(out_dir, "instagram.json"), items)
            meta["instagram_count"] = len(items)
            feed["instagram"] = feed_instagram(items)[:40]
        except Exception as e:
            meta["errors"].append(f"instagram: {e}")

    # 2) TikTok videolar
    tt = cfg.get("tiktok") or {}
    if token and budget_ok and tt.get("enabled", True):
        try:
            items = run_actor(tt["actor"], {
                "hashtags": tt["hashtags"],
                "resultsPerPage": tt["results_per_hashtag"],
                "shouldDownloadVideos": True,   # TikTok O'zbekistonda yopiq — videoni o'zimiz saqlaymiz
                "shouldDownloadCovers": False,
                "shouldDownloadAvatars": False,
                "shouldDownloadMusicCovers": False,
                "shouldDownloadSlideshowImages": False,
            }, token)
            items = [trim(i) for i in items]
            save(os.path.join(out_dir, "tiktok.json"), items)
            meta["tiktok_count"] = len(items)
            feed["tiktok"] = feed_tiktok(items)[:40]
        except Exception as e:
            meta["errors"].append(f"tiktok: {e}")

    # 3) Facebook Ads Library
    ads = cfg.get("ads_library") or {}
    ad_domains = []
    if token and ads.get("enabled", True):
        try:
            items = run_actor(ads["actor"], {
                "startUrls": [{"url": ads_library_url(s["country"], s["q"])} for s in ads["searches"]],
                "resultsLimit": ads["results_per_search"],  # har bir qidiruv uchun
                "activeStatus": "active",
                "onlyAdsNewerThan": ads["newer_than"],
            }, token)
            items = [trim(i) for i in items]
            save(os.path.join(out_dir, "ads.json"), items)
            meta["ads_count"] = len(items)
            feed["ads"] = feed_ads(items)
            ad_domains = [a["domain"] for a in feed["ads"]["advertisers"]]
        except Exception as e:
            meta["errors"].append(f"ads_library: {e}")

    # 4) Google Trends (bepul)
    gt = cfg.get("google_trends") or {}
    if gt.get("enabled", True):
        try:
            rows = google_trends(gt.get("geos", ["US", "GB"]))
            save(os.path.join(out_dir, "google_trends.json"), rows)
            feed["google_trends"] = rows
            meta["google_trends_count"] = len(rows)
        except Exception as e:
            meta["errors"].append(f"google_trends: {e}")

    # 5) Reddit (hozircha o'chiq)
    rd = cfg.get("reddit") or {}
    if rd.get("enabled", True):
        rows, errs = reddit(rd.get("subreddits", []), rd.get("posts_per_sub", 10))
        if rows:
            save(os.path.join(out_dir, "reddit.json"), rows)
            feed["reddit"] = rows[:60]
        meta["reddit_count"] = len(rows)
        if errs and not rows:
            meta["errors"].append("reddit: " + "; ".join(errs[:3]))

    # 6) Raqobatchi do'konlar (bepul)
    cc = cfg.get("competitors") or {}
    if cc.get("enabled", True):
        state_path = os.path.join(ROOT, "raw", "competitors", "state.json")
        state = load(state_path, {})
        try:
            rows, errs = competitors(cc, ad_domains, state)
            save(state_path, state)
            feed["competitors"] = rows
            meta["competitors_count"] = len(rows)
            meta["errors"].extend(f"competitor {e}" for e in errs)
        except Exception as e:
            meta["errors"].append(f"competitors: {e}")

    # 7) Videolarni saqlash (TikTok, Instagram, reklamalar)
    jobs = []
    for i, r in enumerate(feed.get("tiktok") or []):
        jobs.append((r, f"tt_{r.get('id') or i}"))
    for i, r in enumerate(feed.get("instagram") or []):
        jobs.append((r, f"ig_{(r.get('url') or '').rstrip('/').split('/')[-1] or i}"))
    ads_feed = feed.get("ads") or {}
    for i, r in enumerate((ads_feed.get("long_running") or [])[:25] + (ads_feed.get("new") or [])[:15]):
        name = "ad_" + ((r.get("library") or "").split("id=")[-1] or str(i))
        jobs.append((r, name))
    try:
        meta["videos"] = mirror_videos([j for j in jobs if j[0].get("video")], token,
                                       keep_days=cfg.get("video_keep_days", 5))
    except Exception as e:
        meta["errors"].append(f"videos: {e}")

    feed["meta"] = {k: v for k, v in meta.items() if k not in ("date", "collected_at")}
    save(os.path.join(out_dir, "meta.json"), meta)
    feeds_dir = os.path.join(ROOT, "docs", "data", "feeds")
    save(os.path.join(feeds_dir, f"{TODAY}.json"), feed)
    save(os.path.join(feeds_dir, "latest.json"), feed)

    print(json.dumps(meta, ensure_ascii=False, indent=1))
    got = [k for k in ("instagram", "tiktok", "ads", "google_trends", "reddit", "competitors") if feed.get(k)]
    if not got:
        sys.exit(1)  # hech bir manba ishlamadi


if __name__ == "__main__":
    main()
