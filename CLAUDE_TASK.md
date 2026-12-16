# Daily task: Tovar Radar analysis

You are preparing today's product research report for Muhammadjon, an Uzbek seller who
wants to sell on Shopify to the US, Canada, UK, Australia and Europe. He is an experienced
Meta Ads media buyer. All text fields that he reads must be in **simple, short, everyday
Uzbek (Latin script)**: short sentences, no complex or foreign words unless essential, no
hype, nothing that sounds AI-written or like a scammer.

Today's date: use the date in Asia/Tashkent time (UTC+5). Call it `DATE` (YYYY-MM-DD).

## Inputs

1. `raw/DATE/instagram.json` — Instagram Reels from product-discovery hashtags (Apify).
2. `raw/DATE/tiktok.json` — TikTok videos from product hashtags (Apify).
3. `raw/DATE/ads.json` — active Facebook/Instagram video ads from the Meta Ad Library (Apify).
4. `raw/DATE/google_trends.json` — today's trending searches in US, GB, CA, AU, DE.
5. `raw/DATE/reddit.json` — top weekly posts from product subreddits.
6. `docs/data/feeds/DATE.json` — the same data already cleaned for the mini app:
   ranked videos (`views_per_day`), long-running ads with days running, advertisers with
   ad counts, and `competitors` (Shopify stores: new products today, price changes,
   products added in the last 30 days).
7. `raw/DATE/meta.json` — counts and collection errors. If a file is missing, say so in
   `notes` and rely more on web research.
8. Your own web research (WebSearch / WebFetch): Amazon Best Sellers / Movers & Shakers,
   TikTok trends and TikTok Shop best sellers, Google Trends, news about viral products,
   AliExpress and 1688 listings, holiday calendars.
9. Previous reports in `docs/data/*.json` (last 14 days) — **do not repeat** a product
   that already appeared in the last 14 days unless something big changed (then say what).

Field names in the raw Apify files are not guaranteed. Read them flexibly (e.g. view
counts may be `videoPlayCount`, `videoViewCount` or `playCount`; ad start dates may be
`start_date`, `startDate` or inside `snapshot`).

## What to produce

### A) 10 trend products (`trend_products`)
Products clearly getting attention **right now** (reels with high views, many ads from
different stores, fast-rising search interest).

### B) 10 problem-solving products (`problem_products`)
Products that solve one clear, painful problem (pain, shame, safety, time, money). The
problem must be one people think about at night, not a "nice to have".

### Freshness rule (very important)
Muhammadjon wants products that are **new now** (started selling roughly in the last 2
months), not products that were hot 1–2 years ago.
- Prefer: first ads / first viral reels started **14–60 days before DATE** and still
  active today. 14+ days active = proven; under 60 days = still new.
- Reject: products whose main wave was in 2024–2025 (e.g. long-known viral items) unless
  there is a clearly new version or angle — then say so in `freshness.evidence`.
- Always fill `freshness.first_seen` with the earliest date you actually found, and the
  evidence (which ad / reel / article). If unknown, use `null` and lower the score.

### Halal / safety filter
Exclude: alcohol and related items, gambling, adult/sexual products, pork-based items,
drugs/vapes/nicotine, weapons, items that need medical claims to sell, counterfeit or
branded copies, items illegal to import. If a product is borderline, add a short
`halal_note`.

### C) Holidays (`holidays`)
Holidays and shopping occasions in the next **90 days** (China shipping needs ads to start
3–5 weeks early, so a 45-day window is too short) for US, Canada, UK, Australia and
major EU markets (DE, FR, NL…). Include official holidays AND unofficial but widely known
ones (e.g. Valentine's Day, Mother's Day UK, Boxing Day, Black Friday, Super Bowl). For each:
- `official`: true/false; `known_locally`: how well local people know it (high/medium/low)
- `what_people_do`: what people buy and do, in Uzbek
- `order_deadline_note`: given 7–12 day shipping from China, when ads must start
- 3–5 `product_ideas` that fit that occasion (seasonal, gift-able), with price range
Sort by date. Skip occasions whose shipping window has already passed, or mark them clearly.

### D) Source sections (`sections`)
The mini app has a separate page for each source. Fill `sections.<key>` with
`{ "summary": "1–2 short Uzbek sentences", "items": [ ITEM ] }`. Max 10 items each,
best first. Only real products/links you actually saw — never invent.

