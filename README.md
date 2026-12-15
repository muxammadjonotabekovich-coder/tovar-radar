# 🛍 Tovar Radar

Har kuni 20 ta tovar (10 ta trend + 10 ta muammo-yechim) va yaqin bayramlar uchun
tavsiyalarni topib, Telegram botga yuboradi. Bot ichida mini ilova bor.

## Qanday ishlaydi

| Vaqt (Toshkent) | Nima bo'ladi |
|---|---|
| 11:00 | GitHub Apify orqali Instagram Reels va Facebook Ads Library ma'lumotini yig'adi |
| ~12:40 | Claude ma'lumotni tahlil qiladi, AliExpress narxlarini, bayramlarni qidiradi va hisobot yozadi |
| Hisobot tayyor bo'lishi bilan | Telegram bot sizga xabar yuboradi, "📱 Ilovada ochish" tugmasi bilan |

## Bir martalik sozlash

### 1. Telegram bot
1. Telegram'da **@BotFather** ni oching → `/newbot`.
2. Nom bering (masalan, `Tovar Radar`) va username (oxiri `bot` bilan tugasin).
3. BotFather bergan **token**ni nusxalang. Uni hech kimga, chatga ham yubormang.
4. Yangi botingizni oching va **Start** bosing.

### 2. Apify
1. **apify.com** da ro'yxatdan o'ting (bepul).
2. **Settings → API & Integrations** → **Personal API token**ni nusxalang.

### 3. GitHub maxfiy kalitlari
Repo → **Settings → Secrets and variables → Actions → New repository secret**:

| Nomi | Qiymati |
|---|---|
| `TELEGRAM_BOT_TOKEN` | BotFather bergan token |
| `APIFY_TOKEN` | Apify token |

### 4. Mini ilovani yoqish
Repo → **Settings → Pages** → Source: **Deploy from a branch** → Branch: `main`, papka: `/docs` → **Save**.

### 5. Sinab ko'rish
Repo → **Actions** → **"1 - Ma'lumot yig'ish (Apify)"** → **Run workflow**.

## Xarajat

Apify bepul tarifida oyiga $5 limit bor. Hozirgi sozlama (kuniga ~48 ta reels + ~20 ta
reklama) taxminan shu limitga sig'adi. Ko'proq ma'lumot kerak bo'lsa, `config.json`dagi
sonlarni oshiring — lekin unda Apify'ning pullik tarifi kerak bo'ladi.

## Sozlamalar

`config.json`:
- `instagram.hashtags` — qaysi heshteglar ko'riladi
- `instagram.results_per_hashtag` — har bir heshtegdan nechta reels
- `ads_library.searches` — Ads Library'da qaysi davlat va qaysi so'z bilan qidiriladi
- `ads_library.newer_than` — faqat shu muddat ichida boshlangan reklamalar

Tahlil qoidalari: `CLAUDE_TASK.md`.

## Muhim

- Repo **public** (ochiq) bo'lishi kerak, aks holda GitHub Pages bepul ishlamaydi.
  Ya'ni hisobotlarni havolani bilgan odam ko'ra oladi.
- Xitoy narxlari: AliExpress aniq, 1688 ko'pincha **taxmin** (* belgisi bilan).
- Sotuv sonlari hech qayerda ochiq ko'rsatilmaydi — ballar ko'rishlar, reklama muddati
  va raqobatchilar soniga qarab qo'yiladi.
