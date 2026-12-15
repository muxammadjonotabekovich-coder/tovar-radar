"""Telegram'ga xabar yuboradi.

Ishlatish:
  python scripts/notify.py            -> bugungi hisobot tayyorligi haqida xabar + mini ilova tugmasi
  python scripts/notify.py --error "matn"  -> xatolik haqida ogohlantirish

Kerakli maxfiy kalit: TELEGRAM_BOT_TOKEN
Ixtiyoriy: TELEGRAM_CHAT_ID (bo'lmasa, botga oxirgi yozgan odam topiladi)
"""

import json
import os
import sys
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

MONTHS = ["yanvar", "fevral", "mart", "aprel", "may", "iyun",
          "iyul", "avgust", "sentabr", "oktabr", "noyabr", "dekabr"]


def tg(method, token, payload):
    data = json.dumps(payload).encode()
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/{method}", data=data, method="POST"
    )
    req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode())


def find_chat_id(token):
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if chat_id:
        return chat_id
    updates = tg("getUpdates", token, {"limit": 100}).get("result", [])
    for upd in reversed(updates):
        msg = upd.get("message") or upd.get("edited_message")
        if msg and msg.get("chat", {}).get("type") == "private":
            chat_id = str(msg["chat"]["id"])
            # Telegram xabarlarni 24 soat saqlaydi: bu raqamni GitHub Variables'ga
            # TELEGRAM_CHAT_ID nomi bilan saqlab qo'ying (maxfiy emas).
            print(f"TELEGRAM_CHAT_ID topildi: {chat_id}")
            return chat_id
    raise RuntimeError("Chat topilmadi. Botga Telegram'da /start deb yozing.")


def miniapp_url():
    repo = os.environ.get("GITHUB_REPOSITORY", "")  # masalan: username/tovar-radar
    if "/" not in repo:
        return os.environ.get("MINIAPP_URL", "")
    owner, name = repo.split("/", 1)
    return f"https://{owner.lower()}.github.io/{name}/"


def uz_date(iso):
    y, m, d = iso.split("-")
    return f"{int(d)}-{MONTHS[int(m) - 1]}"


def build_message(report):
    lines = [f"🛍 <b>Bugungi tovarlar tayyor — {uz_date(report['date'])}</b>", ""]
    all_products = report.get("trend_products", []) + report.get("problem_products", [])
    top = sorted(all_products, key=lambda p: (p.get("scores") or {}).get("total") or 0, reverse=True)[:3]
    if top:
        lines.append("🔥 <b>Eng kuchli 3 tasi:</b>")
        for i, p in enumerate(top, 1):
            score = (p.get("scores") or {}).get("total")
            lines.append(f"{i}. {p.get('name_uz') or p.get('name')} — {score}/100")
        lines.append("")
    holidays = report.get("holidays", [])
    if holidays:
        h = holidays[0]
        lines.append(f"🎉 <b>Yaqin bayram:</b> {h.get('name_uz') or h.get('name')} — {h.get('days_left')} kun qoldi")
        lines.append("")
    lines.append(f"Jami: {len(report.get('trend_products', []))} ta trend + "
                 f"{len(report.get('problem_products', []))} ta muammo-yechim tovar.")
    try:
        with open(os.path.join(ROOT, "docs", "data", "feeds", "latest.json"), encoding="utf-8") as f:
            feed = json.load(f)
        comp = feed.get("competitors") or []
        new_n = sum(len(s.get("new_today", [])) for s in comp)
        price_n = sum(len(s.get("price_changes", [])) for s in comp)
        if comp:
            lines.append(f"👀 Raqobatchilar ({len(comp)} do'kon): {new_n} ta yangi tovar, {price_n} ta narx o'zgardi.")
        tt = feed.get("tiktok") or []
        if tt:
            lines.append(f"🎵 TikTok: {len(tt)} ta tez o'sayotgan video.")
        long_ads = ((feed.get("ads") or {}).get("long_running")) or []
        if long_ads:
            lines.append(f"📺 {len(long_ads)} ta reklama 30 kundan ko'p yuryapti.")
    except Exception:
        pass
    if report.get("summary"):
        lines += ["", report["summary"]]
    return "\n".join(lines)


def main():
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        print("TELEGRAM_BOT_TOKEN topilmadi.")
        sys.exit(1)
    chat_id = find_chat_id(token)
    url = miniapp_url()

    if len(sys.argv) > 1 and sys.argv[1] == "--error":
        text = "⚠️ <b>Tovar Radar:</b> " + (sys.argv[2] if len(sys.argv) > 2 else "ma'lumot yig'ishda xatolik.")
        tg("sendMessage", token, {"chat_id": chat_id, "text": text, "parse_mode": "HTML"})
        return

    with open(os.path.join(ROOT, "docs", "data", "latest.json"), encoding="utf-8") as f:
        report = json.load(f)

    payload = {"chat_id": chat_id, "text": build_message(report), "parse_mode": "HTML"}
    if url:
        payload["reply_markup"] = {
            "inline_keyboard": [[{"text": "📱 Ilovada ochish", "web_app": {"url": url}}]]
        }
        # Chat pastidagi doimiy "Ochish" tugmasi
        tg("setChatMenuButton", token, {
            "chat_id": chat_id,
            "menu_button": {"type": "web_app", "text": "Tovarlar", "web_app": {"url": url}},
        })
    tg("sendMessage", token, payload)
    print("Xabar yuborildi.")


if __name__ == "__main__":
    main()