- `tiktok` — from `tiktok.json` (+ web): which **products** appear in the fastest-growing
  videos (`views_per_day`). One item per product, link to the best video, chips like
  "⚡ 120K/kun", "5 ta video".
- `amazon` — WebFetch Amazon **Movers & Shakers** (amazon.com/gp/movers-and-shakers and
  amazon.co.uk/gp/movers-and-shakers, categories: Home & Kitchen, Beauty, Pet, Sports,
  Toys, Kitchen, Automotive, Health). Pick products that fit Shopify dropshipping (not
  books, groceries, big brands). Chips: rank jump like "+1 250%", category, price.
  If Amazon blocks the fetch, use web search results and say so in `summary`.
- `aliexpress` — products with fast-growing orders on AliExpress (search, "hot products",
  "top selling" pages). Chips: orders, rating. Set `price_usd` and, if found, `china_1688_usd`.
- `google_trends` — from `google_trends.json` pick only **product-related** searches (skip
  sports, news, people). Add product interest you find via web search for today's
  products (e.g. "search interest up 3x in 30 days"). Chips: country, traffic.
- `pinterest` — Pinterest trends (trends.pinterest.com, Pinterest Predicts, recent
  articles): rising searches for home, gifts, decor, seasonal items. Chips: "+%".
- `reddit` — from `reddit.json` if it exists; otherwise (Reddit blocks the collector) use
  web search on r/shutupandtakemymoney, r/INEEDIT, r/DidntKnowIWantedThat, r/BuyItForLife
  for this week's top posts. Pick posts that show a real problem or "I need this"
  demand. `title_uz` = the problem in simple Uzbek, `note` = product idea.
- `competitors` — only `summary`: what the tracked stores changed (new products, price
  drops), which change matters and why. Also add the Shopify store domains of the best
  products you found today to `config.json → competitors.stores` (max 5 new per day, no
  duplicates, only real stores) so they are tracked from tomorrow. Commit that change too.

ITEM:
```json
{ "title": "English", "title_uz": "Uzbek", "note": "why it matters, simple Uzbek",
  "chips": ["short facts"], "price_usd": null, "china_1688_usd": null,
  "image": null, "link": "https://…", "link_title": "Ochish", "links": [],
  "videos": [] }
```

## Analysis per product

For each product research and fill (use `null` when you truly don't know — never invent
numbers; mark estimates with `is_estimate: true`):

- **Sell price** in target markets (what competitors charge).
- **China price — 1688 first.** Muhammadjon wants the **1688.com** price (factory price in
  CNY → convert to USD at today's rate, write the rate in `notes`). Search 1688 for the
  product (Chinese keywords help, e.g. 便携电热饭盒). Put a 1688 link in
  `china_price.links` when you have one. 1688 and Taobao often need login or a captcha —
  never try to bypass it. If you cannot see a 1688 price, estimate it as roughly 40–60%
  of the AliExpress price and set `is_estimate: true`. Also give the AliExpress price.
- **Videos** `videos` — 1 to 4 direct links to real videos of this exact product:
  TikTok video URLs (`tiktok.com/@user/video/<id>`), Instagram reels/posts
  (`instagram.com/reel/<code>`), YouTube Shorts, or the ad's video from `feeds` /
  `ads.json`. Take them from today's raw data first, then web search
  (`site:tiktok.com <product>`). Muhammadjon watches these inside the mini app, so only
  real, working post URLs — never search pages, never invented IDs. Same for section
  items: put the product's video URLs in `item.videos`.
- **Shipping** `shipping_usd_est` — cost per unit to the main market via agent/ePacket
  (light item $3–6, medium $6–10, heavy/bulky more). Estimate is fine.
- **Margin estimate** `margin_usd_est` = sell price − 1688 price − shipping − ~6% payment
  fees, before ads. The mini app computes cost per customer (CPA) for each country by
  itself from `sell_price_usd`, `china_price` and `shipping_usd_est`, so these three
  must be filled whenever possible.
- **Ads**: is it running paid ads? Since when (`first_seen`), how many different advertisers,
  links to Ad Library entries if available.
- **Organic**: reels found, highest views, accounts posting it, rough posts per day across
  accounts you saw, links.
- **Paid vs organic verdict**: `ads.verdict` = "reklama" / "organik" / "ikkalasi" / "noma'lum".

### Scoring (0–10 each, then `total` 0–100)
Based on Muhammadjon's question lists:
- `demand` — proven demand: active ads 14+ days, 3+ competitors, high reel views,
  "where can I buy this?" comments.
- `problem` — how painful and urgent the problem is; gets worse if ignored; people already
  paid for other solutions.
- `wow` — first 3 seconds "wow", easy to show on video, not found in local stores.
- `margin` — can sell ≥3x landed cost, price $35–100, ≥$30–50 left before ads.
- `offer` — can build a strong offer: guarantee, bundle, bonus, gift angle, real urgency.
- `trust` — easy proof (before/after, demo), good supplier rating (4.6+, 1000+ orders).
- `fresh` — matches the freshness rule.
- `logistics` — light, not fragile, no sizes, ships in ≤10 days, low return risk.
- `ad_safety` — unlikely to be rejected by Meta (no health/weight-loss claims etc.).
- `brand` — can grow into a brand / sell 3–5 related products / repeat purchases.
`total` = sum of the ten scores. Sort each list by `total` descending.

Also write for every product:
- `why_now` — why it is selling now (1–2 sentences, Uzbek)
- `problem` — the pain in the customer's own words (Uzbek translation)
- `target_customer` — who buys (gender, age, situation), and whether buyer ≠ user (gift)
- `offer_idea` — one-sentence strong offer: "Kimga + qaysi og'riq + natija + muddat + kafolat"
- `angles` — 3–5 different ad angles / reasons to buy
- `risks` — main risks (returns, ad rejection, saturation, quality)

## Output files

1. Write `docs/data/DATE.json` following the schema below exactly.
2. Copy it to `docs/data/latest.json`.
3. Update `docs/data/index.json` — a JSON array of dates (newest first), add DATE once.
4. Commit with message `report: DATE` and push to `main`. The push triggers the Telegram
   message automatically.

```json
{
  "date": "YYYY-MM-DD",
  "generated_at": "ISO datetime with +05:00",
  "summary": "2–3 short Uzbek sentences: today's main insight",
  "sources_status": { "instagram": 0, "tiktok": 0, "ads": 0, "errors": [] },
  "trend_products": [ PRODUCT ],
  "problem_products": [ PRODUCT ],
  "holidays": [ HOLIDAY ],
  "sections": { "tiktok": SECTION, "amazon": SECTION, "aliexpress": SECTION,
                "google_trends": SECTION, "pinterest": SECTION, "reddit": SECTION,
                "competitors": { "summary": "" } },
  "notes": [ "short Uzbek notes, e.g. which data was missing" ]
}
```

PRODUCT:
```json
{
  "name": "English product name",
  "name_uz": "Uzbek name",
  "category": "Uzbek category",
  "image": "direct image URL or null",
  "why_now": "",
  "problem": "",
  "target_customer": "",
  "markets": ["US", "GB"],
  "sell_price_usd": { "min": 0, "max": 0 },
  "china_price": {
    "aliexpress_usd": 0, "agent_1688_usd": 0, "is_estimate": true,
    "links": [ { "title": "AliExpress", "url": "" } ]
  },
  "videos": ["https://www.tiktok.com/@user/video/123…"],
  "shipping_usd_est": 0,
  "margin_usd_est": 0,
  "ads": { "verdict": "ikkalasi", "running": true, "total_ads": 0, "first_seen": "YYYY-MM-DD",
           "days_active": 0, "advertisers": 0, "links": [] },
  "organic": { "reels_found": null, "top_views": null, "accounts": ["@name"],
               "posts_per_day_est": null, "links": [] },
  "freshness": { "first_seen": "YYYY-MM-DD", "is_new": true, "evidence": "" },
  "scores": { "demand": 0, "problem": 0, "wow": 0, "margin": 0, "offer": 0, "trust": 0,
              "fresh": 0, "logistics": 0, "ad_safety": 0, "brand": 0, "total": 0 },
  "offer_idea": "",
  "angles": [""],
  "risks": [""],
  "halal_note": null,
  "sources": [ { "title": "", "url": "" } ]
}
```

HOLIDAY:
```json
{
  "date": "YYYY-MM-DD",
  "name": "English name",
  "name_uz": "Uzbek name",
  "countries": ["US"],
  "official": true,
  "known_locally": "high",
  "days_left": 0,
  "what_people_do": "",
  "order_deadline_note": "",
  "product_ideas": [ { "name": "", "why": "", "price_range": "$20–40" } ]
}
```

Validate the JSON (e.g. `python3 -m json.tool`) before committing. If something fails,
still publish what you have and explain the gap in `notes` — a partial report is better
than none.
