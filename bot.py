import asyncio
import html
import json
import logging
import os
import random
import re
import shlex
import sqlite3
import threading
import time
import urllib.request
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from telegram import (
    BotCommand,
    ChatMemberUpdated,
    ChatPermissions,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InputMediaPhoto,
    Update,
)
from telegram.error import BadRequest, Conflict, NetworkError, TimedOut
from telegram.ext import (
    ApplicationBuilder,
    CallbackQueryHandler,
    ChatMemberHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)
from telegram.request import HTTPXRequest

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)

BOT_TOKEN = os.getenv("BOT_TOKEN", "9170575134:AAGiZkhamk1cZgm2AEcF6gTUo2vMIQorvDE").strip()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
PORT = int(os.getenv("PORT", "10000"))
DB_PATH = os.getenv("DB_PATH", "group_bot.db")

ADMIN_EXCHANGE_USERNAME = "@kingslash2"
TELEBIRR_PHONE = "0913152765"

MAX_WARNINGS = 3
FLOOD_WINDOW_SECONDS = 5
WELCOME_DEDUP_SECONDS = 5
QUIZ_ROUND_LENGTH = 10
FOOTBALL_ROUND_LENGTH = 10
FOOTBALL_SECONDS_PER_QUESTION = 10
FAMOUS_START_THRESHOLD = 3

LINK_PATTERN = re.compile(r"(https?://\S+|www\.\S+|t\.me/\S+|@\w+)", re.IGNORECASE)
BILGINA_LONKO_PATTERN = re.compile(
    r"("
    r"ብልግና|ብልግን|lonko|lonkoo|lonkos|ሎንኮ|ሎንኮው|ሎንኮዎች|"
    r"ሸርሙጣ|ቁላ|ቂጥ|እምስ|ባለጌ|ስድብ|"
    r"porn|sex|xxx|nude|nudes|nsfw|fuck|bitch|slut|whore"
    r")",
    re.IGNORECASE,
)

IMG_DLS_2000_1 = "https://upload.wikimedia.org/wikipedia/commons/thumb/b/b4/Lionel-Messi-Argentina-2022-FIFA-World-Cup_%28cropped%29.jpg/500px-Lionel-Messi-Argentina-2022-FIFA-World-Cup_%28cropped%29.jpg"
IMG_DLS_2000_2 = "https://upload.wikimedia.org/wikipedia/commons/thumb/9/9c/Kylian_Mbapp%C3%A9_2019.jpg/500px-Kylian_Mbapp%C3%A9_2019.jpg"
IMG_DLS_2000_3 = "https://upload.wikimedia.org/wikipedia/commons/thumb/6/60/Erling_Haaland_2023_%28cropped%29.jpg/500px-Erling_Haaland_2023_%28cropped%29.jpg"
IMG_DLS_2000_4 = "https://upload.wikimedia.org/wikipedia/commons/thumb/c/c1/Mohamed_Salah_2018.jpg/500px-Mohamed_Salah_2018.jpg"

IMG_DLS_1500_1 = "https://upload.wikimedia.org/wikipedia/commons/thumb/6/65/Neymar_Jr._with_his_national_team%2C_a_friend_match_against_Croatia_%28cropped%29.jpg/500px-Neymar_Jr._with_his_national_team%2C_a_friend_match_against_Croatia_%28cropped%29.jpg"
IMG_DLS_1500_2 = "https://upload.wikimedia.org/wikipedia/commons/thumb/f/f3/Vinicius_Junior_2021.jpg/500px-Vinicius_Junior_2021.jpg"
IMG_DLS_1500_3 = "https://upload.wikimedia.org/wikipedia/commons/thumb/1/17/Jude_Bellingham_2023.jpg/500px-Jude_Bellingham_2023.jpg"

IMG_DLS_1000_1 = "https://upload.wikimedia.org/wikipedia/commons/thumb/2/2e/Harry_Kane_in_Russia_2018.jpg/500px-Harry_Kane_in_Russia_2018.jpg"

IMG_DLS_700_1 = "https://upload.wikimedia.org/wikipedia/commons/thumb/3/34/Bukayo_Saka_2023.jpg/500px-Bukayo_Saka_2023.jpg"

IMG_DLS_500_BEFORE_1 = "https://upload.wikimedia.org/wikipedia/commons/thumb/4/45/Kevin_De_Bruyne_201807091.jpg/500px-Kevin_De_Bruyne_201807091.jpg"
IMG_DLS_500_BEFORE_2 = "https://upload.wikimedia.org/wikipedia/commons/thumb/0/03/Luka_Modric_2018.jpg/500px-Luka_Modric_2018.jpg"
IMG_DLS_500_BEFORE_3 = "https://upload.wikimedia.org/wikipedia/commons/thumb/1/13/Robert_Lewandowski_2022.jpg/500px-Robert_Lewandowski_2022.jpg"
IMG_DLS_500_LAST = "https://upload.wikimedia.org/wikipedia/commons/thumb/9/96/Karim_Benzema_wearing_Real_Madrid_home_kit_2021.jpg/500px-Karim_Benzema_wearing_Real_Madrid_home_kit_2021.jpg"

IMG_EFOOT_2000 = "https://upload.wikimedia.org/wikipedia/commons/thumb/d/d7/Cristiano_Ronaldo_playing_for_Al_Nassr_FC_against_Persepolis%2C_September_2023_%28cropped%29.jpg/500px-Cristiano_Ronaldo_playing_for_Al_Nassr_FC_against_Persepolis%2C_September_2023_%28cropped%29.jpg"
IMG_EFOOT_1500 = "https://upload.wikimedia.org/wikipedia/commons/thumb/0/0a/Sadio_Mane_2018.jpg/500px-Sadio_Mane_2018.jpg"
IMG_EFOOT_1000 = "https://upload.wikimedia.org/wikipedia/commons/thumb/3/3e/Riyad_Mahrez_2019.jpg/500px-Riyad_Mahrez_2019.jpg"
IMG_EFOOT_700 = "https://upload.wikimedia.org/wikipedia/commons/thumb/5/51/Achraf_Hakimi_2022.jpg/500px-Achraf_Hakimi_2022.jpg"
IMG_EFOOT_500 = "https://upload.wikimedia.org/wikipedia/commons/thumb/2/2f/Pedri_2021.jpg/500px-Pedri_2021.jpg"

IMG_TIKTOK_2000 = "https://upload.wikimedia.org/wikipedia/commons/thumb/8/88/Phil_Foden_2022.jpg/500px-Phil_Foden_2022.jpg"
IMG_TIKTOK_1500 = "https://upload.wikimedia.org/wikipedia/commons/thumb/5/55/Son_Heung-min_01.jpg/500px-Son_Heung-min_01.jpg"
IMG_TIKTOK_1000 = "https://upload.wikimedia.org/wikipedia/commons/thumb/b/b4/Lionel-Messi-Argentina-2022-FIFA-World-Cup_%28cropped%29.jpg/500px-Lionel-Messi-Argentina-2022-FIFA-World-Cup_%28cropped%29.jpg"
IMG_TIKTOK_700 = "https://upload.wikimedia.org/wikipedia/commons/thumb/9/9c/Kylian_Mbapp%C3%A9_2019.jpg/500px-Kylian_Mbapp%C3%A9_2019.jpg"
IMG_TIKTOK_500 = "https://upload.wikimedia.org/wikipedia/commons/thumb/6/60/Erling_Haaland_2023_%28cropped%29.jpg/500px-Erling_Haaland_2023_%28cropped%29.jpg"

IMG_TELEGRAM_ACC = "https://upload.wikimedia.org/wikipedia/commons/thumb/2/2e/Harry_Kane_in_Russia_2018.jpg/500px-Harry_Kane_in_Russia_2018.jpg"
IMG_GOOGLE_ACC = "https://upload.wikimedia.org/wikipedia/commons/thumb/1/13/Robert_Lewandowski_2022.jpg/500px-Robert_Lewandowski_2022.jpg"
IMG_TG_VERIFIED = "https://upload.wikimedia.org/wikipedia/commons/thumb/0/0a/Sadio_Mane_2018.jpg/500px-Sadio_Mane_2018.jpg"

PAYMENT_DEMO_ALBUMS: dict[str, list[str]] = {
    "dls_2000": [IMG_DLS_2000_1, IMG_DLS_2000_2, IMG_DLS_2000_3, IMG_DLS_2000_4],
    "dls_1500": [IMG_DLS_1500_1, IMG_DLS_1500_2, IMG_DLS_1500_3],
    "dls_1000": [IMG_DLS_1000_1],
    "dls_700": [IMG_DLS_700_1],
    "dls_500": [IMG_DLS_500_BEFORE_1, IMG_DLS_500_BEFORE_2, IMG_DLS_500_BEFORE_3, IMG_DLS_500_LAST],
    "efoot_2000": [IMG_EFOOT_2000],
    "efoot_1500": [IMG_EFOOT_1500],
    "efoot_1000": [IMG_EFOOT_1000],
    "efoot_700": [IMG_EFOOT_700],
    "efoot_500": [IMG_EFOOT_500],
    "tiktok_2000": [IMG_TIKTOK_2000],
    "tiktok_1500": [IMG_TIKTOK_1500],
    "tiktok_1000": [IMG_TIKTOK_1000],
    "tiktok_700": [IMG_TIKTOK_700],
    "tiktok_500": [IMG_TIKTOK_500],
    "google_acc": [IMG_GOOGLE_ACC],
    "telegram_acc": [IMG_TELEGRAM_ACC],
    "tg_verified": [IMG_TG_VERIFIED],
}

DLS_SQUADS: dict[str, str] = {
    "2000": "⚽ <b>DLS Team — 2000 ብር</b>\nናሙና Screenshot (የ 2000 ብር Team — 4 ፎቶዎች)\n\nይህንን Team ይገዛሉ?",
    "1500": "⚽ <b>DLS Team — 1500 ብር</b>\nናሙና Screenshot (የ 1500 ብር Team — 3 ፎቶዎች)\n\nይህንን Team ይገዛሉ?",
    "1000": "⚽ <b>DLS Team — 1000 ብር</b>\nናሙና Screenshot (የ 1000 ብር Team)\n\nይህንን Team ይገዛሉ?",
    "700": "⚽ <b>DLS Team — 700 ብር</b>\nናሙና Screenshot (የ 700 ብር Team)\n\nይህንን Team ይገዛሉ?",
    "500": "⚽ <b>DLS Team — 500 ብር</b>\nናሙና Screenshot (የ 500 ብር Team)\n\nይህንን Team ይገዛሉ?",
}

EFOOTBALL_ACCOUNTS: dict[str, str] = {
    "2000": "🎮 <b>eFootball Account — 2000 ብር</b>\nናሙና Screenshot (የ 2000 ብር eFootball Account)\n\nይህንን አካውንት ይገዛሉ?",
    "1500": "🎮 <b>eFootball Account — 1500 ብር</b>\nናሙና Screenshot (የ 1500 ብር eFootball Account)\n\nይህንን አካውንት ይገዛሉ?",
    "1000": "🎮 <b>eFootball Account — 1000 ብር</b>\nናሙና Screenshot (የ 1000 ብር eFootball Account)\n\nይህንን አካውንት ይገዛሉ?",
    "700": "🎮 <b>eFootball Account — 700 ብር</b>\nናሙና Screenshot (የ 700 ብር eFootball Account)\n\nይህንን አካውንት ይገዛሉ?",
    "500": "🎮 <b>eFootball Account — 500 ብር</b>\nናሙና Screenshot (የ 500 ብር eFootball Account)\n\nይህንን አካውንት ይገዛሉ?",
}

TIKTOK_ACCOUNTS: dict[str, str] = {
    "2000": "🎵 <b>TikTok Account — 2000 ብር</b>\nናሙና Screenshot (የ 2000 ብር TikTok Account)\n\nይህንን አካውንት ይገዛሉ?",
    "1500": "🎵 <b>TikTok Account — 1500 ብር</b>\nናሙና Screenshot (የ 1500 ብር TikTok Account)\n\nይህንን አካውንት ይገዛሉ?",
    "1000": "🎵 <b>TikTok Account — 1000 ብር</b>\nናሙና Screenshot (የ 1000 ብር TikTok Account)\n\nይህንን አካውንት ይገዛሉ?",
    "700": "🎵 <b>TikTok Account — 700 ብር</b>\nናሙና Screenshot (የ 700 ብር TikTok Account)\n\nይህንን አካውንት ይገዛሉ?",
    "500": "🎵 <b>TikTok Account — 500 ብር</b>\nናሙና Screenshot (የ 500 ብር TikTok Account)\n\nይህንን አካውንት ይገዛሉ?",
}

FOOTBALL_PLAYER_BANK: list[tuple[str, list[str], str, str, str]] = [
    (
        IMG_DLS_2000_1,
        ["Lionel Messi", "Cristiano Ronaldo", "Neymar Jr", "Kylian Mbappé"],
        "Lionel Messi",
        "🇦🇷 አርጀንቲና · #10 · Inter Miami",
        "🇦🇷 Argentina · #10 · Inter Miami",
    ),
    (
        IMG_EFOOT_2000,
        ["Cristiano Ronaldo", "Lionel Messi", "Luka Modrić", "Karim Benzema"],
        "Cristiano Ronaldo",
        "🇵🇹 ፖርቱጋል · #7 · Al-Nassr",
        "🇵🇹 Portugal · #7 · Al-Nassr",
    ),
    (
        IMG_DLS_2000_2,
        ["Kylian Mbappé", "Erling Haaland", "Bukayo Saka", "Vinícius Júnior"],
        "Kylian Mbappé",
        "🇫🇷 ፈረንሳይ · Forward · Real Madrid",
        "🇫🇷 France · Forward · Real Madrid",
    ),
    (
        IMG_DLS_2000_3,
        ["Erling Haaland", "Harry Kane", "Kevin De Bruyne", "Mohamed Salah"],
        "Erling Haaland",
        "🇳🇴 ኖርዌይ · Striker · Manchester City",
        "🇳🇴 Norway · Striker · Manchester City",
    ),
    (
        IMG_DLS_2000_4,
        ["Mohamed Salah", "Riyad Mahrez", "Sadio Mané", "Achraf Hakimi"],
        "Mohamed Salah",
        "🇪🇬 ግብጽ · Right Winger · Liverpool",
        "🇪🇬 Egypt · Right Winger · Liverpool",
    ),
    (
        IMG_DLS_1500_1,
        ["Neymar Jr", "Rodrygo", "Gabriel Jesus", "Raphinha"],
        "Neymar Jr",
        "🇧🇷 ብራዚል · #10 · Al-Hilal / Santos",
        "🇧🇷 Brazil · #10 · Al-Hilal / Santos",
    ),
    (
        IMG_DLS_1500_2,
        ["Vinícius Júnior", "Jude Bellingham", "Pedri", "Gavi"],
        "Vinícius Júnior",
        "🇧🇷 ብራዚል · Winger · Real Madrid",
        "🇧🇷 Brazil · Winger · Real Madrid",
    ),
    (
        IMG_DLS_1500_3,
        ["Jude Bellingham", "Phil Foden", "Cole Palmer", "Declan Rice"],
        "Jude Bellingham",
        "🏴󠁧󠁢󠁥󠁮󠁧󠁿 እንግሊዝ · Midfielder · Real Madrid",
        "🏴󠁧󠁢󠁥󠁮󠁧󠁿 England · Midfielder · Real Madrid",
    ),
    (
        IMG_DLS_1000_1,
        ["Harry Kane", "Robert Lewandowski", "Lautaro Martínez", "Viktor Gyökeres"],
        "Harry Kane",
        "🏴󠁧󠁢󠁥󠁮󠁧󠁿 እንግሊዝ · Striker · Bayern Munich",
        "🏴󠁧󠁢󠁥󠁮󠁧󠁿 England · Striker · Bayern Munich",
    ),
    (
        IMG_DLS_700_1,
        ["Bukayo Saka", "Cole Palmer", "Phil Foden", "Martin Ødegaard"],
        "Bukayo Saka",
        "🏴󠁧󠁢󠁥󠁮󠁧󠁿 እንግሊዝ · Winger · Arsenal",
        "🏴󠁧󠁢󠁥󠁮󠁧󠁿 England · Winger · Arsenal",
    ),
    (
        IMG_DLS_500_BEFORE_1,
        ["Kevin De Bruyne", "Luka Modrić", "Toni Kroos", "Bernardo Silva"],
        "Kevin De Bruyne",
        "🇧🇪 ቤልጂየም · Attacking Midfielder · Man City",
        "🇧🇪 Belgium · Attacking Midfielder · Man City",
    ),
    (
        IMG_DLS_500_BEFORE_2,
        ["Luka Modrić", "Toni Kroos", "Pedri", "Federico Valverde"],
        "Luka Modrić",
        "🇭🇷 ክሮኤሺያ · Midfielder · Real Madrid",
        "🇭🇷 Croatia · Midfielder · Real Madrid",
    ),
    (
        IMG_DLS_500_BEFORE_3,
        ["Robert Lewandowski", "Harry Kane", "Antoine Griezmann", "Lautaro Martínez"],
        "Robert Lewandowski",
        "🇵🇱 ፖላንድ · Striker · FC Barcelona",
        "🇵🇱 Poland · Striker · FC Barcelona",
    ),
    (
        IMG_DLS_500_LAST,
        ["Karim Benzema", "Kylian Mbappé", "Olivier Giroud", "Christopher Nkunku"],
        "Karim Benzema",
        "🇫🇷 ፈረንሳይ · Striker · Al-Ittihad",
        "🇫🇷 France · Striker · Al-Ittihad",
    ),
    (
        IMG_EFOOT_1500,
        ["Sadio Mané", "Mohamed Salah", "Riyad Mahrez", "Victor Osimhen"],
        "Sadio Mané",
        "🇸🇳 ሴኔጋል · Winger · Al-Nassr",
        "🇸🇳 Senegal · Winger · Al-Nassr",
    ),
    (
        IMG_EFOOT_1000,
        ["Riyad Mahrez", "Mohamed Salah", "Achraf Hakimi", "Hakim Ziyech"],
        "Riyad Mahrez",
        "🇩🇿 አልጄሪያ · Right Winger · Al-Ahli",
        "🇩🇿 Algeria · Right Winger · Al-Ahli",
    ),
    (
        IMG_EFOOT_700,
        ["Achraf Hakimi", "Theo Hernández", "Alphonso Davies", "Reece James"],
        "Achraf Hakimi",
        "🇲🇦 ሞሮኮ · Right-Back · PSG",
        "🇲🇦 Morocco · Right-Back · PSG",
    ),
    (
        IMG_EFOOT_500,
        ["Pedri", "Gavi", "Lamine Yamal", "Rodri"],
        "Pedri",
        "🇪🇸 ስፔን · Midfielder · FC Barcelona",
        "🇪🇸 Spain · Midfielder · FC Barcelona",
    ),
    (
        IMG_TIKTOK_2000,
        ["Phil Foden", "Cole Palmer", "Bukayo Saka", "Jude Bellingham"],
        "Phil Foden",
        "🏴󠁧󠁢󠁥󠁮󠁧󠁿 እንግሊዝ · Midfielder / Winger · Man City",
        "🏴󠁧󠁢󠁥󠁮󠁧󠁿 England · Midfielder / Winger · Man City",
    ),
    (
        IMG_TIKTOK_1500,
        ["Son Heung-min", "Kaoru Mitoma", "Takefusa Kubo", "Park Ji-sung"],
        "Son Heung-min",
        "🇰🇷 ደቡብ ኮሪያ · Forward · Tottenham",
        "🇰🇷 South Korea · Forward · Tottenham",
    ),
]

BOT_START_MONO = time.monotonic()


class _KeepAliveHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path in ("/", "/health", "/healthz"):
            body = json.dumps(
                {
                    "status": "ok",
                    "bot": "24/7 online",
                    "uptime_sec": int(time.monotonic() - BOT_START_MONO),
                }
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        return


def start_keep_alive_server() -> None:
    server = ThreadingHTTPServer(("0.0.0.0", PORT), _KeepAliveHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    logging.info(f"24/7 Keep-Alive HTTP server started on port {PORT}")


def esc(text: object) -> str:
    return html.escape(str(text if text is not None else ""), quote=False)


def _needs_team_instead_of_username(item_code: str) -> bool:
    return item_code.startswith("dls_")


async def _send_demo_screenshot_item(
    context: ContextTypes.DEFAULT_TYPE,
    chat_id: int,
    item_code: str,
    caption: str,
    markup: InlineKeyboardMarkup,
) -> None:
    photo_urls = PAYMENT_DEMO_ALBUMS.get(item_code) or []
    valid_urls = [
        u for u in photo_urls if u and (u.startswith(("http://", "https://")) or os.path.isfile(u))
    ]
    if len(valid_urls) > 1:
        try:
            media = [InputMediaPhoto(media=u) for u in valid_urls]
            await context.bot.send_media_group(chat_id=chat_id, media=media)
            await context.bot.send_message(
                chat_id=chat_id,
                text=caption,
                reply_markup=markup,
                parse_mode="HTML",
            )
            return
        except Exception as exc:
            logging.warning(f"Demo screenshot album failed for {item_code}: {exc}")

    if len(valid_urls) == 1:
        try:
            await context.bot.send_photo(
                chat_id=chat_id,
                photo=valid_urls[0],
                caption=caption,
                reply_markup=markup,
                parse_mode="HTML",
            )
            return
        except Exception as exc:
            logging.warning(f"Demo screenshot photo failed for {item_code}: {exc}")

    await context.bot.send_message(
        chat_id=chat_id,
        text=caption,
        reply_markup=markup,
        parse_mode="HTML",
    )


def _call_gemini_sync(prompt_text: str, sender_name: str | None = None) -> str:
    cleaned = re.sub(r"@\w+", "", prompt_text).strip()
    if not cleaned:
        return "🤖 አቤት? ምን ልርዳዎት?"

    api_key = (GEMINI_API_KEY or "").strip()
    if not api_key or api_key == "YOUR_GEMINI_API_KEY":
        return (
            f"🤖 <b>AI:</b> ሰላም {esc(sender_name or 'ጓደኛ')}! "
            "AI እንዲመልስ በ Environment Variables ውስጥ <code>GEMINI_API_KEY</code> ያስገቡ።"
        )

    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-2.5-flash:generateContent?key={api_key}"
    )
    system_instruction = (
        "You are a helpful, friendly Telegram group AI assistant created by Yonatan Asmamaw. "
        "Reply clearly and concisely in the same language the user writes in (Amharic, English, or Amharic written in Latin script). "
        "Do not mention eFootball, DLS, FC, or external admin usernames unless the user specifically asks about them."
    )
    payload = {
        "systemInstruction": {"parts": [{"text": system_instruction}]},
        "contents": [
            {
                "role": "user",
                "parts": [{"text": f"User ({sender_name or 'Member'}): {cleaned}"}],
            }
        ],
        "generationConfig": {
            "temperature": 0.7,
            "maxOutputTokens": 450,
        },
    }

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read().decode("utf-8")
            data = json.loads(raw)
            candidates = data.get("candidates") or []
            if candidates:
                parts = candidates[0].get("content", {}).get("parts") or []
                reply_text = "".join(p.get("text", "") for p in parts).strip()
                if reply_text:
                    return f"🤖 {esc(reply_text)}"
    except Exception as exc:
        logging.warning(f"Gemini AI request failed: {exc}")

    return "🤖 አሁን AI መልስ ማምጣት አልቻለም (ኔትወርክ ወይም API Key ያረጋግጡ)።"


async def generate_group_ai_reply(prompt_text: str, sender_name: str | None = None) -> str:
    return await asyncio.to_thread(_call_gemini_sync, prompt_text, sender_name)


def _build_grade_specific_quiz_bank() -> list[tuple[str, int, str, list[str], int]]:
    raw_by_grade: dict[int, dict[str, list[tuple[str, list[str], str]]]] = {
        1: {
            "am": [
                ("የፊደል ገበታ የመጀመሪያ ፊደል የትኛው ነው?", ["ሀ", "ለ", "ሐ", "መ"], "ሀ"),
                ("1 + 1 ስንት ነው?", ["2", "1", "3", "4"], "2"),
                ("2 + 2 ስንት ነው?", ["4", "3", "5", "2"], "4"),
                ("3 + 1 ስንት ነው?", ["4", "2", "5", "3"], "4"),
                ("ከእነዚህ ውስጥ እንስሳ የሆነው የትኛው ነው?", ["ድመት", "ወንበር", "ጠረጴዛ", "መጽሐፍ"], "ድመት"),
                ("ከእነዚህ ውስጥ የምንበላው የትኛው ነው?", ["ዳቦ", "ድንጋይ", "ጫማ", "ብርጭቆ"], "ዳቦ"),
                ("5 - 2 ስንት ነው?", ["3", "2", "4", "1"], "3"),
                ("ቀይ ቀለም የሆነው የትኛው ነው?", ["ደም / ሮዝ ቀይ", "ሰማይ ሰማያዊ", "ሣር አረንጓዴ", "ወተት ነጭ"], "ደም / ሮዝ ቀይ"),
                ("ከእነዚህ ውስጥ የመጠጥ ነገር የትኛው ነው?", ["ውሃ", "እንጀራ", "ድንጋይ", "ወረቀት"], "ውሃ"),
                ("4 + 1 ስንት ነው?", ["5", "3", "4", "6"], "5"),
            ],
            "en": [
                ("Which letter comes right after 'A'?", ["B", "C", "D", "E"], "B"),
                ("What is 1 + 2?", ["3", "2", "4", "5"], "3"),
                ("What is 2 + 3?", ["5", "4", "6", "3"], "5"),
                ("Which one is an animal?", ["Cat", "Table", "Book", "Cup"], "Cat"),
                ("Which one is a color?", ["Red", "Dog", "Chair", "Ball"], "Red"),
                ("What is 4 - 1?", ["3", "2", "4", "5"], "3"),
                ("Which one do we drink?", ["Water", "Bread", "Stone", "Shoe"], "Water"),
                ("What comes after 3 when counting?", ["4", "2", "5", "6"], "4"),
                ("How many eyes does a person have?", ["2", "1", "3", "4"], "2"),
                ("What is 3 + 2?", ["5", "4", "6", "7"], "5"),
            ],
        },
        2: {
            "am": [
                ("6 + 5 ስንት ነው?", ["11", "10", "12", "9"], "11"),
                ("9 - 4 ስንት ነው?", ["5", "4", "6", "3"], "5"),
                ("በአንድ ሳምንት ውስጥ ስንት ቀናት አሉ?", ["7 ቀናት", "5 ቀናት", "6 ቀናት", "8 ቀናት"], "7 ቀናት"),
                ("7 + 6 ስንት ነው?", ["13", "12", "14", "11"], "13"),
                ("10 - 3 ስንት ነው?", ["7", "6", "8", "5"], "7"),
                ("የውሃ ጠቀሜታ ምንድን ነው?", ["ለመጠጥና ለንጽሕና", "ለመልበስ", "ለመጻፍ", "ለማንበብ"], "ለመጠጥና ለንጽሕና"),
                ("8 + 4 ስንት ነው?", ["12", "11", "13", "10"], "12"),
                ("ከእነዚህ ውስጥ በሰማይ የሚበር የትኛው ነው?", ["ወፍ", "ዓሣ", "ላም", "እባብ"], "ወፍ"),
                ("12 - 5 ስንት ነው?", ["7", "6", "8", "5"], "7"),
                ("የእጅ ጣቶች በአንድ እጅ ስንት ናቸው?", ["5", "4", "6", "3"], "5"),
            ],
            "en": [
                ("What is 6 + 5?", ["11", "10", "12", "9"], "11"),
                ("What is 10 - 4?", ["6", "5", "7", "8"], "6"),
                ("How many days are in a week?", ["7", "5", "6", "8"], "7"),
                ("What is 8 + 3?", ["11", "10", "12", "9"], "11"),
                ("Which animal lives in water?", ["Fish", "Dog", "Horse", "Hen"], "Fish"),
                ("What is 9 - 3?", ["6", "5", "7", "4"], "6"),
                ("Which shape has 3 sides?", ["Triangle", "Circle", "Square", "Oval"], "Triangle"),
                ("What is 7 + 7?", ["14", "12", "13", "15"], "14"),
                ("Which one is a fruit?", ["Apple", "Carrot", "Potato", "Onion"], "Apple"),
                ("What is 15 - 6?", ["9", "8", "10", "7"], "9"),
            ],
        },
        3: {
            "am": [
                ("3 × 4 ስንት ነው?", ["12", "7", "9", "14"], "12"),
                ("5 × 3 ስንት ነው?", ["15", "8", "12", "18"], "15"),
                ("24 ÷ 4 ስንት ነው?", ["6", "5", "8", "4"], "6"),
                ("በአንድ ዓመት ውስጥ ስንት ወራት አሉ?", ["12 ወራት", "10 ወራት", "7 ወራት", "14 ወራት"], "12 ወራት"),
                ("6 × 2 ስንት ነው?", ["12", "8", "10", "14"], "12"),
                ("18 ÷ 3 ስንት ነው?", ["6", "5", "9", "4"], "6"),
                ("የካሬ (Square) ጎኖች ብዛት ስንት ነው?", ["4", "3", "5", "6"], "4"),
                ("4 × 4 ስንት ነው?", ["16", "8", "12", "20"], "16"),
                ("20 ÷ 5 ስንት ነው?", ["4", "5", "3", "6"], "4"),
                ("25 + 15 ስንት ነው?", ["40", "35", "45", "30"], "40"),
            ],
            "en": [
                ("What is 3 × 4?", ["12", "7", "9", "14"], "12"),
                ("What is 5 × 3?", ["15", "8", "12", "18"], "15"),
                ("What is 24 ÷ 4?", ["6", "5", "8", "4"], "6"),
                ("How many months are in a year?", ["12", "10", "7", "14"], "12"),
                ("What is 6 × 2?", ["12", "8", "10", "14"], "12"),
                ("What is 18 ÷ 3?", ["6", "5", "9", "4"], "6"),
                ("How many sides does a square have?", ["4", "3", "5", "6"], "4"),
                ("What is 4 × 4?", ["16", "8", "12", "20"], "16"),
                ("What is 20 ÷ 5?", ["4", "5", "3", "6"], "4"),
                ("What is 25 + 15?", ["40", "35", "45", "30"], "40"),
            ],
        },
        4: {
            "am": [
                ("የኢትዮጵያ ዋና ከተማ ማናት?", ["አዲስ አበባ", "ጎንደር", "ጅማ", "ድሬዳዋ"], "አዲስ አበባ"),
                ("7 × 6 ስንት ነው?", ["42", "36", "48", "49"], "42"),
                ("48 ÷ 8 ስንት ነው?", ["6", "7", "8", "5"], "6"),
                ("1/2 የ 20 ስንት ነው?", ["10", "5", "15", "20"], "10"),
                ("የአባይ ወንዝ መነሻ ሐይቅ የትኛው ነው?", ["ጣና ሐይቅ", "ላንጋኖ", "ዝዋይ", "አዋሳ"], "ጣና ሐይቅ"),
                ("9 × 4 ስንት ነው?", ["36", "32", "40", "28"], "36"),
                ("54 ÷ 9 ስንት ነው?", ["6", "7", "5", "8"], "6"),
                ("የምድር ቅርጽ ምን ይመስላል?", ["ክብ / ሉል", "ጠፍጣፋ ስሌት", "ትሪያንግል", "ኩብ"], "ክብ / ሉል"),
                ("120 + 80 ስንት ነው?", ["200", "180", "220", "190"], "200"),
                ("8 × 5 ስንት ነው?", ["40", "35", "45", "30"], "40"),
            ],
            "en": [
                ("What is the capital city of Ethiopia?", ["Addis Ababa", "Gondar", "Jimma", "Dire Dawa"], "Addis Ababa"),
                ("What is 7 × 6?", ["42", "36", "48", "49"], "42"),
                ("What is 48 ÷ 8?", ["6", "7", "8", "5"], "6"),
                ("What is 1/2 of 20?", ["10", "5", "15", "20"], "10"),
                ("Which lake is the source of the Blue Nile?", ["Lake Tana", "Lake Ziway", "Lake Langano", "Lake Awassa"], "Lake Tana"),
                ("What is 9 × 4?", ["36", "32", "40", "28"], "36"),
                ("What is 54 ÷ 9?", ["6", "7", "5", "8"], "6"),
                ("Which planet do we live on?", ["Earth", "Mars", "Venus", "Saturn"], "Earth"),
                ("What is 120 + 80?", ["200", "180", "220", "190"], "200"),
                ("What is 8 × 5?", ["40", "35", "45", "30"], "40"),
            ],
        },
        5: {
            "am": [
                ("3/4 የ 40 ስንት ነው?", ["30", "20", "25", "35"], "30"),
                ("የመጠነ-ሰፋት (Area) የአራት ማዕዘን ቀመር ምንድን ነው?", ["ርዝመት × ስፋት", "ርዝመት + ስፋት", "2 × (ርዝመት + ስፋት)", "ርዝመት ÷ ስፋት"], "ርዝመት × ስፋት"),
                ("12 × 6 ስንት ነው?", ["72", "60", "66", "78"], "72"),
                ("0.5 በክፍልፋይ (Fraction) ሲጻፍ ምንድን ነው?", ["1/2", "1/4", "3/4", "1/5"], "1/2"),
                ("በምድር ላይ በስፋት ትልቁ ውቅያኖስ የትኛው ነው?", ["የፓሲፊክ ውቅያኖስ", "የሕንድ ውቅያኖስ", "የአትላንቲክ ውቅያኖስ", "የአርክቲክ ውቅያኖስ"], "የፓሲፊክ ውቅያኖስ"),
                ("84 ÷ 7 ስንት ነው?", ["12", "11", "13", "14"], "12"),
                ("50% የ 80 ስንት ነው?", ["40", "20", "60", "50"], "40"),
                ("የውሃ የመፍላት ነጥብ በ Celsius ስንት ነው?", ["100°C", "0°C", "50°C", "90°C"], "100°C"),
                ("15 × 4 ስንት ነው?", ["60", "50", "45", "75"], "60"),
                ("የቀጥተኛ ማዕዘን (Right angle) መለኪያ ስንት ዲግሪ ነው?", ["90°", "180°", "45°", "60°"], "90°"),
            ],
            "en": [
                ("What is 3/4 of 40?", ["30", "20", "25", "35"], "30"),
                ("What is the area formula of a rectangle?", ["length × width", "length + width", "2 × (length + width)", "length ÷ width"], "length × width"),
                ("What is 12 × 6?", ["72", "60", "66", "78"], "72"),
                ("What is 0.5 as a fraction?", ["1/2", "1/4", "3/4", "1/5"], "1/2"),
                ("Which is the largest ocean on Earth?", ["Pacific Ocean", "Indian Ocean", "Atlantic Ocean", "Arctic Ocean"], "Pacific Ocean"),
                ("What is 84 ÷ 7?", ["12", "11", "13", "14"], "12"),
                ("What is 50% of 80?", ["40", "20", "60", "50"], "40"),
                ("What is the boiling point of water in Celsius?", ["100°C", "0°C", "50°C", "90°C"], "100°C"),
                ("What is 15 × 4?", ["60", "50", "45", "75"], "60"),
                ("How many degrees is a right angle?", ["90°", "180°", "45°", "60°"], "90°"),
            ],
        },
        6: {
            "am": [
                ("የውሃ ኬሚካላዊ ቀመር ምንድን ነው?", ["H2O", "CO2", "NaCl", "O2"], "H2O"),
                ("25% የ 200 ስንት ነው?", ["50", "25", "75", "40"], "50"),
                ("(-4) + (-6) ስንት ነው?", ["-10", "-2", "10", "2"], "-10"),
                ("የተክሎች የምግብ አሰራር ሂደት ምን ይባላል?", ["Photosynthesis", "Respiration", "Evaporation", "Condensation"], "Photosynthesis"),
                ("144 ÷ 12 ስንት ነው?", ["12", "14", "11", "10"], "12"),
                ("የክበብ ዙሪያ (Circumference) ቀመር የትኛው ነው?", ["2πr", "πr²", "2r", "πd²"], "2πr"),
                ("ከእነዚህ ውስጥ የ Prime number የሆነው የትኛው ነው?", ["7", "9", "15", "21"], "7"),
                ("የካርቦን ዳይኦክሳይድ ቀመር ምንድን ነው?", ["CO2", "H2O", "CO", "SO2"], "CO2"),
                ("3³ (3 to the power of 3) ስንት ነው?", ["27", "9", "81", "6"], "27"),
                ("የጨው (Table salt) ኬሚካላዊ ስም ምንድን ነው?", ["Sodium chloride", "Calcium carbonate", "Potassium nitrate", "Sulfuric acid"], "Sodium chloride"),
            ],
            "en": [
                ("What is the chemical formula for water?", ["H2O", "CO2", "NaCl", "O2"], "H2O"),
                ("What is 25% of 200?", ["50", "25", "75", "40"], "50"),
                ("What is (-4) + (-6)?", ["-10", "-2", "10", "2"], "-10"),
                ("What is the process plants use to make food from sunlight?", ["Photosynthesis", "Respiration", "Evaporation", "Condensation"], "Photosynthesis"),
                ("What is 144 ÷ 12?", ["12", "14", "11", "10"], "12"),
                ("Which formula gives the circumference of a circle?", ["2πr", "πr²", "2r", "πd²"], "2πr"),
                ("Which of these is a prime number?", ["7", "9", "15", "21"], "7"),
                ("What is the chemical formula for carbon dioxide?", ["CO2", "H2O", "CO", "SO2"], "CO2"),
                ("What is 3³?", ["27", "9", "81", "6"], "27"),
                ("Which organ pumps blood through the body?", ["Heart", "Lungs", "Liver", "Stomach"], "Heart"),
            ],
        },
        7: {
            "am": [
                ("2x + 4 = 14 ከሆነ x ስንት ነው?", ["5", "9", "7", "3"], "5"),
                ("በቫክዩም ውስጥ የብርሃን ፍጥነት በግምት ስንት ነው?", ["300,000 km/s", "30,000 km/s", "3,000 km/s", "150,000 km/s"], "300,000 km/s"),
                ("√121 (የ 121 ስኩዌር ሩት) ስንት ነው?", ["11", "12", "13", "9"], "11"),
                ("የፍጥነት (Speed) መሰረታዊ ቀመር ምንድን ነው?", ["ርቀት ÷ ጊዜ", "ርቀት × ጊዜ", "ጊዜ ÷ ርቀት", "ኃይል ÷ ጊዜ"], "ርቀት ÷ ጊዜ"),
                ("የአንድ ትሪያንግል ውስጣዊ ማዕዘኖች ድምር ስንት ነው?", ["180°", "90°", "360°", "270°"], "180°"),
                ("የአቶም ሶስት ዋና ቅንጣቶች እነማን ናቸው?", ["Proton, Neutron, Electron", "Atom, Ion, Molecule", "Cell, Tissue, Organ", "Alpha, Beta, Gamma"], "Proton, Neutron, Electron"),
                ("(-5) × (-3) ስንት ነው?", ["15", "-15", "8", "-8"], "15"),
                ("የፀሐይ ሥርዓት ውስጥ ትልቁ ፕላኔት የትኛው ነው?", ["ጁፒተር", "ሳተርን", "ኔፕቱን", "ማርስ"], "ጁፒተር"),
                ("3x - 9 = 0 ከሆነ x ስንት ነው?", ["3", "-3", "9", "6"], "3"),
                ("የኃይል (Force) የ SI መለኪያ ምንድን ነው?", ["Newton (N)", "Joule (J)", "Watt (W)", "Pascal (Pa)"], "Newton (N)"),
            ],
            "en": [
                ("Solve for x: 2x + 4 = 14", ["x = 5", "x = 9", "x = 7", "x = 3"], "x = 5"),
                ("What is the approximate speed of light in a vacuum?", ["300,000 km/s", "30,000 km/s", "3,000 km/s", "150,000 km/s"], "300,000 km/s"),
                ("What is the square root of 121?", ["11", "12", "13", "9"], "11"),
                ("What is the basic formula for speed?", ["distance ÷ time", "distance × time", "time ÷ distance", "work ÷ time"], "distance ÷ time"),
                ("What is the sum of interior angles of a triangle?", ["180°", "90°", "360°", "270°"], "180°"),
                ("What are the three subatomic particles?", ["Proton, Neutron, Electron", "Cell, Nucleus, Gene", "Solid, Liquid, Gas", "Alpha, Beta, Gamma"], "Proton, Neutron, Electron"),
                ("What is (-5) × (-3)?", ["15", "-15", "8", "-8"], "15"),
                ("Which is the largest planet in our solar system?", ["Jupiter", "Saturn", "Neptune", "Mars"], "Jupiter"),
                ("Solve for x: 3x - 9 = 0", ["x = 3", "x = -3", "x = 9", "x = 6"], "x = 3"),
                ("What is the SI unit of force?", ["Newton (N)", "Joule (J)", "Watt (W)", "Pascal (Pa)"], "Newton (N)"),
            ],
        },
        8: {
            "am": [
                ("√169 ስንት ነው?", ["13", "12", "14", "15"], "13"),
                ("የ Pythagoras theorem ለ Right triangle ቀመር የትኛው ነው?", ["a² + b² = c²", "a + b = c", "2a + 2b = c", "a² - b² = c²"], "a² + b² = c²"),
                ("የኤሌክትሪክ ጅረት (Electric current) መለኪያ ምንድን ነው?", ["Ampere (A)", "Volt (V)", "Ohm (Ω)", "Watt (W)"], "Ampere (A)"),
                ("2(x + 3) = 16 ከሆነ x ስንት ነው?", ["5", "6.5", "8", "3"], "5"),
                ("የሰውነት ሴል የኃይል ማመንጫ ክፍል (Powerhouse) ምን ይባላል?", ["Mitochondria", "Ribosome", "Golgi body", "Vacuole"], "Mitochondria"),
                ("የውሃ Density በ 4°C በግምት ስንት ነው?", ["1 g/cm³", "10 g/cm³", "0.1 g/cm³", "5 g/cm³"], "1 g/cm³"),
                ("5² + 12² ስንት ነው?", ["169", "144", "119", "164"], "169"),
                ("የ Voltage መለኪያ ምንድን ነው?", ["Volt (V)", "Ampere (A)", "Joule (J)", "Tesla (T)"], "Volt (V)"),
                ("x² = 49 ከሆነ x ምን ሊሆን ይችላል?", ["7 ወይም -7", "7 ብቻ", "14 ወይም -14", "24.5"], "7 ወይም -7"),
                ("የ Resistance መለኪያ ምንድን ነው?", ["Ohm (Ω)", "Volt (V)", "Ampere (A)", "Farad (F)"], "Ohm (Ω)"),
            ],
            "en": [
                ("What is the square root of 169?", ["13", "12", "14", "15"], "13"),
                ("What is the Pythagorean theorem for a right triangle?", ["a² + b² = c²", "a + b = c", "2a + 2b = c", "a² - b² = c²"], "a² + b² = c²"),
                ("What is the SI unit of electric current?", ["Ampere (A)", "Volt (V)", "Ohm (Ω)", "Watt (W)"], "Ampere (A)"),
                ("Solve for x: 2(x + 3) = 16", ["x = 5", "x = 6.5", "x = 8", "x = 3"], "x = 5"),
                ("Which organelle is known as the powerhouse of the cell?", ["Mitochondria", "Ribosome", "Lysosome", "Chloroplast"], "Mitochondria"),
                ("What is the approximate density of water at 4°C?", ["1 g/cm³", "10 g/cm³", "0.1 g/cm³", "5 g/cm³"], "1 g/cm³"),
                ("What is 5² + 12²?", ["169", "144", "119", "164"], "169"),
                ("What is the SI unit of voltage?", ["Volt (V)", "Ampere (A)", "Joule (J)", "Tesla (T)"], "Volt (V)"),
                ("If x² = 49, what are the values of x?", ["7 or -7", "7 only", "14 or -14", "24.5"], "7 or -7"),
                ("What is the SI unit of electrical resistance?", ["Ohm (Ω)", "Volt (V)", "Ampere (A)", "Farad (F)"], "Ohm (Ω)"),
            ],
        },
        9: {
            "am": [
                ("sin(90°) ስንት ነው?", ["1", "0", "-1", "0.5"], "1"),
                ("cos(0°) ስንት ነው?", ["1", "0", "-1", "0.5"], "1"),
                ("የ Newton ሁለተኛ ሕግ ቀመር የትኛው ነው?", ["F = ma", "E = mc²", "p = mv", "v = u + at"], "F = ma"),
                ("የአቶም Nucleus የያዛቸው ቅንጣቶች እነማን ናቸው?", ["Protons እና Neutrons", "Electrons ብቻ", "Protons እና Electrons", "Neutrons እና Electrons"], "Protons እና Neutrons"),
                ("tan(45°) ስንት ነው?", ["1", "0", "√3", "∞"], "1"),
                ("የ Kinetic energy ቀመር የትኛው ነው?", ["½mv²", "mgh", "Fd", "Pt"], "½mv²"),
                ("የመስመር ዘንበል (Slope) ቀመር በሁለት ነጥቦች (x₁,y₁), (x₂,y₂) ምንድን ነው?", ["(y₂ - y₁) / (x₂ - x₁)", "(x₂ - x₁) / (y₂ - y₁)", "(y₂ + y₁) / (x₂ + x₁)", "y₂ - y₁"], "(y₂ - y₁) / (x₂ - x₁)"),
                ("የ Periodic table ውስጥ የ Oxygen Atomic number ስንት ነው?", ["8", "6", "16", "12"], "8"),
                ("log₁₀(100) ስንት ነው?", ["2", "10", "1", "100"], "2"),
                ("የ Momentum ቀመር ምንድን ነው?", ["p = m × v", "p = m / v", "p = F / A", "p = m × g"], "p = m × v"),
            ],
            "en": [
                ("What is sin(90°)?", ["1", "0", "-1", "0.5"], "1"),
                ("What is cos(0°)?", ["1", "0", "-1", "0.5"], "1"),
                ("What is Newton's second law formula?", ["F = ma", "E = mc²", "p = mv", "v = u + at"], "F = ma"),
                ("Which particles are located in the atomic nucleus?", ["Protons and Neutrons", "Electrons only", "Protons and Electrons", "Neutrons and Electrons"], "Protons and Neutrons"),
                ("What is tan(45°)?", ["1", "0", "√3", "undefined"], "1"),
                ("What is the formula for kinetic energy?", ["½mv²", "mgh", "Fd", "Pt"], "½mv²"),
                ("What is the slope formula between (x₁,y₁) and (x₂,y₂)?", ["(y₂ - y₁) / (x₂ - x₁)", "(x₂ - x₁) / (y₂ - y₁)", "(y₂ + y₁) / (x₂ + x₁)", "y₂ - y₁"], "(y₂ - y₁) / (x₂ - x₁)"),
                ("What is the atomic number of oxygen?", ["8", "6", "16", "12"], "8"),
                ("What is log₁₀(100)?", ["2", "10", "1", "100"], "2"),
                ("What is the formula for linear momentum?", ["p = m × v", "p = m / v", "p = F / A", "p = m × g"], "p = m × v"),
            ],
        },
        10: {
            "am": [
                ("የኳድራቲክ እኩልታ ax² + bx + c = 0 Discriminant (Δ) ምንድን ነው?", ["b² - 4ac", "b² + 4ac", "-b ± √(b² - 4ac)", "2a / b"], "b² - 4ac"),
                ("pH < 7 ያለው መፍትሄ (Solution) ምን ይባላል?", ["አሲድ (Acidic)", "ቤዝ (Basic)", "ገለልተኛ (Neutral)", "ጨዋማ"], "አሲድ (Acidic)"),
                ("የ d/dx (x³) Derivative ምንድን ነው?", ["3x²", "x²", "3x³", "6x"], "3x²"),
                ("በ Covalent bond ውስጥ ኤሌክትሮኖች ምን ይሆናሉ?", ["ይጋራሉ (Shared)", "ሙሉ በሙሉ ይተላለፋሉ", "ይጠፋሉ", "አይንቀሳቀሱም"], "ይጋራሉ (Shared)"),
                ("sin(30°) ስንት ነው?", ["0.5", "0.866", "1", "0"], "0.5"),
                ("የ Ohm's law ቀመር የትኛው ነው?", ["V = IR", "P = VI", "E = hf", "F = kq₁q₂/r²"], "V = IR"),
                ("log₂(8) ስንት ነው?", ["3", "2", "4", "8"], "3"),
                ("የ Ideal gas law የትኛው ነው?", ["PV = nRT", "F = ma", "V = IR", "E = mc²"], "PV = nRT"),
                ("cos(60°) ስንት ነው?", ["0.5", "0.866", "1", "0"], "0.5"),
                ("የ Mole ጽንሰ-ሐሳብ ውስጥ የ Avogadro's number በግምት ስንት ነው?", ["6.022 × 10²³", "3.00 × 10⁸", "9.81 × 10²³", "1.60 × 10⁻¹⁹"], "6.022 × 10²³"),
            ],
            "en": [
                ("What is the discriminant of ax² + bx + c = 0?", ["b² - 4ac", "b² + 4ac", "-b ± √(b² - 4ac)", "2a / b"], "b² - 4ac"),
                ("A solution with pH < 7 is classified as:", ["Acidic", "Basic", "Neutral", "Amphoteric"], "Acidic"),
                ("What is the derivative d/dx (x³)?", ["3x²", "x²", "3x³", "6x"], "3x²"),
                ("In a covalent bond, valence electrons are:", ["Shared between atoms", "Completely transferred", "Destroyed", "Stationary"], "Shared between atoms"),
                ("What is sin(30°)?", ["0.5", "0.866", "1", "0"], "0.5"),
                ("Which formula represents Ohm's law?", ["V = IR", "P = VI", "E = hf", "F = kq₁q₂/r²"], "V = IR"),
                ("What is log₂(8)?", ["3", "2", "4", "8"], "3"),
                ("Which equation is the ideal gas law?", ["PV = nRT", "F = ma", "V = IR", "E = mc²"], "PV = nRT"),
                ("What is cos(60°)?", ["0.5", "0.866", "1", "0"], "0.5"),
                ("What is the approximate value of Avogadro's number?", ["6.022 × 10²³", "3.00 × 10⁸", "9.81 × 10²³", "1.60 × 10⁻¹⁹"], "6.022 × 10²³"),
            ],
        },
        11: {
            "am": [
                ("በ Quantum numbers ውስጥ Principal quantum number (n) ምንን ያሳያል?", ["ዋና የኃይል ደረጃ / Shell", "የኤሌክትሮን ስፒን", "Magnetic orientation", "Orbital shape ብቻ"], "ዋና የኃይል ደረጃ / Shell"),
                ("ለ ማንኛውም real angle θ፣ sin²θ + cos²θ ስንት ይሆናል?", ["1", "0", "2", "sin(2θ)"], "1"),
                ("∫ 2x dx (የ 2x Indefinite integral) ምንድን ነው?", ["x² + C", "2x² + C", "x + C", "2 + C"], "x² + C"),
                ("በ Quantum mechanics መሠረት የ Photon ኃይል ቀመር ምንድን ነው?", ["E = hf", "E = ½mv²", "E = IR", "E = mgh"], "E = hf"),
                ("Angular momentum quantum number (l) እሴቶች ከ 0 እስከ ስንት ይሆናሉ?", ["n - 1", "n + 1", "2n", "n"], "n - 1"),
                ("sec²θ - tan²θ ስንት ነው?", ["1", "0", "-1", "2"], "1"),
                ("d/dx [sin(x)] ምንድን ነው?", ["cos(x)", "-cos(x)", "-sin(x)", "tan(x)"], "cos(x)"),
                ("የ Heisenberg uncertainty principle በምን መካከል ያለውን ውሱንነት ያሳያል?", ["Position እና Momentum", "Mass እና Volume", "Current እና Voltage", "Pressure እና Temperature"], "Position እና Momentum"),
                ("lim(x→0) [sin(x) / x] ስንት ነው?", ["1", "0", "∞", "-1"], "1"),
                ("የ de Broglie wavelength ቀመር ምንድን ነው?", ["λ = h / p", "λ = c × f", "λ = h × f", "λ = p / h"], "λ = h / p"),
            ],
            "en": [
                ("In quantum numbers, what does the principal quantum number (n) indicate?", ["Main energy level / shell", "Electron spin", "Magnetic subshell", "Orbital shape only"], "Main energy level / shell"),
                ("For any real angle θ, what does sin²θ + cos²θ equal?", ["1", "0", "2", "sin(2θ)"], "1"),
                ("What is the indefinite integral ∫ 2x dx?", ["x² + C", "2x² + C", "x + C", "2 + C"], "x² + C"),
                ("In quantum theory, what is the energy formula of a photon?", ["E = hf", "E = ½mv²", "E = IR", "E = mgh"], "E = hf"),
                ("Allowed values of angular momentum quantum number l run from 0 to:", ["n - 1", "n + 1", "2n", "n"], "n - 1"),
                ("What is sec²θ - tan²θ?", ["1", "0", "-1", "2"], "1"),
                ("What is d/dx [sin(x)]?", ["cos(x)", "-cos(x)", "-sin(x)", "tan(x)"], "cos(x)"),
                ("Heisenberg's uncertainty principle relates uncertainty in position and:", ["Momentum", "Temperature", "Density", "Resistance"], "Momentum"),
                ("What is lim(x→0) [sin(x) / x]?", ["1", "0", "∞", "-1"], "1"),
                ("What is the de Broglie wavelength formula?", ["λ = h / p", "λ = c × f", "λ = h × f", "λ = p / h"], "λ = h / p"),
            ],
        },
        12: {
            "am": [
                ("በ Photoelectric effect መሠረት የወጣው ኤሌክትሮን ከፍተኛ Kinetic energy (K_max) ቀመር የትኛው ነው?", ["hf - φ (Work function)", "hf + φ", "mgh", "½CV²"], "hf - φ (Work function)"),
                ("f(x) = e^(3x) ቢሆን f'(x) ስንት ነው?", ["3e^(3x)", "e^(3x)", "3e^x", "e^(3x)/3"], "3e^(3x)"),
                ("በ Bohr's hydrogen atom model መሠረት የ n-th orbit ኃይል ከምን ጋር ይመጣጠናል?", ["-1 / n²", "n²", "1 / n", "-n²"], "-1 / n²"),
                ("d/dx [ln(x)] ለ x > 0 ስንት ነው?", ["1/x", "ln(x)", "e^x", "-1/x²"], "1/x"),
                ("በ Photoelectric effect ውስጥ Threshold frequency (f₀) ከተቀነሰ እና ፍሪኩዌንሲው f < f₀ ቢሆን ምን ይከሰታል?", ["ኤሌክትሮን አይወጣም", "Kinetic energy ይጨምራል", "Speed of light ይቀየራል", "Work function 0 ይሆናል"], "ኤሌክትሮን አይወጣም"),
                ("∫ e^x dx ስንት ነው?", ["e^x + C", "xe^(x-1) + C", "ln(x) + C", "e^(x+1) + C"], "e^x + C"),
                ("በ Electromagnetic spectrum ውስጥ በጣም አጭር Wavelength ያለው የትኛው ነው?", ["Gamma rays", "Radio waves", "Infrared", "Microwaves"], "Gamma rays"),
                ("cos(2x) Derivative ምንድን ነው?", ["-2sin(2x)", "2sin(2x)", "-sin(2x)", "2cos(2x)"], "-2sin(2x)"),
                ("በ Bohr ሞዴል መሠረት ኤሌክትሮን ከከፍተኛ energy level ወደ ዝቅተኛ ሲወርድ ምን ያመነጫል?", ["Photon (ብርሃን)", "Proton", "Neutron", "Graviton"], "Photon (ብርሃን)"),
                ("∫ (1/x) dx ለ x > 0 ስንት ነው?", ["ln|x| + C", "1/x² + C", "e^x + C", "x + C"], "ln|x| + C"),
            ],
            "en": [
                ("In the photoelectric effect, maximum kinetic energy K_max equals:", ["hf - φ (work function)", "hf + φ", "mgh", "½CV²"], "hf - φ (work function)"),
                ("If f(x) = e^(3x), what is f'(x)?", ["3e^(3x)", "e^(3x)", "3e^x", "e^(3x)/3"], "3e^(3x)"),
                ("In Bohr's hydrogen atom model, energy of level n is proportional to:", ["-1 / n²", "n²", "1 / n", "-n²"], "-1 / n²"),
                ("What is d/dx [ln(x)] for x > 0?", ["1/x", "ln(x)", "e^x", "-1/x²"], "1/x"),
                ("In the photoelectric effect, if frequency f is below threshold frequency f₀:", ["No electrons are emitted", "Max kinetic energy increases", "Speed of light changes", "Work function becomes negative"], "No electrons are emitted"),
                ("What is ∫ e^x dx?", ["e^x + C", "xe^(x-1) + C", "ln(x) + C", "e^(x+1) + C"], "e^x + C"),
                ("Which radiation in the electromagnetic spectrum has the shortest wavelength?", ["Gamma rays", "Radio waves", "Infrared", "Microwaves"], "Gamma rays"),
                ("What is the derivative of cos(2x)?", ["-2sin(2x)", "2sin(2x)", "-sin(2x)", "2cos(2x)"], "-2sin(2x)"),
                ("In Bohr's model, when an electron drops from a higher to a lower energy level, it emits:", ["A photon", "A proton", "A neutron", "An alpha particle"], "A photon"),
                ("What is ∫ (1/x) dx for x > 0?", ["ln|x| + C", "1/x² + C", "e^x + C", "x + C"], "ln|x| + C"),
            ],
        },
    }

    bank: list[tuple[str, int, str, list[str], int]] = []
    for grade in range(1, 13):
        for lang in ("am", "en"):
            for q_text, opts, correct_ans in raw_by_grade[grade][lang]:
                shuffled_opts = list(opts)
                random.shuffle(shuffled_opts)
                correct_idx = shuffled_opts.index(correct_ans)
                bank.append((lang, grade, q_text, shuffled_opts, correct_idx))
    return bank


QUIZ_BANK: list[tuple[str, int, str, list[str], int]] = _build_grade_specific_quiz_bank()

DEFAULT_RULES = (
    "📜 <b>የግሩፑ ደንቦች፡</b>\n"
    "1. እርስ በርስ በአክብሮት ይነጋገሩ።\n"
    "2. ስፓም፣ ማስታወቂያ (ሊንክ) እና የተከለከሉ ቃላት አይላኩ።\n"
    "3. የግሩፑን ርዕስና ዓላማ ይጠብቁ።\n\n"
    "💡 ደንቦችን ለመቀየር Admin-oች /setrules &lt;አዲስ ደንብ&gt; ይጠቀሙ።"
)

DEFAULT_WELCOME = (
    "🥀 እንኳን ወደ <b>{chat_title}</b> በሰላም መጡ፣ {name}!\n"
    "የግሩፑን ደንቦች ለማየት /rules ይላኩ።"
)

DEFAULT_GOODBYE = "🥀 <b>{name}</b> ከ <b>{chat_title}</b> ወጥቷል። መልካም ዕድል!"

flood_tracker: dict[tuple[int, int], deque[float]] = defaultdict(deque)
recent_welcomes: dict[tuple[int, int], float] = {}
group_start_users: dict[int, set[int]] = defaultdict(set)
group_famous_announced: set[int] = set()

user_seen_questions: dict[int, set[int]] = defaultdict(set)
user_daily_quiz: dict[tuple[int, str], dict] = {}
user_quiz_session: dict[int, dict] = {}

user_football_lang: dict[int, str] = {}
user_football_session: dict[int, dict] = {}
user_seen_football_q: dict[int, set[int]] = defaultdict(set)


HELP_MODULES: dict[str, tuple[str, str]] = {
    "greetings": (
        "🥀 Greetings (ሰላምታና መሰናበቻ)",
        "🥀 <b>Greetings (ሰላምታና መሰናበቻ)</b>\n"
        "/welcome on ሲደረግ አዲስ ሰው ወይም ተመላሽ (leave አድርጎ የነበረ) ሰው join ሲል ቦቱ ሰላምታ ይልካል፦\n"
        "• /setwelcome ተዘጋጅቶ ከሆነ → የተዘጋጀውን ይልካል\n"
        "• /setwelcome ካልተዘጋጀ → የቦቱን ራሱ welcome ይልካል\n\n"
        "📌 <b>የሰላምታና መሰናበቻ ትዕዛዞች፡</b>\n"
        "• /welcome - አሁን የተቀመጠውን የሰላምታ መልእክትና ሁኔታ ማየት\n"
        "• /welcome &lt;on|off&gt; - ሰላምታ ማብራት ወይም ማጥፋት (Admin)\n"
        "• /goodbye &lt;on|off&gt; - መሰናበቻ ማብራት ወይም ማጥፋት (Admin)\n\n"
        "🛡️ <b>የ Admin ትዕዛዞች፡</b>\n"
        "• /setwelcome &lt;ጽሑፍ&gt; - የራስዎን የሰላምታ መልእክት ማዘጋጀት\n"
        "• /resetwelcome - ወደ ቦቱ ራሱ welcome መመለስ\n"
        "• /setgoodbye &lt;ጽሑፍ&gt; - የራስዎን የመሰናበቻ መልእክት ማዘጋጀት\n"
        "• /resetgoodbye - ወደ ቦቱ ራሱ goodbye መመለስ\n\n"
        "🔧 <b>ተለዋዋጮች (Fillings)：</b>\n"
        "{name}፣ {username}፣ {chat_title}",
    ),
    "rules": (
        "📜 Rules (ደንቦች)",
        "📜 <b>Rules (የግሩፑ ደንቦች)</b>\n"
        "የግሩፑን ደንቦች ያስቀምጣል እና አባላት እንዲያዩ ያደርጋል።\n\n"
        "🛡️ <b>የ Admin ትዕዛዝ፡</b>\n"
        "• /setrules &lt;ደንቦች&gt; - ደንቦችን ማዘጋጀት ወይም መቀየር\n\n"
        "📌 <b>ለሁሉም አባላት፡</b>\n"
        "• /rules - የተቀመጡትን ደንቦች ማየት",
    ),
    "filters": (
        "💬 Filters (ራስ-ሰር ምላሽ)",
        "💬 <b>Filters (ራስ-ሰር ምላሽ)</b>\n"
        "በግሩፑ ውስጥ የተወሰነ ቃል ሲጻፍ ቦቱ በራስ-ሰር ምላሽ እንዲሰጥ ያደርጋል።\n\n"
        "🛡️ <b>የ Admin ትዕዛዞች፡</b>\n"
        "• /filter &lt;ቃል&gt; &lt;ምላሽ&gt; - አዲስ Filter መጨመር\n"
        "• /stop &lt;ቃል&gt; - አንድ Filter ማጥፋት\n"
        "• /stopall - ሁሉንም Filters ማጥፋት\n\n"
        "📌 <b>ለሁሉም አባላት፡</b>\n"
        "• /filters - የተቀመጡ Filters ዝርዝር ማየት",
    ),
    "locks": (
        "🔒 Locks (መቆለፊያዎች)",
        "🔒 <b>Locks (ግሩፕ መቆለፍና መክፈት)</b>\n"
        "አባላት መልእክት መጻፍ እንዳይችሉ መቆለፍ ወይም እንደገና መክፈት።\n\n"
        "🛡️ <b>የ Admin ትዕዛዞች፡</b>\n"
        "• /lock - ግሩፑን መቆለፍ\n"
        "• /unlock - ግሩፑን መክፈት\n"
        "• /slowmode &lt;ሰከንድ|off&gt; - በመልእክቶች መካከል የመጠበቂያ ጊዜ ማዘጋጀት",
    ),
    "antiflood": (
        "🌊 AntiFlood",
        "🌊 <b>AntiFlood (የፍጥነት ገደብ)</b>\n"
        "አንድ ሰው በ5 ሰከንድ ውስጥ በተከታታይ ብዙ መልእክት ሲልክ ለ2 ደቂቃ ይገድባል።\n\n"
        "🛡️ <b>የ Admin ትዕዛዝ፡</b>\n"
        "• /setflood &lt;ቁጥር&gt; - ከፍተኛ የመልእክት ብዛት መወሰን (0 ካሉ ይጠፋል)\n"
        "  ምሳሌ፡ /setflood 5",
    ),
    "blocklists": (
        "🚫 Blocklists (ክልክል ቃላትና ሊንክ)",
        "🚫 <b>Blocklists (የተከለከሉ ቃላት፣ Photo/Video እና Link)</b>\n"
        "የተከለከሉ ቃላትን (በአማርኛ፣ በእንግሊዝኛ ወዘተ.)፣ Photo/Video ወይም Link በራስ-ሰር ወዲያውኑ ያጠፋል።\n\n"
        "👑 <b>የ Owner ትዕዛዞች፡</b>\n"
        "• /linkremove - Link፣ ብልግና ወይም Lonko ሲላክ ወዲያውኑ ሰርዞ ማስጠንቀቂያ ይሰጣል\n"
        "• /unlinkremove - /linkremove ን ማጥፋት\n\n"
        "🛡️ <b>የ Admin ትዕዛዞች፡</b>\n"
        "• /antilink &lt;on|off&gt; - ሊንክ መላክ መከልከል\n"
        "• /addword &lt;ቃል&gt; - የተከለከለ ቃል መጨመር\n"
        "• /delword &lt;ቃል&gt; - የተከለከለ ቃል ማንሳት\n"
        "• /words - የተከለከሉ ቃላት ዝርዝር ማየት",
    ),
    "warnings": (
        "⚠️ Warnings (ማስጠንቀቂያ)",
        "⚠️ <b>Warnings (ማስጠንቀቂያ መስጠት)</b>\n"
        f"ተጠቃሚው <b>{MAX_WARNINGS} ማስጠንቀቂያ</b> ሲደርሰው በራስ-ሰር ከግሩፑ ይታገዳል።\n\n"
        "🛡️ <b>የ Admin ትዕዛዞች፡</b>\n"
        "• /warn [ምክንያት] - በመልእክት ላይ Reply በማድረግ ማስጠንቀቅ\n"
        "• /unwarn - በመልእክት ላይ Reply በማድረግ ማስጠንቀቂያ መሰረዝ\n\n"
        "📌 <b>ለሁሉም አባላት፡</b>\n"
        "• /info - የተጠቃሚውን መረጃና ማስጠንቀቂያ ብዛት ማየት",
    ),
    "bans": (
        "🔨 Bans & Mute",
        "🔨 <b>Bans, Kick &amp; Mute</b>\n\n"
        "🛡️ <b>የ Admin ትዕዛዞች፡</b>\n"
        "• /ban - በመልእክት ላይ Reply በማድረግ ከግሩፕ ማገድ\n"
        "• /tban &lt;ደቂቃ&gt; - ለተወሰነ ደቂቃ ማገድ (Reply)\n"
        "• /unban @username - በ Username ወይም በ Reply እገዳ ማንሳት\n"
        "• /kick - ከግሩፕ ማስወጣት (Reply)\n"
        "• /mute [ደቂቃ] - እንዳይጽፍ መገደብ (Reply)\n"
        "• /unmute - ገደብ ማንሳት (Reply)",
    ),
    "pin": (
        "📌 Pin",
        "📌 <b>Pin (መልእክት ማስቀመጥ)</b>\n\n"
        "🛡️ <b>የ Admin ትዕዛዞች፡</b>\n"
        "• /pin - በመልእክት ላይ Reply በማድረግ መልእክት ማስቀመጥ\n"
        "• /unpin - የተቀመጠውን መልእክት ማንሳት",
    ),
    "purges": (
        "🧹 Purges",
        "🧹 <b>Purges (ብዙ መልእክቶችን መሰረዝ)</b>\n\n"
        "🛡️ <b>የ Admin ትዕዛዝ፡</b>\n"
        "• /purge - ከተመረጠው መልእክት ጀምሮ ያሉ መልእክቶችን መሰረዝ (Reply)",
    ),
    "reports": (
        "🚨 Reports",
        "🚨 <b>Reports (ለአስተዳዳሪዎች ጥቆማ ማቅረብ)</b>\n\n"
        "📌 <b>ለሁሉም አባላት፡</b>\n"
        "• /report ወይም @admin - በመልእክት ላይ Reply በማድረግ ለአስተዳዳሪዎች ማሳወቅ\n"
        "• /admins - የግሩፑን Owner እና Admins ማየት",
    ),
}


def _today_key() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def get_or_create_daily_quiz(user_id: int, start_new_round: bool = False) -> dict:
    key = (user_id, _today_key())
    entry = user_daily_quiz.get(key)
    if entry is None:
        entry = {
            "round_answered": 0,
            "round_correct": 0,
            "daily_answered": 0,
            "daily_correct": 0,
            "completed_round": False,
        }
        user_daily_quiz[key] = entry
    elif start_new_round:
        entry["round_answered"] = 0
        entry["round_correct"] = 0
        entry["completed_round"] = False
    return entry


def get_quiz_session(user_id: int) -> dict:
    if user_id not in user_quiz_session:
        user_quiz_session[user_id] = {"lang": None, "grade": None}
    return user_quiz_session[user_id]


def _matching_question_indices(lang: str | None, grade: int | None) -> list[int]:
    if lang and grade:
        exact = [
            i
            for i, item in enumerate(QUIZ_BANK)
            if item[0] == lang and item[1] == grade
        ]
        if exact:
            return exact
    if lang:
        by_lang = [i for i, item in enumerate(QUIZ_BANK) if item[0] == lang]
        if by_lang:
            return by_lang
    return list(range(len(QUIZ_BANK)))


def _reshuffle_choices_for_question(q_idx: int) -> tuple[str, list[str]]:
    q_lang, q_grade, question, choices, correct_idx = QUIZ_BANK[q_idx]
    correct_answer = choices[correct_idx]
    shuffled = list(choices)
    random.shuffle(shuffled)
    new_correct_idx = shuffled.index(correct_answer)
    QUIZ_BANK[q_idx] = (q_lang, q_grade, question, shuffled, new_correct_idx)
    return question, shuffled


def pick_random_question_for_user(
    user_id: int, lang: str | None, grade: int | None
) -> tuple[int, str, list[str]]:
    pool = _matching_question_indices(lang, grade)
    seen = user_seen_questions[user_id]
    unseen = [i for i in pool if i not in seen]
    if not unseen:
        for idx in pool:
            seen.discard(idx)
        unseen = pool
    q_idx = random.choice(unseen)
    seen.add(q_idx)
    question, choices = _reshuffle_choices_for_question(q_idx)
    return q_idx, question, choices


def _pick_football_player_item(
    user_id: int, exclude_idx: int | None = None
) -> tuple[int, str | None, list[str], int, str, str]:
    seen = user_seen_football_q[user_id]
    all_indices = list(range(len(FOOTBALL_PLAYER_BANK)))
    unseen = [i for i in all_indices if i not in seen and i != exclude_idx]
    if not unseen:
        seen.clear()
        unseen = [i for i in all_indices if i != exclude_idx] or all_indices
    q_idx = random.choice(unseen)
    seen.add(q_idx)

    photo_src, raw_players, correct_player, clue_am, clue_en = FOOTBALL_PLAYER_BANK[q_idx]
    shuffled = list(raw_players)
    random.shuffle(shuffled)
    correct_idx = shuffled.index(correct_player)
    valid_photo = (
        photo_src
        if photo_src and (photo_src.startswith(("http://", "https://")) or os.path.isfile(photo_src))
        else None
    )
    return q_idx, valid_photo, shuffled, correct_idx, clue_am, clue_en


def _player_question_prompt(lang: str) -> str:
    return "Who is this player?" if lang == "en" else "ይህ ተጫዋች ማነው?"


def _format_football_caption(
    session: dict,
    status_banner: str | None = None,
    chosen_idx: int | None = None,
    reveal_result: bool = False,
) -> str:
    lang = session.get("lang", "am")
    q_num = session["q_number"]
    sec = max(0, int(session["remaining_sec"]))
    score = session["score"]
    answered_count = q_num if reveal_result else max(0, q_num - 1)
    prompt = esc(_player_question_prompt(lang))
    clue = esc(session.get("clue_en") if lang == "en" else session.get("clue_am") or "")

    if lang == "en":
        header = f"🔒 <b>Private</b> | ⚽ <b>{q_num}/{FOOTBALL_ROUND_LENGTH}</b> | ⏱️ <b>{sec}s</b> | ⭐ <b>{score}/{answered_count}</b>"
    else:
        header = f"🔒 <b>በግል</b> | ⚽ <b>{q_num}/{FOOTBALL_ROUND_LENGTH}</b> | ⏱️ <b>{sec}s</b> | ⭐ <b>{score}/{answered_count}</b>"

    lines = [header]
    if status_banner:
        lines.append(status_banner)
    lines.append(f"\n<b>{prompt}</b>")
    if clue:
        lines.append(f"<i>{clue}</i>")

    if reveal_result:
        choices = session["choices"]
        correct_idx = session["correct_idx"]
        for idx, opt in enumerate(choices):
            mark = ""
            if idx == chosen_idx and idx == correct_idx:
                mark = " ✅"
            elif idx == chosen_idx and idx != correct_idx:
                mark = " ❌"
            elif idx == correct_idx:
                mark = " ✅"
            lines.append(f"• {esc(opt)}{mark}")

    return "\n".join(lines)


def build_football_lang_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(text="🇪🇹 አማርኛ", callback_data="game_fblang:am"),
                InlineKeyboardButton(text="🇬🇧 English", callback_data="game_fblang:en"),
            ],
            [InlineKeyboardButton(text="⬅️ ወደ ጨዋታ ምርጫ", callback_data="game_lobby")],
        ]
    )


def build_football_keyboard(
    session: dict,
    chosen_idx: int | None = None,
    locked: bool = False,
) -> InlineKeyboardMarkup:
    choices = session["choices"]
    correct_idx = session["correct_idx"]
    token = session["token"]
    buttons: list[list[InlineKeyboardButton]] = []

    for idx, opt in enumerate(choices):
        label = opt
        if locked:
            if idx == chosen_idx and idx == correct_idx:
                label = f"✅ {opt}"
            elif idx == chosen_idx and idx != correct_idx:
                label = f"❌ {opt}"
            elif idx == correct_idx:
                label = f"✅ {opt}"
        buttons.append(
            [InlineKeyboardButton(text=label, callback_data=f"game_fb:{token}:{idx}")]
        )

    buttons.append(
        [
            InlineKeyboardButton(text="🌐 Language", callback_data="game_open:football"),
            InlineKeyboardButton(text="⬅️ Lobby", callback_data="game_lobby"),
        ]
    )
    return InlineKeyboardMarkup(buttons)


def build_football_finished_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton(text="🔄 ድጋሚ ተጫወት (Play Again)", callback_data="game_open:football")],
            [InlineKeyboardButton(text="⬅️ ወደ ጨዋታ ምርጫ", callback_data="game_lobby")],
        ]
    )


def _private_football_deeplink(bot_username: str | None) -> str | None:
    if not bot_username:
        return None
    return f"https://t.me/{bot_username}?start=football"


async def _delete_message_safely(
    context: ContextTypes.DEFAULT_TYPE,
    chat_id: int,
    message_id: int | None,
) -> None:
    if not message_id:
        return
    try:
        await context.bot.delete_message(chat_id=chat_id, message_id=message_id)
    except Exception:
        pass


async def _prompt_football_language_in_private(
    context: ContextTypes.DEFAULT_TYPE,
    user_id: int,
    source_message=None,
) -> None:
    old_fb = user_football_session.get(user_id)
    if old_fb:
        if old_fb.get("task") and not old_fb["task"].done():
            old_fb["finished"] = True
            old_fb["task"].cancel()
        await _delete_message_safely(context, old_fb["chat_id"], old_fb.get("message_id"))

    text = (
        "⚽ <b>Football Player Quiz (10s)</b>\n"
        "ቋንቋ ይምረጡ / Choose language:"
    )
    try:
        await context.bot.send_message(
            chat_id=user_id,
            text=text,
            reply_markup=build_football_lang_keyboard(),
            parse_mode="HTML",
        )
    except Exception as exc:
        logging.warning(f"Failed to send football language prompt to {user_id}: {exc}")
        link = _private_football_deeplink(context.bot.username)
        if source_message:
            kb = (
                InlineKeyboardMarkup(
                    [[InlineKeyboardButton(text="🔒 በግል (Private) ይጀምሩ", url=link)]]
                )
                if link
                else None
            )
            await source_message.reply_text(
                "🔒 <b>⚽ ኳስ (10s)</b> በግል (Private) ብቻ ይሰራል።",
                reply_markup=kb,
                parse_mode="HTML",
            )


async def _send_football_photo_or_text(
    context: ContextTypes.DEFAULT_TYPE,
    user_id: int,
    photo_src: str | None,
    caption: str,
    markup: InlineKeyboardMarkup,
):
    if photo_src and photo_src.startswith(("http://", "https://")):
        try:
            return await context.bot.send_photo(
                chat_id=user_id,
                photo=photo_src,
                caption=caption,
                reply_markup=markup,
                parse_mode="HTML",
            )
        except Exception as exc:
            logging.warning(f"Google/URL photo send failed ({photo_src}): {exc}")
    elif photo_src and os.path.isfile(photo_src):
        try:
            with open(photo_src, "rb") as f:
                return await context.bot.send_photo(
                    chat_id=user_id,
                    photo=f,
                    caption=caption,
                    reply_markup=markup,
                    parse_mode="HTML",
                )
        except Exception as exc:
            logging.warning(f"Local photo send failed ({photo_src}): {exc}")

    return await context.bot.send_message(
        chat_id=user_id,
        text=caption,
        reply_markup=markup,
        parse_mode="HTML",
    )


async def _launch_private_football_game(
    context: ContextTypes.DEFAULT_TYPE,
    user_id: int,
    lang: str,
) -> None:
    old_fb = user_football_session.get(user_id)
    if old_fb:
        if old_fb.get("task") and not old_fb["task"].done():
            old_fb["finished"] = True
            old_fb["task"].cancel()
        await _delete_message_safely(context, old_fb["chat_id"], old_fb.get("message_id"))

    user_football_lang[user_id] = lang
    q_idx, photo_src, choices, correct_idx, clue_am, clue_en = _pick_football_player_item(user_id)

    session = {
        "chat_id": user_id,
        "message_id": 0,
        "has_photo": bool(photo_src),
        "token": 1,
        "lang": lang,
        "q_idx": q_idx,
        "choices": choices,
        "correct_idx": correct_idx,
        "clue_am": clue_am,
        "clue_en": clue_en,
        "remaining_sec": FOOTBALL_SECONDS_PER_QUESTION,
        "answered": False,
        "q_number": 1,
        "score": 0,
        "finished": False,
        "photo_src": photo_src,
        "task": None,
    }
    caption = _format_football_caption(session)
    markup = build_football_keyboard(session, locked=False)

    sent = await _send_football_photo_or_text(
        context=context,
        user_id=user_id,
        photo_src=photo_src,
        caption=caption,
        markup=markup,
    )

    session["message_id"] = sent.message_id
    session["has_photo"] = bool(sent.photo)
    user_football_session[user_id] = session
    _schedule_football_countdown(user_id, session, context)


def _prepare_next_football_question(user_id: int, session: dict) -> None:
    q_idx, photo_src, choices, correct_idx, clue_am, clue_en = _pick_football_player_item(
        user_id, exclude_idx=session.get("q_idx")
    )
    session["token"] += 1
    session["q_idx"] = q_idx
    session["choices"] = choices
    session["correct_idx"] = correct_idx
    session["clue_am"] = clue_am
    session["clue_en"] = clue_en
    session["remaining_sec"] = FOOTBALL_SECONDS_PER_QUESTION
    session["answered"] = False
    session["q_number"] += 1
    session["photo_src"] = photo_src


async def _update_football_caption_only(
    context: ContextTypes.DEFAULT_TYPE,
    session: dict,
    caption: str,
    markup: InlineKeyboardMarkup,
) -> None:
    chat_id = session["chat_id"]
    message_id = session["message_id"]
    try:
        if session.get("has_photo"):
            await context.bot.edit_message_caption(
                chat_id=chat_id,
                message_id=message_id,
                caption=caption,
                reply_markup=markup,
                parse_mode="HTML",
            )
        else:
            await context.bot.edit_message_text(
                chat_id=chat_id,
                message_id=message_id,
                text=caption,
                reply_markup=markup,
                parse_mode="HTML",
            )
    except BadRequest as exc:
        if "message is not modified" not in str(exc).lower():
            logging.debug(f"Football caption edit warning: {exc}")
    except Exception:
        pass


async def _replace_football_message_with_photo_or_text(
    context: ContextTypes.DEFAULT_TYPE,
    session: dict,
    caption: str,
    markup: InlineKeyboardMarkup,
    force_text_only: bool = False,
) -> None:
    chat_id = session["chat_id"]
    old_msg_id = session.get("message_id")
    await _delete_message_safely(context, chat_id, old_msg_id)

    photo_src = None if force_text_only else session.get("photo_src")
    sent = await _send_football_photo_or_text(
        context=context,
        user_id=chat_id,
        photo_src=photo_src,
        caption=caption,
        markup=markup,
    )
    session["message_id"] = sent.message_id
    session["has_photo"] = bool(sent.photo)


async def _advance_to_next_football_step(
    user_id: int,
    session: dict,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if session.get("finished"):
        return
    if session["q_number"] >= FOOTBALL_ROUND_LENGTH:
        session["finished"] = True
        final_score = session["score"]
        percent = int((final_score / FOOTBALL_ROUND_LENGTH) * 100)
        if session.get("lang") == "en":
            summary = (
                f"🏁 <b>Finished!</b>\n"
                f"• Score: <b>{final_score}/{FOOTBALL_ROUND_LENGTH}</b> (<b>{percent}%</b>)"
            )
        else:
            summary = (
                f"🏁 <b>ተጠናቋል!</b>\n"
                f"• ውጤት፡ <b>{final_score}/{FOOTBALL_ROUND_LENGTH}</b> (<b>{percent}%</b>)"
            )
        await _replace_football_message_with_photo_or_text(
            context=context,
            session=session,
            caption=summary,
            markup=build_football_finished_keyboard(),
            force_text_only=True,
        )
        return

    _prepare_next_football_question(user_id, session)
    caption = _format_football_caption(session)
    markup = build_football_keyboard(session, locked=False)
    await _replace_football_message_with_photo_or_text(
        context=context,
        session=session,
        caption=caption,
        markup=markup,
        force_text_only=False,
    )
    _schedule_football_countdown(user_id, session, context)


async def _football_countdown_loop(
    user_id: int,
    token: int,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    try:
        while True:
            await asyncio.sleep(2)
            session = user_football_session.get(user_id)
            if not session or session.get("finished") or session.get("answered"):
                return
            if session.get("token") != token:
                return

            session["remaining_sec"] = max(0, session["remaining_sec"] - 2)
            if session["remaining_sec"] > 0:
                caption = _format_football_caption(session)
                markup = build_football_keyboard(session, locked=False)
                await _update_football_caption_only(context, session, caption, markup)
            else:
                session["answered"] = True
                correct_ans = esc(session["choices"][session["correct_idx"]])
                banner = (
                    f"⏰ <b>Time up!</b> <b>{correct_ans}</b>"
                    if session.get("lang") == "en"
                    else f"⏰ <b>ጊዜ አልቋል!</b> <b>{correct_ans}</b>"
                )
                timeout_caption = _format_football_caption(
                    session,
                    status_banner=banner,
                    reveal_result=True,
                )
                await _update_football_caption_only(
                    context,
                    session,
                    timeout_caption,
                    build_football_keyboard(session, locked=True),
                )
                await asyncio.sleep(1.2)
                current = user_football_session.get(user_id)
                if current is session and not current.get("finished"):
                    await _advance_to_next_football_step(user_id, session, context)
                return
    except asyncio.CancelledError:
        return
    except Exception as exc:
        logging.warning(f"Football countdown error: {exc}")


def _schedule_football_countdown(
    user_id: int,
    session: dict,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    old_task = session.get("task")
    if old_task and not old_task.done():
        old_task.cancel()
    session["task"] = asyncio.create_task(
        _football_countdown_loop(user_id, session["token"], context)
    )


def build_quiz_lang_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(text="🇪🇹 አማርኛ (Amharic)", callback_data="game_qlang:am"),
                InlineKeyboardButton(text="🇬🇧 English", callback_data="game_qlang:en"),
            ],
            [InlineKeyboardButton(text="⬅️ ወደ መዝናኛ ጨዋታ ምርጫ", callback_data="game_lobby")],
        ]
    )


def build_quiz_grade_keyboard(lang: str) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for start_g in (1, 5, 9):
        row = [
            InlineKeyboardButton(
                text=f"{g}" if lang == "en" else f"{g}ኛ",
                callback_data=f"game_qgrade:{g}",
            )
            for g in range(start_g, start_g + 4)
        ]
        rows.append(row)
    rows.append(
        [
            InlineKeyboardButton(
                text="🌐 ቋንቋ ቀይር (Change Language)", callback_data="game_open:quiz"
            ),
            InlineKeyboardButton(text="⬅️ ወደ ጨዋታ ምርጫ", callback_data="game_lobby"),
        ]
    )
    return InlineKeyboardMarkup(rows)


def build_game_lobby_keyboard(bot_username: str | None = None) -> InlineKeyboardMarkup:
    fb_link = _private_football_deeplink(bot_username)
    fb_button = (
        InlineKeyboardButton(text="🔒⚽ ኳስ ፎቶ (Private 10s)", url=fb_link)
        if fb_link
        else InlineKeyboardButton(text="🔒⚽ ኳስ ፎቶ (Private 10s)", callback_data="game_open:football")
    )
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(text="🎲 ዕድል ቁጥር (1-10)", callback_data="game_open:dice"),
                InlineKeyboardButton(text="✊✋✌️ RPS", callback_data="game_open:rps"),
            ],
            [
                fb_button,
                InlineKeyboardButton(text="❓ Quiz (10 ጥያቄ)", callback_data="game_open:quiz"),
            ],
        ]
    )


def build_dice_keyboard() -> InlineKeyboardMarkup:
    row1 = [InlineKeyboardButton(text=str(n), callback_data=f"game_dice:{n}") for n in range(1, 6)]
    row2 = [InlineKeyboardButton(text=str(n), callback_data=f"game_dice:{n}") for n in range(6, 11)]
    return InlineKeyboardMarkup(
        [
            row1,
            row2,
            [InlineKeyboardButton(text="⬅️ ወደ መዝናኛ ጨዋታ ምርጫ", callback_data="game_lobby")],
        ]
    )


def build_rps_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(text="✊ ድንጋይ", callback_data="game_rps:rock"),
                InlineKeyboardButton(text="✋ ወረቀት", callback_data="game_rps:paper"),
                InlineKeyboardButton(text="✌️ መቀስ", callback_data="game_rps:scissors"),
            ],
            [InlineKeyboardButton(text="⬅️ ወደ መዝናኛ ጨዋታ ምርጫ", callback_data="game_lobby")],
        ]
    )


def build_quiz_keyboard(q_idx: int, choices: list[str]) -> InlineKeyboardMarkup:
    buttons = [
        [InlineKeyboardButton(text=choice, callback_data=f"game_quiz:{q_idx}:{i}")]
        for i, choice in enumerate(choices)
    ]
    buttons.append(
        [
            InlineKeyboardButton(text="📚 ክፍል ቀይር", callback_data="game_change_grade"),
            InlineKeyboardButton(text="🌐 ቋንቋ ቀይር", callback_data="game_open:quiz"),
        ]
    )
    buttons.append([InlineKeyboardButton(text="⬅️ ወደ መዝናኛ ጨዋታ ምርጫ", callback_data="game_lobby")])
    return InlineKeyboardMarkup(buttons)


def build_quiz_finished_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton(text="🔄 ድጋሚ ተጫወት (10 ጥያቄ)", callback_data="game_quiz_restart")],
            [
                InlineKeyboardButton(text="📚 ክፍል ቀይር", callback_data="game_change_grade"),
                InlineKeyboardButton(text="🌐 ቋንቋ ቀይር", callback_data="game_open:quiz"),
            ],
            [InlineKeyboardButton(text="⬅️ ወደ መዝናኛ ጨዋታ ምርጫ ተመለስ", callback_data="game_lobby")],
        ]
    )


def build_exchange_games_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton(text="⚽ DLS", callback_data="shop_ex_game:dls")],
            [InlineKeyboardButton(text="🎮 eFootball", callback_data="shop_ex_game:efootball")],
            [InlineKeyboardButton(text="🏆 FC", callback_data="shop_ex_game:fc")],
            [InlineKeyboardButton(text="🏠 ወደ /start ተመለስ", callback_data="start_back_main")],
        ]
    )


def build_payment_accounts_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(text="⚽ DLS Account", callback_data="shop_pay_acc:dls"),
                InlineKeyboardButton(text="🎮 eFootball Account", callback_data="shop_pay_acc:efootball"),
            ],
            [
                InlineKeyboardButton(text="🎵 TikTok Account", callback_data="shop_pay_acc:tiktok"),
                InlineKeyboardButton(text="✈️ Telegram Account", callback_data="shop_pay_acc:telegram"),
            ],
            [
                InlineKeyboardButton(text="📧 Google Account", callback_data="shop_pay_acc:google"),
                InlineKeyboardButton(text="✅ Telegram Verified", callback_data="shop_pay_acc:tg_verified"),
            ],
            [InlineKeyboardButton(text="🏠 ወደ /start ተመለስ", callback_data="start_back_main")],
        ]
    )


def build_birr_tiers_keyboard(prefix: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(text="2000 ብር", callback_data=f"shop_tier:{prefix}:2000"),
                InlineKeyboardButton(text="1500 ብር", callback_data=f"shop_tier:{prefix}:1500"),
            ],
            [
                InlineKeyboardButton(text="1000 ብር", callback_data=f"shop_tier:{prefix}:1000"),
                InlineKeyboardButton(text="700 ብር", callback_data=f"shop_tier:{prefix}:700"),
            ],
            [
                InlineKeyboardButton(text="500 ብር", callback_data=f"shop_tier:{prefix}:500"),
            ],
            [InlineKeyboardButton(text="⬅️ ወደ Payment ምርጫ", callback_data="shop_pay_menu")],
        ]
    )


def build_yes_no_buy_keyboard(item_code: str, back_callback: str = "shop_pay_menu") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(text="✅ አዎ", callback_data=f"shop_buy_yes:{item_code}"),
                InlineKeyboardButton(text="❌ ይቅር", callback_data=f"shop_buy_no:{item_code}"),
            ],
            [InlineKeyboardButton(text="⬅️ ተመለስ", callback_data=back_callback)],
        ]
    )


def build_start_keyboard(bot_username: str | None = None, is_private: bool = True) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(text="🎮 መዝናኛ ጨዋታ", callback_data="game_lobby"),
            InlineKeyboardButton(text="📚 Help", callback_data="help_back"),
        ],
        [
            InlineKeyboardButton(text="🔄 Exchanging Tools (Admin)", callback_data="shop_ex_menu"),
            InlineKeyboardButton(text="💳 Payment", callback_data="shop_pay_menu"),
        ],
    ]
    if is_private and bot_username:
        rows.append(
            [
                InlineKeyboardButton(
                    text="➕ ቦቱን ወደ ግሩፕ ያክሉ (Add to Group)",
                    url=f"https://t.me/{bot_username}?startgroup=true",
                )
            ]
        )
    return InlineKeyboardMarkup(rows)


def build_group_added_keyboard(bot_username: str | None = None) -> InlineKeyboardMarkup:
    start_btn = (
        InlineKeyboardButton(text="🚀 /start በግል ይጀምሩ", url=f"https://t.me/{bot_username}?start=from_group")
        if bot_username
        else InlineKeyboardButton(text="🎮 መዝናኛ ጨዋታ", callback_data="game_lobby")
    )
    return InlineKeyboardMarkup(
        [
            [
                start_btn,
                InlineKeyboardButton(text="📜 ደንቦች (/rules)", callback_data="group_rules_view"),
            ],
            [
                InlineKeyboardButton(text="🎮 ጨዋታ (/game)", callback_data="game_lobby"),
                InlineKeyboardButton(text="📚 እገዛ (/help)", callback_data="help_back"),
            ],
        ]
    )


def build_main_help_keyboard() -> InlineKeyboardMarkup:
    ordered_keys = [
        "greetings",
        "rules",
        "filters",
        "locks",
        "antiflood",
        "blocklists",
        "warnings",
        "bans",
        "pin",
        "purges",
        "reports",
    ]
    rows: list[list[InlineKeyboardButton]] = []
    for idx in range(0, len(ordered_keys), 2):
        pair = ordered_keys[idx : idx + 2]
        row = [
            InlineKeyboardButton(
                text=HELP_MODULES[k][0], callback_data=f"help_mod:{k}"
            )
            for k in pair
        ]
        rows.append(row)
    rows.append(
        [
            InlineKeyboardButton(text="🔄 Exchanging Tools (Admin)", callback_data="shop_ex_menu"),
            InlineKeyboardButton(text="💳 Payment", callback_data="shop_pay_menu"),
        ]
    )
    rows.append([InlineKeyboardButton(text="🏠 ወደ /start ተመለስ", callback_data="start_back_main")])
    return InlineKeyboardMarkup(rows)


def build_module_keyboard(module_key: str) -> InlineKeyboardMarkup:
    buttons: list[list[InlineKeyboardButton]] = []
    if module_key == "greetings":
        buttons.append(
            [
                InlineKeyboardButton(
                    text="✍️ ምሳሌ አጠቃቀም (Example) 🥀",
                    callback_data="help_ex:greetings",
                )
            ]
        )
    buttons.append(
        [InlineKeyboardButton(text="⬅️ ወደ ዋናው ዝርዝር ተመለስ", callback_data="help_back")]
    )
    return InlineKeyboardMarkup(buttons)


def init_db() -> None:
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.cursor()
        cur.execute(
            "CREATE TABLE IF NOT EXISTS warnings ("
            "chat_id INTEGER NOT NULL, "
            "user_id INTEGER NOT NULL, "
            "count INTEGER NOT NULL DEFAULT 0, "
            "PRIMARY KEY (chat_id, user_id))"
        )
        cur.execute(
            "CREATE TABLE IF NOT EXISTS chat_settings ("
            "chat_id INTEGER PRIMARY KEY, "
            "welcome_text TEXT, "
            "rules_text TEXT, "
            "antilink INTEGER NOT NULL DEFAULT 1, "
            "flood_limit INTEGER NOT NULL DEFAULT 5, "
            "welcome_enabled INTEGER NOT NULL DEFAULT 0, "
            "goodbye_enabled INTEGER NOT NULL DEFAULT 0, "
            "goodbye_text TEXT, "
            "has_custom_welcome INTEGER NOT NULL DEFAULT 0, "
            "has_custom_goodbye INTEGER NOT NULL DEFAULT 0, "
            "linkremove_enabled INTEGER NOT NULL DEFAULT 0, "
            "block_media INTEGER NOT NULL DEFAULT 0, "
            "bot_added_announced INTEGER NOT NULL DEFAULT 0)"
        )
        cur.execute(
            "CREATE TABLE IF NOT EXISTS bad_words ("
            "chat_id INTEGER NOT NULL, "
            "word TEXT NOT NULL, "
            "PRIMARY KEY (chat_id, word))"
        )
        cur.execute(
            "CREATE TABLE IF NOT EXISTS chat_filters ("
            "chat_id INTEGER NOT NULL, "
            "trigger_word TEXT NOT NULL, "
            "reply_text TEXT NOT NULL, "
            "PRIMARY KEY (chat_id, trigger_word))"
        )
        cur.execute(
            "CREATE TABLE IF NOT EXISTS known_users ("
            "user_id INTEGER PRIMARY KEY, "
            "username TEXT, "
            "first_name TEXT)"
        )
        cur.execute("PRAGMA table_info(chat_settings)")
        columns = {row[1] for row in cur.fetchall()}
        if "flood_limit" not in columns:
            cur.execute(
                "ALTER TABLE chat_settings ADD COLUMN flood_limit INTEGER NOT NULL DEFAULT 5"
            )
        if "welcome_enabled" not in columns:
            cur.execute(
                "ALTER TABLE chat_settings ADD COLUMN welcome_enabled INTEGER NOT NULL DEFAULT 0"
            )
        if "goodbye_enabled" not in columns:
            cur.execute(
                "ALTER TABLE chat_settings ADD COLUMN goodbye_enabled INTEGER NOT NULL DEFAULT 0"
            )
        if "goodbye_text" not in columns:
            cur.execute("ALTER TABLE chat_settings ADD COLUMN goodbye_text TEXT")
        if "has_custom_welcome" not in columns:
            cur.execute(
                "ALTER TABLE chat_settings ADD COLUMN has_custom_welcome INTEGER NOT NULL DEFAULT 0"
            )
        if "has_custom_goodbye" not in columns:
            cur.execute(
                "ALTER TABLE chat_settings ADD COLUMN has_custom_goodbye INTEGER NOT NULL DEFAULT 0"
            )
        if "linkremove_enabled" not in columns:
            cur.execute(
                "ALTER TABLE chat_settings ADD COLUMN linkremove_enabled INTEGER NOT NULL DEFAULT 0"
            )
        if "block_media" not in columns:
            cur.execute(
                "ALTER TABLE chat_settings ADD COLUMN block_media INTEGER NOT NULL DEFAULT 0"
            )
        if "bot_added_announced" not in columns:
            cur.execute(
                "ALTER TABLE chat_settings ADD COLUMN bot_added_announced INTEGER NOT NULL DEFAULT 0"
            )
        conn.commit()


def remember_user(user) -> None:
    if not user or getattr(user, "is_bot", False):
        return
    raw_username = getattr(user, "username", None)
    first_name = getattr(user, "first_name", None) or getattr(user, "title", None)
    clean_username = raw_username.strip().lstrip("@").lower() if raw_username else None
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT INTO known_users (user_id, username, first_name) "
            "VALUES (?, ?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET "
            "username = COALESCE(excluded.username, known_users.username), "
            "first_name = COALESCE(excluded.first_name, known_users.first_name)",
            (user.id, clean_username, first_name),
        )
        conn.commit()


def lookup_user_id_by_username(raw_username: str) -> int | None:
    clean_username = raw_username.strip().lstrip("@").lower()
    if not clean_username:
        return None
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            "SELECT user_id FROM known_users WHERE LOWER(username) = ?",
            (clean_username,),
        )
        row = cur.fetchone()
        return int(row[0]) if row else None


def get_chat_settings(chat_id: int) -> dict:
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT welcome_text, rules_text, antilink, flood_limit, "
            "welcome_enabled, goodbye_enabled, goodbye_text, "
            "has_custom_welcome, has_custom_goodbye, "
            "linkremove_enabled, block_media, bot_added_announced "
            "FROM chat_settings WHERE chat_id = ?",
            (chat_id,),
        )
        row = cur.fetchone()
    if not row:
        return {
            "welcome_text": DEFAULT_WELCOME,
            "rules_text": DEFAULT_RULES,
            "antilink": True,
            "flood_limit": 5,
            "welcome_enabled": False,
            "goodbye_enabled": False,
            "goodbye_text": DEFAULT_GOODBYE,
            "has_custom_welcome": False,
            "has_custom_goodbye": False,
            "linkremove_enabled": False,
            "block_media": False,
            "bot_added_announced": False,
        }
    return {
        "welcome_text": row[0] if row[0] else DEFAULT_WELCOME,
        "rules_text": row[1] if row[1] else DEFAULT_RULES,
        "antilink": bool(row[2]),
        "flood_limit": int(row[3]) if row[3] is not None else 5,
        "welcome_enabled": bool(row[4]) if row[4] is not None else False,
        "goodbye_enabled": bool(row[5]) if row[5] is not None else False,
        "goodbye_text": row[6] if row[6] else DEFAULT_GOODBYE,
        "has_custom_welcome": bool(row[7]) if row[7] is not None else False,
        "has_custom_goodbye": bool(row[8]) if row[8] is not None else False,
        "linkremove_enabled": bool(row[9]) if row[9] is not None else False,
        "block_media": bool(row[10]) if row[10] is not None else False,
        "bot_added_announced": bool(row[11]) if row[11] is not None else False,
    }


def upsert_settings(chat_id: int, settings: dict) -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT INTO chat_settings "
            "(chat_id, welcome_text, rules_text, antilink, flood_limit, "
            "welcome_enabled, goodbye_enabled, goodbye_text, "
            "has_custom_welcome, has_custom_goodbye, "
            "linkremove_enabled, block_media, bot_added_announced) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(chat_id) DO UPDATE SET "
            "welcome_text = excluded.welcome_text, "
            "rules_text = excluded.rules_text, "
            "antilink = excluded.antilink, "
            "flood_limit = excluded.flood_limit, "
            "welcome_enabled = excluded.welcome_enabled, "
            "goodbye_enabled = excluded.goodbye_enabled, "
            "goodbye_text = excluded.goodbye_text, "
            "has_custom_welcome = excluded.has_custom_welcome, "
            "has_custom_goodbye = excluded.has_custom_goodbye, "
            "linkremove_enabled = excluded.linkremove_enabled, "
            "block_media = excluded.block_media, "
            "bot_added_announced = excluded.bot_added_announced",
            (
                chat_id,
                settings["welcome_text"],
                settings["rules_text"],
                int(settings["antilink"]),
                int(settings["flood_limit"]),
                int(settings["welcome_enabled"]),
                int(settings["goodbye_enabled"]),
                settings["goodbye_text"],
                int(settings["has_custom_welcome"]),
                int(settings["has_custom_goodbye"]),
                int(settings["linkremove_enabled"]),
                int(settings["block_media"]),
                int(settings.get("bot_added_announced", False)),
            ),
        )
        conn.commit()


def update_single_setting(chat_id: int, key: str, value) -> None:
    s = get_chat_settings(chat_id)
    s[key] = value
    upsert_settings(chat_id, s)


def mark_bot_added_announced_once(chat_id: int) -> bool:
    with sqlite3.connect(DB_PATH) as conn:
        s = get_chat_settings(chat_id)
        if s.get("bot_added_announced"):
            return False
        s["bot_added_announced"] = True
        conn.execute(
            "INSERT INTO chat_settings "
            "(chat_id, welcome_text, rules_text, antilink, flood_limit, "
            "welcome_enabled, goodbye_enabled, goodbye_text, "
            "has_custom_welcome, has_custom_goodbye, "
            "linkremove_enabled, block_media, bot_added_announced) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1) "
            "ON CONFLICT(chat_id) DO UPDATE SET bot_added_announced = 1",
            (
                chat_id,
                s["welcome_text"],
                s["rules_text"],
                int(s["antilink"]),
                int(s["flood_limit"]),
                int(s["welcome_enabled"]),
                int(s["goodbye_enabled"]),
                s["goodbye_text"],
                int(s["has_custom_welcome"]),
                int(s["has_custom_goodbye"]),
                int(s["linkremove_enabled"]),
                int(s["block_media"]),
            ),
        )
        conn.commit()
        return True


def get_active_welcome_template(settings: dict) -> str:
    if settings["has_custom_welcome"] and settings["welcome_text"].strip():
        return settings["welcome_text"]
    return DEFAULT_WELCOME


def get_active_goodbye_template(settings: dict) -> str:
    if settings["has_custom_goodbye"] and settings["goodbye_text"].strip():
        return settings["goodbye_text"]
    return DEFAULT_GOODBYE


def add_bad_word(chat_id: int, word: str) -> None:
    clean_word = word.strip().lower()
    if not clean_word:
        return
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT OR IGNORE INTO bad_words (chat_id, word) VALUES (?, ?)",
            (chat_id, clean_word),
        )
        conn.commit()


def remove_bad_word(chat_id: int, word: str) -> bool:
    clean_word = word.strip().lower()
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            "DELETE FROM bad_words WHERE chat_id = ? AND word = ?",
            (chat_id, clean_word),
        )
        conn.commit()
        return cur.rowcount > 0


def get_bad_words(chat_id: int) -> list[str]:
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            "SELECT word FROM bad_words WHERE chat_id = ? ORDER BY word",
            (chat_id,),
        )
        return [r[0] for r in cur.fetchall()]


def set_chat_filter(chat_id: int, trigger: str, reply: str) -> None:
    clean_trigger = trigger.strip().lower()
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT INTO chat_filters (chat_id, trigger_word, reply_text) "
            "VALUES (?, ?, ?) "
            "ON CONFLICT(chat_id, trigger_word) DO UPDATE SET "
            "reply_text = excluded.reply_text",
            (chat_id, clean_trigger, reply),
        )
        conn.commit()


def get_chat_filters(chat_id: int) -> list[tuple[str, str]]:
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            "SELECT trigger_word, reply_text FROM chat_filters "
            "WHERE chat_id = ? ORDER BY trigger_word",
            (chat_id,),
        )
        return [(r[0], r[1]) for r in cur.fetchall()]


def delete_chat_filter(chat_id: int, trigger: str) -> bool:
    clean_trigger = trigger.strip().lower()
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            "DELETE FROM chat_filters WHERE chat_id = ? AND trigger_word = ?",
            (chat_id, clean_trigger),
        )
        conn.commit()
        return cur.rowcount > 0


def clear_all_chat_filters(chat_id: int) -> int:
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            "DELETE FROM chat_filters WHERE chat_id = ?",
            (chat_id,),
        )
        conn.commit()
        return cur.rowcount


def get_user_warnings(chat_id: int, user_id: int) -> int:
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT count FROM warnings WHERE chat_id = ? AND user_id = ?",
            (chat_id, user_id),
        )
        row = cur.fetchone()
        return int(row[0]) if row else 0


def set_user_warnings(chat_id: int, user_id: int, count: int) -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT INTO warnings (chat_id, user_id, count) VALUES (?, ?, ?) "
            "ON CONFLICT(chat_id, user_id) DO UPDATE SET count = excluded.count",
            (chat_id, user_id, max(0, count)),
        )
        conn.commit()


async def get_member_status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> str | None:
    if not update.effective_chat:
        return None
    if update.effective_chat.type == "private":
        return None

    if update.message and update.message.sender_chat:
        if update.message.sender_chat.id == update.effective_chat.id:
            return "administrator"

    if not update.effective_user:
        return None

    try:
        member = await context.bot.get_chat_member(
            update.effective_chat.id, update.effective_user.id
        )
        if member.status == "creator":
            return "creator"
        admins = await context.bot.get_chat_administrators(update.effective_chat.id)
        for admin in admins:
            if admin.user.id == update.effective_user.id:
                return admin.status
        return member.status
    except Exception:
        return None


async def is_user_owner(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    if update.message and update.message.sender_chat and update.effective_chat:
        if update.message.sender_chat.id == update.effective_chat.id:
            try:
                admins = await context.bot.get_chat_administrators(update.effective_chat.id)
                for admin in admins:
                    if admin.status == "creator":
                        return True
            except Exception:
                pass

    status = await get_member_status(update, context)
    return status == "creator"


async def is_user_admin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    status = await get_member_status(update, context)
    return status in ("administrator", "creator")


def extract_command_text(full_text: str | None) -> str:
    if not full_text:
        return ""
    parts = full_text.split(maxsplit=1)
    return parts[1].strip() if len(parts) > 1 else ""


def parse_filter_args(raw_args: str) -> tuple[str, str] | None:
    if not raw_args.strip():
        return None
    try:
        tokens = shlex.split(raw_args)
    except ValueError:
        parts = raw_args.strip().split(maxsplit=1)
        if len(parts) < 2:
            return None
        return parts[0].strip(), parts[1].strip()

    if len(tokens) < 2:
        return None
    trigger = tokens[0].strip()
    reply = " ".join(tokens[1:]).strip()
    if not trigger or not reply:
        return None
    return trigger, reply


def format_member_message(template: str, member, chat_title: str) -> str:
    name = esc(member.first_name or member.username or "አባል")
    username = esc(f"@{member.username}" if member.username else name)
    title_esc = esc(chat_title)
    return (
        template.replace("{name}", name)
        .replace("{username}", username)
        .replace("{chat_title}", title_esc)
    )


async def send_welcome_for_member(
    context: ContextTypes.DEFAULT_TYPE,
    chat_id: int,
    chat_title: str,
    member,
    reply_to_message_id: int | None = None,
) -> None:
    if not member or member.is_bot:
        return
    remember_user(member)
    s = get_chat_settings(chat_id)
    if not s["welcome_enabled"]:
        return

    now = time.monotonic()
    key = (chat_id, member.id)
    last_sent = recent_welcomes.get(key, 0.0)
    if now - last_sent < WELCOME_DEDUP_SECONDS:
        return
    recent_welcomes[key] = now

    template = get_active_welcome_template(s)
    text = format_member_message(template, member, chat_title)
    try:
        await context.bot.send_message(
            chat_id=chat_id,
            text=text,
            parse_mode="HTML",
            reply_to_message_id=reply_to_message_id,
        )
    except Exception:
        await context.bot.send_message(
            chat_id=chat_id,
            text=re.sub(r"<[^>]+>", "", text),
            reply_to_message_id=reply_to_message_id,
        )


def _is_joining_member(update: ChatMemberUpdated) -> bool:
    old_status = update.old_chat_member.status
    new_status = update.new_chat_member.status
    was_outside = old_status in ("left", "kicked")
    is_inside = new_status in ("member", "administrator", "creator") or (
        new_status == "restricted" and update.new_chat_member.is_member
    )
    return was_outside and is_inside


def _is_bot_added_to_group(update: ChatMemberUpdated, bot_id: int) -> bool:
    target = update.new_chat_member.user
    if not target or target.id != bot_id:
        return False
    old_status = update.old_chat_member.status
    new_status = update.new_chat_member.status
    was_outside = old_status in ("left", "kicked")
    is_inside = new_status in ("member", "administrator", "creator") or (
        new_status == "restricted" and update.new_chat_member.is_member
    )
    return was_outside and is_inside


async def _find_chat_owner(context: ContextTypes.DEFAULT_TYPE, chat_id: int):
    try:
        admins = await context.bot.get_chat_administrators(chat_id)
        for admin in admins:
            if admin.status == "creator":
                return admin.user
    except Exception:
        pass
    return None


async def handle_bot_added_to_group_once(
    context: ContextTypes.DEFAULT_TYPE,
    chat_id: int,
    chat_title: str,
    adder_user=None,
) -> None:
    if not mark_bot_added_announced_once(chat_id):
        return

    if adder_user and not adder_user.is_bot:
        remember_user(adder_user)

    owner_user = await _find_chat_owner(context, chat_id)
    if owner_user and not owner_user.is_bot:
        remember_user(owner_user)

    bot_member = None
    try:
        bot_member = await context.bot.get_chat_member(chat_id, context.bot.id)
    except Exception:
        pass

    bot_is_admin = bool(
        bot_member and bot_member.status in ("administrator", "creator")
    )
    if bot_is_admin:
        bot_status_line = "✅ ቦቱ ወደ ግሩፑ ገብቷል፤ በ <b>Admin</b> ደረጃ ዝግጁ ነው!"
    else:
        bot_status_line = (
            "✅ ቦቱ ወደ ግሩፑ ገብቷል፤ ሙሉ የማስተዳደር ስራ እንዲሰራ <b>Admin</b> ያድርጉት!"
        )

    title_esc = esc(chat_title)
    if owner_user:
        owner_mention = f'<a href="tg://user?id={owner_user.id}">{esc(owner_user.first_name)}</a>'
        owner_line = (
            f"👑 <b>የግሩፕ Owner ({owner_mention}):</b> ቦቱን <b>Admin</b> በማድረግ ሙሉ የግሩፕ ጥበቃ፣ "
            f"ማስጠንቀቂያ፣ እገዳ፣ ደንብ (/setrules) እና ማጣሪያ (/filter, /addword) እንዲያግዝዎ ያድርጉ።"
        )
    else:
        owner_line = (
            "👑 <b>የግሩፕ Owner:</b> ቦቱን <b>Admin</b> በማድረግ ሙሉ የግሩፕ ጥበቃና ማስተዳደር እንዲያግዝዎ ያድርጉ።"
        )

    adder_line = ""
    if adder_user and (not owner_user or adder_user.id != owner_user.id) and not adder_user.is_bot:
        adder_line = f'\n➕ <b>ያስገባው አባል፡</b> <a href="tg://user?id={adder_user.id}">{esc(adder_user.first_name)}</a>'

    message_text = (
        f"🎉 <b>እንኳን ወደ {title_esc} በደህና መጣሁ!</b> 🥀\n\n"
        f"{bot_status_line}{adder_line}\n"
        f"{owner_line}\n\n"
        "🚀 <b>ለሁሉም አባላት — አሁኑኑ /start ይላኩ!</b>\n"
        "• 🎮 <b>መዝናኛ ጨዋታ (/game):</b> ዕድል ቁጥር፣ ድንጋይ/ወረቀት/መቀስ፣ 1–12ኛ ክፍል Quiz እና የኳስ ፎቶ ጨዋታ!\n"
        "• 📜 <b>የግሩፕ ደንቦች (/rules):</b> የግሩፑን ህጎች ያንብቡና ያክብሩ።\n"
        "• 🤖 <b>AI እገዛ:</b> በግሩፕ ውስጥ ጥያቄ ሲጠይቁ ቦቱ በ AI ምላሽ ይሰጣል።"
    )

    try:
        await context.bot.send_message(
            chat_id=chat_id,
            text=message_text,
            reply_markup=build_group_added_keyboard(context.bot.username),
            parse_mode="HTML",
        )
    except Exception:
        plain_text = re.sub(r"<[^>]+>", "", message_text)
        await context.bot.send_message(
            chat_id=chat_id,
            text=plain_text,
            reply_markup=build_group_added_keyboard(context.bot.username),
        )


def get_private_start_message_text() -> str:
    return (
        "👋 <b>እንኳን በደህና መጡ!</b> 🥀\n\n"
        "ይህን ትልቅ ቦት የሰራ ድንቁ እኔ ዮናታን አስማማው ነኝ።\n\n"
        "ግሩፕዎን ለማስተዳደር፣ አዳዲስ ወይም ተመላሽ አባላትን ሰላም ለማለት፣ ደንቦችን ለማስቀመጥ እና ስፓም/ሊንክ/ክልክል ነገሮችን ለመከላከል እረዳለሁ።\n"
        "• የቦቱን መዝናኛ ጨዋታ ለመጫወት <b>/game</b> ይላኩ ወይም ከታች ያሉትን ቁልፎች ይጫኑ።"
    )


def get_group_start_message_text(chat_title: str, total_started: int) -> str:
    return (
        f"👋 <b>እንኳን ወደ {esc(chat_title)} በደህና መጡ!</b> 🥀\n\n"
        "ይህ ቦት ግሩፑን ለማስተዳደር፣ መዝናኛ ጨዋታዎችን (/game) ለማጫወት እና በግሩፕ ውስጥ የ AI ምላሽ ለመስጠት ዝግጁ ነው።\n"
        f"• 📊 በዚህ ግሩፕ /start ያሉ ሰዎች ብዛት፡ <b>{total_started}</b>\n"
        "• 🎮 ጨዋታ ለመጀመር <b>/game</b> ወይም <b>/help</b> ይላኩ።"
    )


async def game_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    if update.effective_user:
        remember_user(update.effective_user)
    await update.message.reply_text(
        "🎮 <b>የቦቱ መዝናኛ ጨዋታ (Fun Game)</b> 🥀\n"
        "ከታች ካሉት ጨዋታዎች አንዱን መርጠው ይጫወቱ፦\n"
        "• 🎲 <b>ዕድል ቁጥር (1–10)</b> — ቦቱ የመረጠውን ቁጥር ይገምቱ\n"
        "• ✊✋✌️ <b>ድንጋይ · ወረቀት · መቀስ</b> — ከቦቱ ጋር ይጫወቱ\n"
        "• 🔒⚽ <b>ኳስ ፎቶ (Private 10s)</b> — በግል ቻት ብቻ፣ 10 ሰከንድ ቆጠራ\n"
        "• ❓ <b>Quiz (10 ጥያቄ)</b> — ቋንቋና ክፍል መርጠው ይጫወቱ",
        reply_markup=build_game_lobby_keyboard(context.bot.username),
        parse_mode="HTML",
    )


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_user or not update.effective_chat:
        return
    remember_user(update.effective_user)
    is_private = update.effective_chat.type == "private"

    if (
        is_private
        and context.args
        and context.args[0].lower() == "football"
    ):
        await _prompt_football_language_in_private(
            context=context,
            user_id=update.effective_user.id,
            source_message=update.message,
        )
        return

    if is_private:
        await update.message.reply_text(
            get_private_start_message_text(),
            reply_markup=build_start_keyboard(context.bot.username, is_private=True),
            parse_mode="HTML",
        )
        return

    chat_id = update.effective_chat.id
    chat_title = update.effective_chat.title or "ግሩፑ"
    started_set = group_start_users[chat_id]
    started_set.add(update.effective_user.id)
    total_started = len(started_set)

    await update.message.reply_text(
        get_group_start_message_text(chat_title, total_started),
        reply_markup=build_start_keyboard(context.bot.username, is_private=False),
        parse_mode="HTML",
    )

    if total_started >= FAMOUS_START_THRESHOLD and chat_id not in group_famous_announced:
        group_famous_announced.add(chat_id)
        await context.bot.send_message(
            chat_id=chat_id,
            text=(
                f"🌟🔥 <b>ቦቱ በ {esc(chat_title)} ውስጥ ታዋቂ እየሆነ ነው!</b>\n"
                f"አስቀድመው <b>{total_started} የተለያዩ ሰዎች</b> /start በማለት ቦቱን ተጠቅመዋል።"
            ),
            parse_mode="HTML",
        )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    if update.effective_user:
        remember_user(update.effective_user)
    await update.message.reply_text(
        "📚 <b>የእገዛ ዝርዝር (Help Menu)</b> 🥀\n"
        "ስለሚፈልጉት ክፍል ዝርዝር ማብራሪያ እና ትዕዛዞች ለማየት ከታች ያሉትን ቁልፎች ይጫኑ፡",
        reply_markup=build_main_help_keyboard(),
        parse_mode="HTML",
    )


async def help_callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not query or not query.data or not query.from_user or not query.message:
        return
    remember_user(query.from_user)

    data = query.data
    user_id = query.from_user.id
    is_private = query.message.chat.type == "private"

    old_fb = user_football_session.get(user_id)
    if old_fb and old_fb.get("task") and not old_fb["task"].done() and not data.startswith("game_fb:"):
        old_fb["finished"] = True
        old_fb["task"].cancel()

    # ---- Exchanging Tools (Admin) & Payment Flow ----
    if data == "shop_ex_menu":
        await query.answer()
        await query.edit_message_text(
            "🔄 <b>Exchanging Tools (Admin)</b>\n\n"
            f"ከሰው ጋር እንደ <b>Admin</b> ሆኖ ለመቀያየር (Exchange) የሚፈልጉትን አካውንት ይምረጡ። "
            f"ቦቱ ወደዚህ username ይልክዎታል፦ <b>{esc(ADMIN_EXCHANGE_USERNAME)}</b>",
            reply_markup=build_exchange_games_keyboard(),
            parse_mode="HTML",
        )
        return

    if data.startswith("shop_ex_game:"):
        await query.answer()
        game_key = data.split(":", 1)[1]
        game_labels = {
            "dls": "DLS",
            "efootball": "eFootball",
            "fc": "FC",
        }
        game_name = game_labels.get(game_key, game_key.upper())
        await query.edit_message_text(
            f"🔄 <b>{esc(game_name)} Exchange (Admin)</b>\n\n"
            f"የ <b>{esc(game_name)}</b> አካውንትዎን ከሰው ጋር እንደ <b>Admin</b> ሆኖ ለማቀያየር "
            f"በቀጥታ ወደ <b>{esc(ADMIN_EXCHANGE_USERNAME)}</b> ይሂዱና ያናግሩ፦\n\n"
            f"👉 Admin፡ <b>{esc(ADMIN_EXCHANGE_USERNAME)}</b>",
            reply_markup=build_exchange_games_keyboard(),
            parse_mode="HTML",
        )
        return

    if data == "shop_pay_menu":
        await query.answer()
        context.user_data["awaiting_payment_ss"] = None
        context.user_data["awaiting_delivery_target"] = None
        await query.edit_message_text(
            "💳 <b>Payment — አካውንት መግዛት</b>\n\n"
            "መግዛት የሚፈልጉትን አካውንት ይምረጡ፦",
            reply_markup=build_payment_accounts_keyboard(),
            parse_mode="HTML",
        )
        return

    if data.startswith("shop_pay_acc:"):
        await query.answer()
        acc_type = data.split(":", 1)[1]
        if acc_type == "dls":
            await query.edit_message_text(
                "⚽ <b>DLS</b> — የብር መጠን ይምረጡ (2000፣ 1500፣ 1000፣ 700፣ 500)፦",
                reply_markup=build_birr_tiers_keyboard("dls"),
                parse_mode="HTML",
            )
        elif acc_type == "efootball":
            await query.edit_message_text(
                "🎮 <b>eFootball Account</b> — የብር መጠን ይምረጡ (2000፣ 1500፣ 1000፣ 700፣ 500)፦",
                reply_markup=build_birr_tiers_keyboard("efoot"),
                parse_mode="HTML",
            )
        elif acc_type == "tiktok":
            await query.edit_message_text(
                "🎵 <b>TikTok Account</b> — የብር መጠን ይምረጡ (2000፣ 1500፣ 1000፣ 700፣ 500)፦",
                reply_markup=build_birr_tiers_keyboard("tiktok"),
                parse_mode="HTML",
            )
        elif acc_type == "telegram":
            try:
                await query.message.delete()
            except Exception:
                pass
            await _send_demo_screenshot_item(
                context=context,
                chat_id=query.message.chat_id,
                item_code="telegram_acc",
                caption="✈️ <b>Telegram Account</b>\nናሙና Screenshot\n\nይህንን አካውንት ይገዛሉ?",
                markup=build_yes_no_buy_keyboard("telegram_acc", "shop_pay_menu"),
            )
        elif acc_type == "google":
            try:
                await query.message.delete()
            except Exception:
                pass
            await _send_demo_screenshot_item(
                context=context,
                chat_id=query.message.chat_id,
                item_code="google_acc",
                caption="📧 <b>Google Account</b>\nናሙና Screenshot\n\nይህንን አካውንት ይገዛሉ?",
                markup=build_yes_no_buy_keyboard("google_acc", "shop_pay_menu"),
            )
        elif acc_type == "tg_verified":
            try:
                await query.message.delete()
            except Exception:
                pass
            await _send_demo_screenshot_item(
                context=context,
                chat_id=query.message.chat_id,
                item_code="tg_verified",
                caption="✅ <b>Telegram Verified</b>\nናሙና Screenshot\n\nይህንን አገልግሎት ይገዛሉ?",
                markup=build_yes_no_buy_keyboard("tg_verified", "shop_pay_menu"),
            )
        return

    if data.startswith("shop_tier:"):
        await query.answer()
        _, prefix, amount = data.split(":", 2)
        if prefix == "dls":
            detail_msg = DLS_SQUADS.get(
                amount, f"⚽ <b>DLS Team — {esc(amount)} ብር</b>\n\nይህንን Team ይገዛሉ?"
            )
            back_cb = "shop_pay_acc:dls"
        elif prefix == "efoot":
            detail_msg = EFOOTBALL_ACCOUNTS.get(
                amount, f"🎮 <b>eFootball Account — {esc(amount)} ብር</b>\n\nይህንን አካውንት ይገዛሉ?"
            )
            back_cb = "shop_pay_acc:efootball"
        else:
            detail_msg = TIKTOK_ACCOUNTS.get(
                amount, f"🎵 <b>TikTok Account — {esc(amount)} ብር</b>\n\nይህንን አካውንት ይገዛሉ?"
            )
            back_cb = "shop_pay_acc:tiktok"

        item_code = f"{prefix}_{amount}"
        try:
            await query.message.delete()
        except Exception:
            pass
        await _send_demo_screenshot_item(
            context=context,
            chat_id=query.message.chat_id,
            item_code=item_code,
            caption=detail_msg,
            markup=build_yes_no_buy_keyboard(item_code, back_cb),
        )
        return

    if data.startswith("shop_buy_yes:"):
        await query.answer()
        item_code = data.split(":", 1)[1]
        context.user_data["awaiting_payment_ss"] = item_code
        context.user_data["awaiting_delivery_target"] = None
        pay_text = (
            f"📲 <b>Telebirr</b>\n\n"
            f"ቁጥሩን Copy አድርገው በቀጥታ ወደ <b>Telebirr</b> ውስጥ ያስገቡ፦\n"
            f"<code>{esc(TELEBIRR_PHONE)}</code>\n\n"
            "ካስገቡ በኋላ <b>Screenshot</b> እዚህ ይላኩ።"
        )
        try:
            await query.edit_message_text(pay_text, parse_mode="HTML")
        except Exception:
            await context.bot.send_message(
                chat_id=query.message.chat_id,
                text=pay_text,
                parse_mode="HTML",
            )
        return

    if data.startswith("shop_buy_no:"):
        await query.answer()
        context.user_data["awaiting_payment_ss"] = None
        context.user_data["awaiting_delivery_target"] = None
        cancel_text = "❌ ግዢው ተሰርዟል።\n\n/start ይላኩ።"
        try:
            await query.edit_message_text(
                cancel_text,
                reply_markup=build_start_keyboard(context.bot.username, is_private=is_private),
                parse_mode="HTML",
            )
        except Exception:
            await context.bot.send_message(
                chat_id=query.message.chat_id,
                text=cancel_text,
                reply_markup=build_start_keyboard(context.bot.username, is_private=is_private),
                parse_mode="HTML",
            )
        return

    if data == "group_rules_view":
        await query.answer()
        s = get_chat_settings(query.message.chat_id)
        await context.bot.send_message(
            chat_id=query.message.chat_id,
            text=s["rules_text"],
            parse_mode="HTML",
        )
        return

    if data == "game_lobby":
        await query.answer()
        if old_fb:
            await _delete_message_safely(context, old_fb["chat_id"], old_fb.get("message_id"))
        await query.edit_message_text(
            "🎮 <b>የቦቱ መዝናኛ ጨዋታ (Fun Game)</b> 🥀\n"
            "የሚፈልጉትን ጨዋታ ይምረጡ፦",
            reply_markup=build_game_lobby_keyboard(context.bot.username),
            parse_mode="HTML",
        )
        return

    if data == "game_open:football":
        if not is_private:
            link = _private_football_deeplink(context.bot.username)
            await query.answer(
                "🔒 ⚽ ኳስ ፎቶ (10s) በግል (Private) ብቻ ይሰራል!",
                show_alert=True,
            )
            if link:
                await context.bot.send_message(
                    chat_id=query.message.chat_id,
                    text=f"🔒 <b>{esc(query.from_user.first_name)}</b>፣ <b>⚽ ኳስ ፎቶ (10s)</b> በግል (Private) ብቻ ይሰራል።",
                    reply_markup=InlineKeyboardMarkup(
                        [[InlineKeyboardButton(text="🔒 በግል (Private) ክፈት", url=link)]]
                    ),
                    parse_mode="HTML",
                )
            return

        await query.answer()
        try:
            await query.message.delete()
        except Exception:
            pass
        await _prompt_football_language_in_private(
            context=context,
            user_id=user_id,
            source_message=None,
        )
        return

    if data.startswith("game_fblang:"):
        if not is_private:
            await query.answer("🔒 በግል (Private) ብቻ ይሰራል።", show_alert=True)
            return
        await query.answer()
        lang_code = data.split(":", 1)[1]
        try:
            await query.message.delete()
        except Exception:
            pass
        await _launch_private_football_game(
            context=context,
            user_id=user_id,
            lang=lang_code,
        )
        return

    if data.startswith("game_fb:"):
        if not is_private:
            await query.answer("🔒 ይህ ጨዋታ በግል (Private) ብቻ ይሰራል።", show_alert=True)
            return
        await query.answer()
        _, tok_str, c_str = data.split(":", 2)
        tok_val = int(tok_str)
        chosen_idx = int(c_str)
        session = user_football_session.get(user_id)
        if not session or session.get("token") != tok_val or session.get("answered") or session.get("finished"):
            return

        session["answered"] = True
        task = session.get("task")
        if task and not task.done():
            task.cancel()

        correct_idx = session["correct_idx"]
        correct_ans = esc(session["choices"][correct_idx])
        if chosen_idx == correct_idx:
            session["score"] += 1
            banner = (
                f"✅ <b>Correct!</b> <b>{correct_ans}</b>"
                if session.get("lang") == "en"
                else f"✅ <b>ትክክል!</b> <b>{correct_ans}</b>"
            )
        else:
            banner = (
                f"❌ <b>Wrong!</b> <b>{correct_ans}</b>"
                if session.get("lang") == "en"
                else f"❌ <b>ስህተት!</b> <b>{correct_ans}</b>"
            )

        result_caption = _format_football_caption(
            session,
            status_banner=banner,
            chosen_idx=chosen_idx,
            reveal_result=True,
        )
        await _update_football_caption_only(
            context=context,
            session=session,
            caption=result_caption,
            markup=build_football_keyboard(session, chosen_idx=chosen_idx, locked=True),
        )
        await asyncio.sleep(1.0)
        current = user_football_session.get(user_id)
        if current is session and not current.get("finished"):
            await _advance_to_next_football_step(user_id, session, context)
        return

    await query.answer()

    if data == "game_open:dice":
        await query.edit_message_text(
            "🎲 <b>ዕድል ቁጥር (1–10)</b>\n"
            "ቦቱ ከ 1 እስከ 10 አንድ ቁጥር መርጧል። የትኛው ይመስልዎታል?",
            reply_markup=build_dice_keyboard(),
            parse_mode="HTML",
        )
        return

    if data.startswith("game_dice:"):
        guess = int(data.split(":", 1)[1])
        bot_num = random.randint(1, 10)
        outcome = (
            "🎉 <b>በትክክል አገኙት!</b> በጣም ጥሩ ዕድል!"
            if guess == bot_num
            else f"😅 <b>አላገኙትም!</b> የቦቱ ቁጥር <b>{bot_num}</b> ነበር።"
        )
        await query.edit_message_text(
            f"🎲 <b>ዕድል ቁጥር ውጤት</b>\n"
            f"• የእርስዎ ምርጫ፡ <b>{guess}</b>\n"
            f"• የቦቱ ቁጥር፡ <b>{bot_num}</b>\n\n{outcome}",
            reply_markup=build_dice_keyboard(),
            parse_mode="HTML",
        )
        return

    if data == "game_open:rps":
        await query.edit_message_text(
            "✊✋✌️ <b>ድንጋይ · ወረቀት · መቀስ</b>\n"
            "ከታች ያሉትን ቁልፎች ተጭነው ይጫወቱ፦",
            reply_markup=build_rps_keyboard(),
            parse_mode="HTML",
        )
        return

    if data.startswith("game_rps:"):
        user_choice = data.split(":", 1)[1]
        bot_choice = random.choice(["rock", "paper", "scissors"])
        labels = {
            "rock": "✊ ድንጋይ",
            "paper": "✋ ወረቀት",
            "scissors": "✌️ መቀስ",
        }
        if user_choice == bot_choice:
            verdict = "🤝 <b>አቻ (Draw)!</b> እንደገና ይሞክሩ።"
        elif (
            (user_choice == "rock" and bot_choice == "scissors")
            or (user_choice == "paper" and bot_choice == "rock")
            or (user_choice == "scissors" and bot_choice == "paper")
        ):
            verdict = "🏆 <b>እርስዎ አሸነፉ!</b> ጎበዝ!"
        else:
            verdict = "🤖 <b>ቦቱ አሸነፈ!</b> እንደገና ይሞክሩ።"

        await query.edit_message_text(
            f"🎮 <b>RPS ውጤት</b>\n"
            f"• እርስዎ፡ <b>{labels[user_choice]}</b>\n"
            f"• ቦቱ፡ <b>{labels[bot_choice]}</b>\n\n{verdict}",
            reply_markup=build_rps_keyboard(),
            parse_mode="HTML",
        )
        return

    if data == "game_open:quiz":
        session = get_quiz_session(user_id)
        session["lang"] = None
        session["grade"] = None
        await query.edit_message_text(
            "🌐 <b>የ Quiz ቋንቋ ይምረጡ (Choose Quiz Language)</b>\n"
            "• 🇪🇹 አማርኛ (Amharic)\n"
            "• 🇬🇧 English",
            reply_markup=build_quiz_lang_keyboard(),
            parse_mode="HTML",
        )
        return

    if data.startswith("game_qlang:"):
        lang_code = data.split(":", 1)[1]
        session = get_quiz_session(user_id)
        session["lang"] = lang_code
        session["grade"] = None
        lang_label = "🇪🇹 አማርኛ" if lang_code == "am" else "🇬🇧 English"
        await query.edit_message_text(
            f"📚 <b>ክፍል / ደረጃ ይምረጡ (Select Grade 1–12)</b>\n"
            f"• የተመረጠው ቋንቋ፡ <b>{lang_label}</b>\n"
            f"ለምሳሌ 12 ከመረጡ የ 12ኛ ክፍል ጥያቄ፣ 1 ከመረጡ የ 1ኛ ክፍል ጥያቄ ይሰጣል።",
            reply_markup=build_quiz_grade_keyboard(lang_code),
            parse_mode="HTML",
        )
        return

    if data == "game_change_grade":
        session = get_quiz_session(user_id)
        lang_code = session.get("lang") or "am"
        lang_label = "🇪🇹 አማርኛ" if lang_code == "am" else "🇬🇧 English"
        await query.edit_message_text(
            f"📚 <b>አዲስ ክፍል / ደረጃ ይምረጡ (1–12)</b>\n"
            f"• ቋንቋ፡ <b>{lang_label}</b>",
            reply_markup=build_quiz_grade_keyboard(lang_code),
            parse_mode="HTML",
        )
        return

    if data.startswith("game_qgrade:"):
        grade_num = int(data.split(":", 1)[1])
        session = get_quiz_session(user_id)
        lang_code = session.get("lang") or "am"
        session["lang"] = lang_code
        session["grade"] = grade_num

        state = get_or_create_daily_quiz(user_id, start_new_round=False)
        q_idx, question, choices = pick_random_question_for_user(user_id, lang_code, grade_num)
        q_num = state["round_answered"] + 1
        rate_str = (
            f"{state['daily_correct']}/{state['daily_answered']}"
            if state["daily_answered"] > 0
            else "0/10"
        )
        lang_badge = "🇪🇹 አማርኛ" if lang_code == "am" else "🇬🇧 English"
        grade_badge = f"Grade {grade_num}" if lang_code == "en" else f"{grade_num}ኛ ክፍል"

        await query.edit_message_text(
            f"❓ <b>Quiz ({q_num}/{QUIZ_ROUND_LENGTH})</b> | {lang_badge} • <b>{grade_badge}</b> | 📊 የዛሬ Rate፡ <b>{rate_str}</b>\n\n"
            f"<b>{esc(question)}</b>",
            reply_markup=build_quiz_keyboard(q_idx, choices),
            parse_mode="HTML",
        )
        return

    if data == "game_quiz_restart":
        session = get_quiz_session(user_id)
        lang_code = session.get("lang") or "am"
        grade_num = session.get("grade") or 1
        state = get_or_create_daily_quiz(user_id, start_new_round=True)
        q_idx, question, choices = pick_random_question_for_user(user_id, lang_code, grade_num)
        rate_str = (
            f"{state['daily_correct']}/{state['daily_answered']}"
            if state["daily_answered"] > 0
            else "0/10"
        )
        lang_badge = "🇪🇹 አማርኛ" if lang_code == "am" else "🇬🇧 English"
        grade_badge = f"Grade {grade_num}" if lang_code == "en" else f"{grade_num}ኛ ክፍል"

        await query.edit_message_text(
            f"❓ <b>Quiz (1/{QUIZ_ROUND_LENGTH})</b> | {lang_badge} • <b>{grade_badge}</b> | 📊 የዛሬ Rate፡ <b>{rate_str}</b>\n\n"
            f"<b>{esc(question)}</b>",
            reply_markup=build_quiz_keyboard(q_idx, choices),
            parse_mode="HTML",
        )
        return

    if data.startswith("game_quiz:"):
        _, q_str, c_str = data.split(":", 2)
        q_idx = int(q_str)
        c_idx = int(c_str)
        q_lang, q_grade, question, choices, correct_idx = QUIZ_BANK[q_idx]
        is_correct = c_idx == correct_idx

        state = get_or_create_daily_quiz(user_id)
        state["round_answered"] += 1
        state["daily_answered"] += 1
        if is_correct:
            state["round_correct"] += 1
            state["daily_correct"] += 1

        correct_ans_esc = esc(choices[correct_idx])
        if is_correct:
            result_line = f"✅ <b>ትክክለኛ መልስ!</b> ({correct_ans_esc}) 🎉"
        else:
            result_line = f"❌ <b>የተሳሳተ መልስ!</b> ትክክለኛው መልስ፡ <b>{correct_ans_esc}</b>"

        if state["round_answered"] >= QUIZ_ROUND_LENGTH:
            state["completed_round"] = True
            round_score = state["round_correct"]
            daily_score = state["daily_correct"]
            daily_total = state["daily_answered"]
            percent = int((round_score / QUIZ_ROUND_LENGTH) * 100)
            await query.edit_message_text(
                f"{result_line}\n\n"
                f"🏁 <b>የ 10 ጥያቄ ዙር ተጠናቋል!</b>\n"
                f"• የዚህ ዙር ውጤት፡ <b>{round_score}/{QUIZ_ROUND_LENGTH}</b> (<b>{percent}%</b>)\n"
                f"• የዛሬ ጠቅላላ Rate፡ <b>{daily_score}/{daily_total}</b> የተመለሰ\n\n"
                "ድጋሚ መጫወት፣ ክፍል/ቋንቋ መቀየር ወይም ወደ ጨዋታ ምርጫ መመለስ ይችላሉ፦",
                reply_markup=build_quiz_finished_keyboard(),
                parse_mode="HTML",
            )
            return

        session = get_quiz_session(user_id)
        lang_code = session.get("lang") or q_lang
        grade_num = session.get("grade") or q_grade
        next_idx, next_q, next_choices = pick_random_question_for_user(
            user_id, lang_code, grade_num
        )
        next_q_num = state["round_answered"] + 1
        rate_str = f"{state['daily_correct']}/{state['daily_answered']}"
        lang_badge = "🇪🇹 አማርኛ" if lang_code == "am" else "🇬🇧 English"
        grade_badge = f"Grade {grade_num}" if lang_code == "en" else f"{grade_num}ኛ ክፍል"

        await query.edit_message_text(
            f"{result_line}\n"
            f"📊 የዛሬ Rate፡ <b>{rate_str}</b>\n\n"
            f"━━━━━━━━━━━━━━\n"
            f"❓ <b>ጥያቄ {next_q_num}/{QUIZ_ROUND_LENGTH}</b> ({lang_badge} • <b>{grade_badge}</b>)፡\n<b>{esc(next_q)}</b>",
            reply_markup=build_quiz_keyboard(next_idx, next_choices),
            parse_mode="HTML",
        )
        return

    if data == "start_back_main":
        await query.edit_message_text(
            get_private_start_message_text()
            if is_private
            else get_group_start_message_text(
                query.message.chat.title or "ግሩፑ",
                len(group_start_users[query.message.chat_id]),
            ),
            reply_markup=build_start_keyboard(context.bot.username, is_private=is_private),
            parse_mode="HTML",
        )
        return

    if data == "help_back":
        await query.edit_message_text(
            "📚 <b>የእገዛ ዝርዝር (Help Menu)</b> 🥀\n"
            "ስለሚፈልጉት ክፍል ዝርዝር ማብራሪያ እና ትዕዛዞች ለማየት ከታች ያሉትን ቁልፎች ይጫኑ፡",
            reply_markup=build_main_help_keyboard(),
            parse_mode="HTML",
        )
        return

    if data.startswith("help_mod:"):
        mod_key = data.split(":", 1)[1]
        if mod_key in HELP_MODULES:
            await query.edit_message_text(
                HELP_MODULES[mod_key][1],
                reply_markup=build_module_keyboard(mod_key),
                parse_mode="HTML",
            )
        return

    if data == "help_ex:greetings":
        example_text = (
            "✍️ <b>Greetings ምሳሌ አጠቃቀም 🥀：</b>\n\n"
            "1️⃣ የራስዎን የሰላምታ መልእክት ማዘጋጀት (Admin)：\n"
            "/setwelcome 🥀 ሰላም {name} ({username})፣ ወደ {chat_title} በደህና መጡ!\n\n"
            "2️⃣ ወደ ቦቱ ራሱ welcome መመለስ (Admin)：\n"
            "/resetwelcome\n\n"
            "3️⃣ ሰላምታን ማብራት / ማጥፋት (Admin)：\n"
            "• /welcome on 🟢 → አዲስ ወይም ተመላሽ ሰው join ሲል ቦቱ ሰላምታ ይልካል\n"
            "• /welcome off 🔴 → ሰው ቢገባም ሰላምታ አይልክም\n"
            "• /welcome → አሁን ያለውን ሁኔታና መልእክት ማየት"
        )
        await query.edit_message_text(
            example_text,
            reply_markup=build_module_keyboard("greetings"),
            parse_mode="HTML",
        )


async def linkremove_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    if update.effective_chat.type == "private":
        await update.message.reply_text("ℹ️ ይህ ትዕዛዝ (/linkremove) በግሩፕ ውስጥ ብቻ ይሰራል።")
        return
    if not await is_user_owner(update, context):
        return
    update_single_setting(update.effective_chat.id, "linkremove_enabled", True)
    await update.message.reply_text(
        "🔗🚫 <b>Link Remove በርቷል!</b> ከአሁን ጀምሮ ማንኛውም አባል <b>Link</b>፣ <b>ብልግና</b> ወይም <b>Lonko</b> ሲልክ መልእክቱ <b>ወዲያውኑ ይሰረዛል</b> እንዲሁም <b>ማስጠንቀቂያ ይሰጣል</b>።",
        parse_mode="HTML",
    )


async def unlinkremove_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    if update.effective_chat.type == "private":
        await update.message.reply_text("ℹ️ ይህ ትዕዛዝ (/unlinkremove) በግሩፕ ውስጥ ብቻ ይሰራል።")
        return
    if not await is_user_owner(update, context):
        return
    update_single_setting(update.effective_chat.id, "linkremove_enabled", False)
    await update.message.reply_text(
        "🔗✅ <b>Link Remove ጠፍቷል!</b> (/unlinkremove ተፈጽሟል።)",
        parse_mode="HTML",
    )


async def setwelcome_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    if update.effective_chat.type == "private":
        await update.message.reply_text("ℹ️ ይህ ትዕዛዝ (/setwelcome) በግሩፕ ውስጥ ብቻ ይሰራል።")
        return

    if not await is_user_admin(update, context):
        return

    new_welcome = extract_command_text(update.message.text)
    s = get_chat_settings(update.effective_chat.id)
    active_template = get_active_welcome_template(s)
    if not new_welcome:
        source_label = (
            "የተዘጋጀው (/setwelcome)"
            if s["has_custom_welcome"]
            else "የቦቱ ራሱ Welcome (Default)"
        )
        await update.message.reply_text(
            "🥀 <b>የሰላምታ መልእክት ማዘጋጃ (/setwelcome)</b>\n"
            "አጠቃቀም፡ /setwelcome &lt;ጽሑፍ&gt;\n"
            "ተለዋዋጮች፡ {name}፣ {username}፣ {chat_title}\n\n"
            f"📌 <b>አሁን የሚሠራው ምንጭ፡</b> {esc(source_label)}\n"
            f"📄 <b>መልእክቱ፡</b>\n{esc(active_template)}",
            parse_mode="HTML",
        )
        return

    s["welcome_text"] = new_welcome
    s["has_custom_welcome"] = True
    upsert_settings(update.effective_chat.id, s)
    await update.message.reply_text(
        f"✅ የሰላምታ መልእክት ተቀምጧል 🥀\n"
        f"አዲስ ወይም ተመላሽ ሰው join ሲል (/welcome on ከሆነ) ይህ ይላካል፡\n\n{esc(new_welcome)}",
        parse_mode="HTML",
    )


async def resetwelcome_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    if update.effective_chat.type == "private":
        await update.message.reply_text("ℹ️ ይህ ትዕዛዝ በግሩፕ ውስጥ ብቻ ይሰራል።")
        return
    if not await is_user_admin(update, context):
        return
    s = get_chat_settings(update.effective_chat.id)
    s["welcome_text"] = DEFAULT_WELCOME
    s["has_custom_welcome"] = False
    upsert_settings(update.effective_chat.id, s)
    await update.message.reply_text(
        "🔄 ወደ <b>የቦቱ ራሱ Welcome</b> ተመልሷል 🥀\n"
        "አሁን /setwelcome ስለሌለ አዲስ ወይም ተመላሽ ሰው join ሲል የቦቱ ራሱ welcome ይላካል።",
        parse_mode="HTML",
    )


async def setgoodbye_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    if update.effective_chat.type == "private":
        await update.message.reply_text("ℹ️ ይህ ትዕዛዝ በግሩፕ ውስጥ ብቻ ይሰራል።")
        return
    if not await is_user_admin(update, context):
        return
    new_goodbye = extract_command_text(update.message.text)
    if not new_goodbye:
        await update.message.reply_text(
            "🥀 <b>የመሰናበቻ መልእክት ማዘጋጃ (/setgoodbye)</b>\n"
            "አጠቃቀም፡ /setgoodbye &lt;ጽሑፍ&gt;\n"
            "ተለዋዋጮች፡ {name}፣ {username}፣ {chat_title}",
            parse_mode="HTML",
        )
        return
    s = get_chat_settings(update.effective_chat.id)
    s["goodbye_text"] = new_goodbye
    s["has_custom_goodbye"] = True
    upsert_settings(update.effective_chat.id, s)
    await update.message.reply_text("✅ የመሰናበቻ መልእክት ተቀምጧል 🥀")


async def resetgoodbye_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    if update.effective_chat.type == "private":
        await update.message.reply_text("ℹ️ ይህ ትዕዛዝ በግሩፕ ውስጥ ብቻ ይሰራል።")
        return
    if not await is_user_admin(update, context):
        return
    s = get_chat_settings(update.effective_chat.id)
    s["goodbye_text"] = DEFAULT_GOODBYE
    s["has_custom_goodbye"] = False
    upsert_settings(update.effective_chat.id, s)
    await update.message.reply_text("🔄 ወደ <b>የቦቱ ራሱ Goodbye</b> ተመልሷል 🥀", parse_mode="HTML")


async def welcome_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    if update.effective_chat.type == "private":
        await update.message.reply_text("ℹ️ ይህ ትዕዛዝ (/welcome) በግሩፕ ውስጥ ብቻ ይሰራል። 🥀")
        return

    s = get_chat_settings(update.effective_chat.id)
    chat_title = update.effective_chat.title or "ግሩፑ"
    active_template = get_active_welcome_template(s)

    if not context.args:
        if not await is_user_admin(update, context):
            return
        welcome_badge = "🟢 በርቷል (ON)" if s["welcome_enabled"] else "🔴 ጠፍቷል (OFF)"
        goodbye_badge = "🟢 በርቷል (ON)" if s["goodbye_enabled"] else "🔴 ጠፍቷል (OFF)"
        source_label = (
            "የተዘጋጀው (/setwelcome)"
            if s["has_custom_welcome"]
            else "🤖 የቦቱ ራሱ Welcome (Default)"
        )
        sample_user = update.effective_user
        preview_text = (
            format_member_message(active_template, sample_user, chat_title)
            if sample_user
            else esc(active_template)
        )
        await update.message.reply_text(
            f"🥀 <b>የ {esc(chat_title)} Welcome ቅንብር</b> ✨\n"
            f"• Welcome ሁኔታ፡ <b>{welcome_badge}</b>\n"
            f"• Goodbye ሁኔታ፡ <b>{goodbye_badge}</b>\n"
            f"• የሚላከው መልእክት፡ <b>{esc(source_label)}</b>\n\n"
            f"📜 <b>አሁን የተቀመጠው የሰላምታ መልእክት፡</b>\n{esc(active_template)}\n\n"
            f"👀 <b>የናሙና እይታ (Preview) 🥀：</b>\n{preview_text}\n\n"
            "⚙️ <b>የ Admin ትዕዛዞች፡</b>\n"
            "• /welcome on 🟢 / /welcome off 🔴\n"
            "• /setwelcome &lt;ጽሑፍ&gt; (የራስዎን ለማዘጋጀት)\n"
            "• /resetwelcome (ወደ ቦቱ ራሱ ለመመለስ)",
            parse_mode="HTML",
        )
        return

    if not await is_user_admin(update, context):
        return

    arg = context.args[0].lower()
    if arg not in ("on", "off", "yes", "no"):
        await update.message.reply_text(
            "⚠️ አጠቃቀም፡ /welcome 🥀 (ለማየት) ወይም /welcome on|off (ለማብራት/ለማጥፋት)",
        )
        return

    enabled = arg in ("on", "yes")
    update_single_setting(update.effective_chat.id, "welcome_enabled", enabled)
    status_emoji = "🟢" if enabled else "🔴"
    status_label = "በርቷል (ON)" if enabled else "ጠፍቷል (OFF)"
    source_desc = (
        "የተዘጋጀው /setwelcome ይላካል"
        if s["has_custom_welcome"]
        else "የቦቱ ራሱ Welcome ይላካል"
    )
    extra_note = (
        f"\n📌 አዲስ ወይም ተመላሽ ሰው join ሲል፡ <b>{esc(source_desc)}</b>።"
        if enabled
        else "\n📌 ሰው ቢገባም ሰላምታ አይላክም።"
    )
    await update.message.reply_text(
        f"🥀 Welcome {status_emoji} <b>{status_label}</b> ሆኗል።{extra_note}",
        parse_mode="HTML",
    )


async def goodbye_toggle_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    if update.effective_chat.type == "private":
        await update.message.reply_text("ℹ️ ይህ ትዕዛዝ በግሩፕ ውስጥ ብቻ ይሰራል።")
        return
    if not await is_user_admin(update, context):
        return
    s = get_chat_settings(update.effective_chat.id)
    if not context.args or context.args[0].lower() not in ("on", "off", "yes", "no"):
        state = "🟢 በርቷል (ON)" if s["goodbye_enabled"] else "🔴 ጠፍቷል (OFF)"
        await update.message.reply_text(
            f"🥀 Goodbye ሁኔታ፡ <b>{state}</b>\nለማብራት /goodbye on፣ ለማጥፋት /goodbye off ይላኩ።",
            parse_mode="HTML",
        )
        return
    enabled = context.args[0].lower() in ("on", "yes")
    update_single_setting(update.effective_chat.id, "goodbye_enabled", enabled)
    badge = "🟢 በርቷል (ON)" if enabled else "🔴 ጠፍቷል (OFF)"
    await update.message.reply_text(
        f"🥀 Goodbye <b>{badge}</b> ሆኗል።",
        parse_mode="HTML",
    )


async def setrules_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    if update.effective_chat.type == "private":
        await update.message.reply_text("ℹ️ ይህ ትዕዛዝ (/setrules) በግሩፕ ውስጥ ብቻ ይሰራል።")
        return

    if not await is_user_admin(update, context):
        return

    new_rules = extract_command_text(update.message.text)
    s = get_chat_settings(update.effective_chat.id)
    if not new_rules:
        await update.message.reply_text(
            "📜 <b>የግሩፕ ደንቦች ማዘጋጃ (/setrules)</b>\n"
            "አጠቃቀም፡ /setrules &lt;የደንቦች ዝርዝር&gt;\n\n"
            f"📄 <b>አሁን የተቀመጡት፡</b>\n{esc(s['rules_text'])}",
            parse_mode="HTML",
        )
        return

    update_single_setting(update.effective_chat.id, "rules_text", new_rules)
    await update.message.reply_text("✅ የግሩፑ ደንቦች ተቀይረዋል።")


async def rules_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    s = get_chat_settings(update.effective_chat.id)
    await update.message.reply_text(s["rules_text"], parse_mode="HTML")


async def welcome_new_member(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.message.new_chat_members or not update.effective_chat:
        return
    chat_id = update.effective_chat.id
    chat_title = update.effective_chat.title or "ግሩፑ"
    adder = update.message.from_user

    for member in update.message.new_chat_members:
        if member.id == context.bot.id:
            await handle_bot_added_to_group_once(
                context=context,
                chat_id=chat_id,
                chat_title=chat_title,
                adder_user=adder,
            )
        else:
            await send_welcome_for_member(
                context=context,
                chat_id=chat_id,
                chat_title=chat_title,
                member=member,
                reply_to_message_id=update.message.message_id,
            )


async def chat_member_join_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    cmu = update.chat_member
    if not cmu or not cmu.chat:
        return
    chat_id = cmu.chat.id
    chat_title = cmu.chat.title or "ግሩፑ"

    if _is_bot_added_to_group(cmu, context.bot.id):
        await handle_bot_added_to_group_once(
            context=context,
            chat_id=chat_id,
            chat_title=chat_title,
            adder_user=cmu.from_user,
        )
        return

    if _is_joining_member(cmu):
        await send_welcome_for_member(
            context=context,
            chat_id=chat_id,
            chat_title=chat_title,
            member=cmu.new_chat_member.user,
        )


async def goodbye_left_member(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.message.left_chat_member or not update.effective_chat:
        return
    member = update.message.left_chat_member
    if member.is_bot:
        return
    remember_user(member)
    s = get_chat_settings(update.effective_chat.id)
    if not s["goodbye_enabled"]:
        return

    template = get_active_goodbye_template(s)
    chat_title = update.effective_chat.title or "ግሩፑ"
    text = format_member_message(template, member, chat_title)
    try:
        await update.message.reply_text(text, parse_mode="HTML")
    except Exception:
        await update.message.reply_text(re.sub(r"<[^>]+>", "", text))


async def filter_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    if not await is_user_admin(update, context):
        return
    raw_args = extract_command_text(update.message.text)
    parsed = parse_filter_args(raw_args)
    if not parsed:
        await update.message.reply_text(
            "💬 <b>Filter ማስቀመጫ (/filter)</b>\n"
            "አጠቃቀም፡ /filter &lt;trigger&gt; &lt;reply&gt;\n"
            "ምሳሌ፡ /filter ሰላም ሰላም እንዴት ነዎት?",
            parse_mode="HTML",
        )
        return
    trigger, reply = parsed
    set_chat_filter(update.effective_chat.id, trigger, reply)
    await update.message.reply_text(
        f"✅ Filter ተቀምጧል፡ <code>{esc(trigger.lower())}</code> → {esc(reply)}",
        parse_mode="HTML",
    )


async def filters_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    items = get_chat_filters(update.effective_chat.id)
    if not items:
        await update.message.reply_text("💬 በዚህ ግሩፕ ውስጥ ምንም Filter አልተቀመጠም።")
        return
    lines = [f"• <code>{esc(trig)}</code> → {esc(rep)}" for trig, rep in items]
    await update.message.reply_text(
        "💬 <b>የግሩፑ Filters ዝርዝር፡</b>\n" + "\n".join(lines),
        parse_mode="HTML",
    )


async def stop_filter_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    if not await is_user_admin(update, context):
        return
    raw_trigger = extract_command_text(update.message.text)
    if not raw_trigger:
        await update.message.reply_text("🛑 አጠቃቀም፡ /stop &lt;trigger&gt;", parse_mode="HTML")
        return
    try:
        tokens = shlex.split(raw_trigger)
        trigger = tokens[0] if tokens else raw_trigger
    except ValueError:
        trigger = raw_trigger
    if delete_chat_filter(update.effective_chat.id, trigger):
        await update.message.reply_text(
            f"🛑 Filter <code>{esc(trigger.lower())}</code> ተሰርዟል።",
            parse_mode="HTML",
        )
    else:
        await update.message.reply_text("⚠️ Filter አልተገኘም።")


async def stopall_filters_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    if not await is_user_admin(update, context):
        return
    removed = clear_all_chat_filters(update.effective_chat.id)
    await update.message.reply_text(f"🧹 <b>{removed}</b> Filters ተሰርዘዋል።", parse_mode="HTML")


async def antilink_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    if not await is_user_admin(update, context):
        return
    s = get_chat_settings(update.effective_chat.id)
    if not context.args or context.args[0].lower() not in ("on", "off"):
        state = "በርቷል (ON)" if s["antilink"] else "ጠፍቷል (OFF)"
        await update.message.reply_text(
            f"🔗 Anti-Link፡ <b>{state}</b>\n/antilink on ወይም /antilink off ይጠቀሙ።",
            parse_mode="HTML",
        )
        return
    enabled = context.args[0].lower() == "on"
    update_single_setting(update.effective_chat.id, "antilink", enabled)
    await update.message.reply_text(
        f"🔗 Anti-Link <b>{'በርቷል (ON)' if enabled else 'ጠፍቷል (OFF)'}</b> ሆኗል።",
        parse_mode="HTML",
    )


async def setflood_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    if not await is_user_admin(update, context):
        return
    s = get_chat_settings(update.effective_chat.id)
    if not context.args:
        await update.message.reply_text(
            f"🌊 Anti-Flood ገደብ፡ <b>{s['flood_limit']}</b> መልእክት በ <b>{FLOOD_WINDOW_SECONDS} ሰከንድ</b>\n"
            "ምሳሌ፡ /setflood 5 (0 = ማጥፋት)",
            parse_mode="HTML",
        )
        return
    try:
        limit = max(0, int(context.args[0]))
        update_single_setting(update.effective_chat.id, "flood_limit", limit)
        await update.message.reply_text(
            "🌊 Anti-Flood ጠፍቷል።" if limit == 0 else f"🌊 Anti-Flood ወደ <b>{limit}</b> ተቀይሯል።",
            parse_mode="HTML",
        )
    except ValueError:
        await update.message.reply_text("⚠️ ቁጥር ያስገቡ። ምሳሌ፡ /setflood 5")


async def addword_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    if not await is_user_admin(update, context):
        return
    word = extract_command_text(update.message.text)
    if not word:
        await update.message.reply_text("🚫 አጠቃቀም፡ /addword &lt;ቃል&gt;", parse_mode="HTML")
        return
    add_bad_word(update.effective_chat.id, word)
    await update.message.reply_text(f"🚫 <code>{esc(word.lower())}</code> ተጨምሯል።", parse_mode="HTML")


async def delword_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    if not await is_user_admin(update, context):
        return
    word = extract_command_text(update.message.text)
    if not word:
        await update.message.reply_text("✅ አጠቃቀም፡ /delword &lt;ቃል&gt;", parse_mode="HTML")
        return
    if remove_bad_word(update.effective_chat.id, word):
        await update.message.reply_text(f"✅ <code>{esc(word.lower())}</code> ተወግዷል።", parse_mode="HTML")
    else:
        await update.message.reply_text("⚠️ ቃሉ አልተገኘም።")


async def words_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    words = get_bad_words(update.effective_chat.id)
    if not words:
        await update.message.reply_text("📝 ምንም የተከለከሉ ቃላት የሉም።")
        return
    await update.message.reply_text(
        "🚫 <b>የተከለከሉ ቃላት፡</b>\n" + "\n".join(f"• <code>{esc(w)}</code>" for w in words),
        parse_mode="HTML",
    )


async def info_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    target = (
        update.message.reply_to_message.from_user
        if update.message.reply_to_message and update.message.reply_to_message.from_user
        else update.effective_user
    )
    if not target:
        return
    remember_user(target)
    warns = get_user_warnings(update.effective_chat.id, target.id)
    username = f"@{target.username}" if target.username else "የለውም"
    await update.message.reply_text(
        f"👤 <b>የተጠቃሚ መረጃ፡</b>\n"
        f"• ስም፡ {esc(target.first_name)}\n"
        f"• Username፡ {esc(username)}\n"
        f"• User ID፡ <code>{target.id}</code>\n"
        f"• ማስጠንቀቂያዎች፡ <b>{warns}/{MAX_WARNINGS}</b>",
        parse_mode="HTML",
    )


async def admins_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    if update.effective_chat.type == "private":
        await update.message.reply_text("⚠️ ይህ ትዕዛዝ በግሩፕ ውስጥ ብቻ ይሰራል።")
        return
    admins = await context.bot.get_chat_administrators(update.effective_chat.id)
    lines = []
    for admin in admins:
        u = admin.user
        remember_user(u)
        role = "👑 Owner" if admin.status == "creator" else "🛡️ Admin"
        handle = f" (@{u.username})" if u.username else ""
        lines.append(f"{role}: {esc(u.first_name)}{esc(handle)}")
    await update.message.reply_text(
        f"📋 <b>የ {esc(update.effective_chat.title)} አስተዳዳሪዎች፡</b>\n" + "\n".join(lines),
        parse_mode="HTML",
    )


async def notify_admins_about_reply(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    if update.effective_chat.type == "private":
        await update.message.reply_text("⚠️ ይህ ትዕዛዝ በግሩፕ ውስጥ ብቻ ይሰራል።")
        return
    if not update.message.reply_to_message:
        await update.message.reply_text(
            "🚨 በመልእክት ላይ <b>Reply</b> በማድረግ /report ወይም @admin ይላኩ።",
            parse_mode="HTML",
        )
        return
    admins = await context.bot.get_chat_administrators(update.effective_chat.id)
    mentions = [
        f'<a href="tg://user?id={a.user.id}">{esc(a.user.first_name)}</a>'
        for a in admins
        if not a.user.is_bot
    ]
    reporter = esc(update.effective_user.first_name if update.effective_user else "አባል")
    reported_user = update.message.reply_to_message.from_user
    if reported_user:
        remember_user(reported_user)
    reported_name = esc(reported_user.first_name if reported_user else "ተጠቃሚ")
    await update.message.reply_to_message.reply_text(
        f"🚨 <b>ጥቆማ</b>\n• ጠቋሚ፡ {reporter}\n• የተጠቆመው፡ {reported_name}\n• ለ፡ {' '.join(mentions)}",
        parse_mode="HTML",
    )


async def report_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await notify_admins_about_reply(update, context)


async def ban_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    if not await is_user_admin(update, context):
        return
    if not update.message.reply_to_message or not update.message.reply_to_message.from_user:
        await update.message.reply_text("🚫 በመልእክት ላይ <b>Reply</b> በማድረግ /ban ይላኩ።", parse_mode="HTML")
        return
    target_user = update.message.reply_to_message.from_user
    remember_user(target_user)
    try:
        await context.bot.ban_chat_member(update.effective_chat.id, target_user.id)
        await update.message.reply_text(f"🚫 {esc(target_user.first_name)} ታግዷል።", parse_mode="HTML")
    except Exception as e:
        await update.message.reply_text(f"❌ ስህተት፡ {esc(e)}")


async def tban_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    if not await is_user_admin(update, context):
        return
    if not update.message.reply_to_message or not update.message.reply_to_message.from_user or not context.args:
        await update.message.reply_text("⏳🚫 በመልእክት ላይ Reply በማድረግ /tban &lt;ደቂቃ&gt; ይላኩ።", parse_mode="HTML")
        return
    try:
        minutes = max(1, int(context.args[0]))
    except ValueError:
        await update.message.reply_text("⚠️ ደቂቃ ቁጥር መሆን አለበት።")
        return
    target_user = update.message.reply_to_message.from_user
    remember_user(target_user)
    until_date = datetime.now(timezone.utc) + timedelta(minutes=minutes)
    try:
        await context.bot.ban_chat_member(
            chat_id=update.effective_chat.id, user_id=target_user.id, until_date=until_date
        )
        await update.message.reply_text(
            f"⏳🚫 {esc(target_user.first_name)} ለ <b>{minutes} ደቂቃ</b> ታግዷል።",
            parse_mode="HTML",
        )
    except Exception as e:
        await update.message.reply_text(f"❌ ስህተት፡ {esc(e)}")


async def kick_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    if not await is_user_admin(update, context):
        return
    if not update.message.reply_to_message or not update.message.reply_to_message.from_user:
        await update.message.reply_text("👢 በመልእክት ላይ <b>Reply</b> በማድረግ /kick ይላኩ።", parse_mode="HTML")
        return
    target_user = update.message.reply_to_message.from_user
    remember_user(target_user)
    try:
        await context.bot.ban_chat_member(update.effective_chat.id, target_user.id)
        await context.bot.unban_chat_member(update.effective_chat.id, target_user.id)
        await update.message.reply_text(f"👢 {esc(target_user.first_name)} ወጥቷል።", parse_mode="HTML")
    except Exception as e:
        await update.message.reply_text(f"❌ ስህተት፡ {esc(e)}")


async def unban_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    if not await is_user_admin(update, context):
        return

    user_id: int | None = None
    target_label: str = ""

    if context.args:
        arg = context.args[0].strip()
        if arg.startswith("@"):
            target_label = arg
            user_id = lookup_user_id_by_username(arg)
            if user_id is None:
                try:
                    chat_obj = await context.bot.get_chat(arg)
                    user_id = chat_obj.id
                    remember_user(chat_obj)
                except Exception:
                    user_id = None
            if user_id is None:
                await update.message.reply_text(
                    f"⚠️ <code>{esc(arg)}</code> በቦቱ ዳታቤዝ ውስጥ አልተገኘም። በመልእክት ላይ <b>Reply</b> በማድረግ /unban ይላኩ።",
                    parse_mode="HTML",
                )
                return
        else:
            try:
                user_id = int(arg)
                target_label = str(user_id)
            except ValueError:
                user_id = lookup_user_id_by_username(arg)
                target_label = f"@{arg.lstrip('@')}"
                if user_id is None:
                    try:
                        chat_obj = await context.bot.get_chat(f"@{arg.lstrip('@')}")
                        user_id = chat_obj.id
                        remember_user(chat_obj)
                    except Exception:
                        user_id = None
                if user_id is None:
                    await update.message.reply_text(
                        "⚠️ እባክዎን @username ወይም በመልእክት ላይ <b>Reply</b> በማድረግ /unban ይላኩ።",
                        parse_mode="HTML",
                    )
                    return
    elif update.message.reply_to_message and update.message.reply_to_message.from_user:
        replied_user = update.message.reply_to_message.from_user
        remember_user(replied_user)
        user_id = replied_user.id
        target_label = f"@{replied_user.username}" if replied_user.username else replied_user.first_name

    if user_id is None:
        await update.message.reply_text(
            "✅ አጠቃቀም፡ /unban @username ወይም በመልእክት ላይ Reply በማድረግ /unban ይላኩ።",
            parse_mode="HTML",
        )
        return

    try:
        await context.bot.unban_chat_member(update.effective_chat.id, user_id)
        set_user_warnings(update.effective_chat.id, user_id, 0)
        await update.message.reply_text(
            f"✅ የ <b>{esc(target_label)}</b> እገዳ ተነስቷል። እንደገና ወደ ግሩፑ መግባት ይችላል።",
            parse_mode="HTML",
        )
    except Exception as e:
        await update.message.reply_text(f"❌ ስህተት፡ {esc(e)}")


async def warn_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    if not await is_user_admin(update, context):
        return
    if not update.message.reply_to_message or not update.message.reply_to_message.from_user:
        await update.message.reply_text("⚠️ በመልእክት ላይ <b>Reply</b> በማድረግ /warn [ምክንያት] ይላኩ።", parse_mode="HTML")
        return
    target_user = update.message.reply_to_message.from_user
    remember_user(target_user)
    count = get_user_warnings(update.effective_chat.id, target_user.id) + 1
    reason = " ".join(context.args).strip() if context.args else "የግሩፕ ደንብ መጣስ"
    if count >= MAX_WARNINGS:
        try:
            await context.bot.ban_chat_member(update.effective_chat.id, target_user.id)
            set_user_warnings(update.effective_chat.id, target_user.id, 0)
            await update.message.reply_text(
                f"🚫 {esc(target_user.first_name)} <b>{MAX_WARNINGS}/{MAX_WARNINGS}</b> ማስጠንቀቂያ ስለደረሰው ታግዷል።",
                parse_mode="HTML",
            )
        except Exception as e:
            await update.message.reply_text(f"❌ ስህተት፡ {esc(e)}")
    else:
        set_user_warnings(update.effective_chat.id, target_user.id, count)
        await update.message.reply_text(
            f"⚠️ {esc(target_user.first_name)} ማስጠንቀቂያ ተሰጥቶታል (<b>{count}/{MAX_WARNINGS}</b>)\nምክንያት፡ {esc(reason)}",
            parse_mode="HTML",
        )


async def unwarn_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    if not await is_user_admin(update, context):
        return
    if not update.message.reply_to_message or not update.message.reply_to_message.from_user:
        await update.message.reply_text("✅ በመልእክት ላይ <b>Reply</b> በማድረግ /unwarn ይላኩ።", parse_mode="HTML")
        return
    target_user = update.message.reply_to_message.from_user
    remember_user(target_user)
    set_user_warnings(update.effective_chat.id, target_user.id, 0)
    await update.message.reply_text(f"✅ የ {esc(target_user.first_name)} ማስጠንቀቂያ ተሰርዟል።", parse_mode="HTML")


async def mute_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    if not await is_user_admin(update, context):
        return
    if not update.message.reply_to_message or not update.message.reply_to_message.from_user:
        await update.message.reply_text("🔇 በመልእክት ላይ <b>Reply</b> በማድረግ /mute [ደቂቃ] ይላኩ።", parse_mode="HTML")
        return
    target_user = update.message.reply_to_message.from_user
    remember_user(target_user)
    minutes = 60
    if context.args:
        try:
            minutes = max(1, int(context.args[0]))
        except ValueError:
            await update.message.reply_text("⚠️ ደቂቃ ቁጥር መሆን አለበት።")
            return
    until_date = datetime.now(timezone.utc) + timedelta(minutes=minutes)
    try:
        await context.bot.restrict_chat_member(
            chat_id=update.effective_chat.id,
            user_id=target_user.id,
            permissions=ChatPermissions(can_send_messages=False),
            until_date=until_date,
        )
        await update.message.reply_text(
            f"🔇 {esc(target_user.first_name)} ለ <b>{minutes} ደቂቃ</b> ተገድቧል።",
            parse_mode="HTML",
        )
    except Exception as e:
        await update.message.reply_text(f"❌ ስህተት፡ {esc(e)}")


async def unmute_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    if not await is_user_admin(update, context):
        return
    if not update.message.reply_to_message or not update.message.reply_to_message.from_user:
        await update.message.reply_text("🔊 በመልእክት ላይ <b>Reply</b> በማድረግ /unmute ይላኩ።", parse_mode="HTML")
        return
    target_user = update.message.reply_to_message.from_user
    remember_user(target_user)
    permissions = ChatPermissions(
        can_send_messages=True,
        can_send_audios=True,
        can_send_documents=True,
        can_send_photos=True,
        can_send_videos=True,
        can_send_video_notes=True,
        can_send_voice_notes=True,
        can_send_polls=True,
        can_send_other_messages=True,
        can_add_web_page_previews=True,
    )
    try:
        await context.bot.restrict_chat_member(
            chat_id=update.effective_chat.id, user_id=target_user.id, permissions=permissions
        )
        await update.message.reply_text(f"🔊 {esc(target_user.first_name)} እንደገና መጻፍ ይችላል።", parse_mode="HTML")
    except Exception as e:
        await update.message.reply_text(f"❌ ስህተት፡ {esc(e)}")


async def lock_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    if not await is_user_admin(update, context):
        return
    try:
        await context.bot.set_chat_permissions(
            chat_id=update.effective_chat.id,
            permissions=ChatPermissions(can_send_messages=False),
        )
        await update.message.reply_text("🔒 ግሩፑ ተቆልፏል።")
    except Exception as e:
        await update.message.reply_text(f"❌ ስህተት፡ {esc(e)}")


async def unlock_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    if not await is_user_admin(update, context):
        return
    permissions = ChatPermissions(
        can_send_messages=True,
        can_send_audios=True,
        can_send_documents=True,
        can_send_photos=True,
        can_send_videos=True,
        can_send_video_notes=True,
        can_send_voice_notes=True,
        can_send_polls=True,
        can_send_other_messages=True,
        can_add_web_page_previews=True,
    )
    try:
        await context.bot.set_chat_permissions(
            chat_id=update.effective_chat.id, permissions=permissions
        )
        await update.message.reply_text("🔓 ግሩፑ ተከፍቷል።")
    except Exception as e:
        await update.message.reply_text(f"❌ ስህተት፡ {esc(e)}")


async def slowmode_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    if not await is_user_admin(update, context):
        return
    if not context.args:
        await update.message.reply_text("🐢 አጠቃቀም፡ /slowmode &lt;ሰከንድ|off&gt;", parse_mode="HTML")
        return
    arg = context.args[0].lower()
    seconds = 0 if arg in ("off", "0") else max(0, int(arg))
    try:
        await context.bot.set_chat_slow_mode_delay(
            chat_id=update.effective_chat.id, slow_mode_delay=seconds
        )
        await update.message.reply_text(
            "⚡ Slow Mode ጠፍቷል።" if seconds == 0 else f"🐢 Slow Mode <b>{seconds} ሰከንድ</b> ሆኗል።",
            parse_mode="HTML",
        )
    except Exception as e:
        await update.message.reply_text(f"❌ ስህተት፡ {esc(e)}")


async def pin_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    if not await is_user_admin(update, context):
        return
    if not update.message.reply_to_message:
        await update.message.reply_text("📌 በመልእክት ላይ <b>Reply</b> በማድረግ /pin ይላኩ።", parse_mode="HTML")
        return
    try:
        await context.bot.pin_chat_message(
            chat_id=update.effective_chat.id,
            message_id=update.message.reply_to_message.message_id,
            disable_notification=True,
        )
        await update.message.reply_text("📌 መልእክቱ ተቀምጧል።")
    except Exception as e:
        await update.message.reply_text(f"❌ ስህተት፡ {esc(e)}")


async def unpin_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    if not await is_user_admin(update, context):
        return
    try:
        if update.message.reply_to_message:
            await context.bot.unpin_chat_message(
                chat_id=update.effective_chat.id,
                message_id=update.message.reply_to_message.message_id,
            )
        else:
            await context.bot.unpin_chat_message(chat_id=update.effective_chat.id)
        await update.message.reply_text("📍 የተቀመጠው መልእክት ተነስቷል።")
    except Exception as e:
        await update.message.reply_text(f"❌ ስህተት፡ {esc(e)}")


async def purge_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    if not await is_user_admin(update, context):
        return
    if not update.message.reply_to_message:
        await update.message.reply_text("🧹 በመልእክት ላይ <b>Reply</b> በማድረግ /purge ይላኩ።", parse_mode="HTML")
        return
    start_id = update.message.reply_to_message.message_id
    end_id = update.message.message_id
    deleted = 0
    for msg_id in range(start_id, end_id + 1):
        try:
            await context.bot.delete_message(chat_id=update.effective_chat.id, message_id=msg_id)
            deleted += 1
        except Exception:
            pass
    status_msg = await context.bot.send_message(
        chat_id=update.effective_chat.id, text=f"🧹 <b>{deleted}</b> መልእክቶች ተሰርዘዋል።", parse_mode="HTML"
    )
    await asyncio.sleep(3)
    try:
        await context.bot.delete_message(
            chat_id=update.effective_chat.id, message_id=status_msg.message_id
        )
    except Exception:
        pass


async def _issue_instant_warning_and_delete(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    notice_text: str,
) -> None:
    msg = update.message
    chat = update.effective_chat
    user = update.effective_user
    if not msg or not chat:
        return
    try:
        await msg.delete()
    except Exception as e:
        logging.warning(f"Failed to delete message: {e}")

    if not user:
        await context.bot.send_message(chat_id=chat.id, text=notice_text, parse_mode="HTML")
        return

    count = get_user_warnings(chat.id, user.id) + 1
    if count >= MAX_WARNINGS:
        try:
            await context.bot.ban_chat_member(chat.id, user.id)
            set_user_warnings(chat.id, user.id, 0)
            await context.bot.send_message(
                chat_id=chat.id,
                text=f"🚫 {esc(user.first_name)} <b>{MAX_WARNINGS}/{MAX_WARNINGS}</b> ማስጠንቀቂያ ስለደረሰው ከግሩፑ ታግዷል።",
                parse_mode="HTML",
            )
        except Exception as e:
            logging.warning(f"Failed to ban user on max warnings: {e}")
    else:
        set_user_warnings(chat.id, user.id, count)
        await context.bot.send_message(
            chat_id=chat.id,
            text=f"{notice_text}\n⚠️ ማስጠንቀቂያ (<b>{count}/{MAX_WARNINGS}</b>)",
            parse_mode="HTML",
        )


async def message_guard_filter(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    if update.effective_user:
        remember_user(update.effective_user)

    text = update.message.text or update.message.caption or ""

    if update.effective_chat.type == "private":
        pending_item = context.user_data.get("awaiting_payment_ss")
        if pending_item:
            if update.message.photo or update.message.document:
                context.user_data["awaiting_payment_ss"] = None
                context.user_data["awaiting_delivery_target"] = pending_item
                if _needs_team_instead_of_username(pending_item):
                    ask_target = (
                        "✅ ብሩ ገብቷል።\n\n"
                        "የ <b>Team</b> ስም/መረጃዎን ይስጡ።"
                    )
                else:
                    ask_target = (
                        "✅ ብሩ ገብቷል።\n\n"
                        "የ <b>Username</b>ዎን ይስጡ።"
                    )
                await update.message.reply_text(ask_target, parse_mode="HTML")
            else:
                await update.message.reply_text(
                    "❌ የተሳሳተ ነው — ብሩ አልገባም። የ <b>Screenshot</b> ፎቶ ይላኩና ደግመው ይሞክሩ።",
                    parse_mode="HTML",
                )
            return

        delivery_item = context.user_data.get("awaiting_delivery_target")
        if delivery_item and text and not text.startswith("/"):
            context.user_data["awaiting_delivery_target"] = None
            target_label = "Team" if _needs_team_instead_of_username(delivery_item) else "Username"
            await update.message.reply_text(
                f"✅ {target_label} ተቀብለናል። ወደ <b>{esc(ADMIN_EXCHANGE_USERNAME)}</b> ተልኳል።",
                parse_mode="HTML",
            )
            try:
                sender = update.effective_user
                sender_info = (
                    f"@{sender.username}"
                    if sender and sender.username
                    else f"{sender.first_name if sender else 'User'} ({sender.id if sender else ''})"
                )
                await context.bot.send_message(
                    chat_id=ADMIN_EXCHANGE_USERNAME,
                    text=(
                        f"💳 <b>Payment ({esc(delivery_item)})</b>\n"
                        f"• ከ፡ {esc(sender_info)}\n"
                        f"• {esc(target_label)}፡ <code>{esc(text.strip())}</code>"
                    ),
                    parse_mode="HTML",
                )
            except Exception as exc:
                logging.warning(f"Forward to {ADMIN_EXCHANGE_USERNAME} skipped/failed: {exc}")
            return
        return

    if text and re.search(r"(^|\s)@admin(s)?(\s|$)", text, re.IGNORECASE):
        await notify_admins_about_reply(update, context)
        return

    is_admin = await is_user_admin(update, context)
    s = get_chat_settings(update.effective_chat.id)
    bad_words = get_bad_words(update.effective_chat.id)
    has_photo_or_video = bool(update.message.photo or update.message.video)

    if not is_admin and update.effective_user:
        user_name_esc = esc(update.effective_user.first_name)
        flood_limit = s["flood_limit"]
        if flood_limit > 0:
            now = datetime.now(timezone.utc).timestamp()
            key = (update.effective_chat.id, update.effective_user.id)
            dq = flood_tracker[key]
            dq.append(now)
            while dq and now - dq[0] > FLOOD_WINDOW_SECONDS:
                dq.popleft()
            if len(dq) > flood_limit:
                dq.clear()
                try:
                    await update.message.delete()
                    until_date = datetime.now(timezone.utc) + timedelta(minutes=2)
                    await context.bot.restrict_chat_member(
                        chat_id=update.effective_chat.id,
                        user_id=update.effective_user.id,
                        permissions=ChatPermissions(can_send_messages=False),
                        until_date=until_date,
                    )
                    await context.bot.send_message(
                        chat_id=update.effective_chat.id,
                        text=f"🌊🔇 {user_name_esc} ለ <b>2 ደቂቃ</b> ተገድቧል።",
                        parse_mode="HTML",
                    )
                except Exception as e:
                    logging.warning(f"Flood action failed: {e}")
                return

        if s["block_media"] and has_photo_or_video:
            media_label = "Photo" if update.message.photo else "Video"
            await _issue_instant_warning_and_delete(
                update,
                context,
                f"🚫 <b>{user_name_esc}</b>፣ <b>{media_label}</b> መላክ የተከለከለ ስለሆነ ወዲያውኑ ተሰርዟል።",
            )
            return

        if text:
            lower_text = text.lower()
            if s["linkremove_enabled"]:
                if LINK_PATTERN.search(text):
                    await _issue_instant_warning_and_delete(
                        update,
                        context,
                        f"🔗🚫 <b>{user_name_esc}</b>፣ <b>Link</b> መላክ በዚህ ግሩፕ ውስጥ አይቻልም! (መልእክቱ ወዲያውኑ ተሰርዟል።)",
                    )
                    return

                matched_bilgina_lonko = BILGINA_LONKO_PATTERN.search(text)
                if matched_bilgina_lonko:
                    matched_term = esc(matched_bilgina_lonko.group(0))
                    await _issue_instant_warning_and_delete(
                        update,
                        context,
                        f"🚫 <b>{user_name_esc}</b>፣ <b>ብልግና / Lonko</b> (<code>{matched_term}</code>) መጻፍ የተከለከለ ስለሆነ ወዲያውኑ ተሰርዟል።",
                    )
                    return

                for word in bad_words:
                    if word in lower_text:
                        await _issue_instant_warning_and_delete(
                            update,
                            context,
                            f"🚫 <b>{user_name_esc}</b>፣ የተከለከለ ቃል (<code>{esc(word)}</code>) ስለተጠቀሙ ወዲያውኑ ተሰርዟል።",
                        )
                        return

            if LINK_PATTERN.search(text) and s["antilink"]:
                try:
                    await update.message.delete()
                except Exception as e:
                    logging.warning(f"Failed to delete link message: {e}")
                await context.bot.send_message(
                    chat_id=update.effective_chat.id,
                    text=f"🔗🚫 {user_name_esc}፣ <b>Link መላክ በዚህ ግሩፕ ውስጥ አይቻልም!</b> (መልእክቱ ተሰርዟል።)",
                    parse_mode="HTML",
                )
                return

            for word in bad_words:
                if word in lower_text:
                    await _issue_instant_warning_and_delete(
                        update,
                        context,
                        f"🚫 <b>{user_name_esc}</b>፣ የተከለከለ ቃል (<code>{esc(word)}</code>) ስለተጠቀሙ ወዲያውኑ ተሰርዟል።",
                    )
                    return

    if text:
        lower_text = text.lower()
        for trigger_word, reply_text in get_chat_filters(update.effective_chat.id):
            if trigger_word in lower_text:
                await update.message.reply_text(reply_text)
                return

        bot_username_lower = (context.bot.username or "").lower()
        replied_to_bot = bool(
            update.message.reply_to_message
            and update.message.reply_to_message.from_user
            and update.message.reply_to_message.from_user.id == context.bot.id
        )
        mentioned_bot = bool(bot_username_lower and f"@{bot_username_lower}" in lower_text)
        looks_like_question = (
            "?" in text
            or "？" in text
            or lower_text.startswith(("ai ", "ai,", "ai:"))
            or any(
                q_word in lower_text
                for q_word in (
                    "ምንድን",
                    "ማነው",
                    "ማናት",
                    "እንዴት",
                    "ለምን",
                    "ስንት",
                    "የት",
                    "ንገረኝ",
                    "አስረዳኝ",
                    "what",
                    "who",
                    "how",
                    "why",
                    "when",
                    "where",
                    "explain",
                )
            )
        )
        if replied_to_bot or mentioned_bot or looks_like_question:
            sender_name = update.effective_user.first_name if update.effective_user else None
            ai_reply = await generate_group_ai_reply(text, sender_name=sender_name)
            await update.message.reply_text(ai_reply, parse_mode="HTML")


async def post_init(application) -> None:
    try:
        await application.bot.set_my_commands(
            [
                BotCommand("start", "ቦቱን ለመጀመር"),
                BotCommand("game", "የቦቱ መዝናኛ ጨዋታ"),
                BotCommand("help", "የእገዛ ዝርዝር"),
                BotCommand("rules", "የግሩፑ ደንቦች"),
            ]
        )
    except Exception as e:
        logging.warning(f"Failed to set bot commands: {e}")


def build_app():
    request = HTTPXRequest(
        connect_timeout=30.0,
        read_timeout=30.0,
        write_timeout=30.0,
        pool_timeout=30.0,
    )
    app = (
        ApplicationBuilder()
        .token(BOT_TOKEN)
        .request(request)
        .post_init(post_init)
        .build()
    )

    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("game", game_command))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(
        CallbackQueryHandler(
            help_callback_handler, pattern=r"^(help_|start_|game_|shop_|group_rules_view)"
        )
    )

    app.add_handler(CommandHandler("linkremove", linkremove_command))
    app.add_handler(CommandHandler("unlinkremove", unlinkremove_command))

    app.add_handler(CommandHandler("setwelcome", setwelcome_command))
    app.add_handler(CommandHandler("resetwelcome", resetwelcome_command))
    app.add_handler(CommandHandler("setgoodbye", setgoodbye_command))
    app.add_handler(CommandHandler("resetgoodbye", resetgoodbye_command))
    app.add_handler(CommandHandler("welcome", welcome_command))
    app.add_handler(CommandHandler("goodbye", goodbye_toggle_command))

    app.add_handler(CommandHandler("setrules", setrules_command))
    app.add_handler(CommandHandler("rules", rules_command))

    app.add_handler(CommandHandler("filter", filter_command))
    app.add_handler(CommandHandler("filters", filters_command))
    app.add_handler(CommandHandler("stop", stop_filter_command))
    app.add_handler(CommandHandler("stopall", stopall_filters_command))

    app.add_handler(CommandHandler("antilink", antilink_command))
    app.add_handler(CommandHandler("setflood", setflood_command))
    app.add_handler(CommandHandler("addword", addword_command))
    app.add_handler(CommandHandler("delword", delword_command))
    app.add_handler(CommandHandler("words", words_command))

    app.add_handler(CommandHandler("info", info_command))
    app.add_handler(CommandHandler("admins", admins_command))
    app.add_handler(CommandHandler("report", report_command))

    app.add_handler(CommandHandler("ban", ban_command))
    app.add_handler(CommandHandler("tban", tban_command))
    app.add_handler(CommandHandler("kick", kick_command))
    app.add_handler(CommandHandler("unban", unban_command))
    app.add_handler(CommandHandler("warn", warn_command))
    app.add_handler(CommandHandler("unwarn", unwarn_command))
    app.add_handler(CommandHandler("mute", mute_command))
    app.add_handler(CommandHandler("unmute", unmute_command))

    app.add_handler(CommandHandler("lock", lock_command))
    app.add_handler(CommandHandler("unlock", unlock_command))
    app.add_handler(CommandHandler("slowmode", slowmode_command))
    app.add_handler(CommandHandler("pin", pin_command))
    app.add_handler(CommandHandler("unpin", unpin_command))
    app.add_handler(CommandHandler("purge", purge_command))

    app.add_handler(ChatMemberHandler(chat_member_join_handler, ChatMemberHandler.CHAT_MEMBER))
    app.add_handler(ChatMemberHandler(chat_member_join_handler, ChatMemberHandler.MY_CHAT_MEMBER))
    app.add_handler(
        MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, welcome_new_member)
    )
    app.add_handler(
        MessageHandler(filters.StatusUpdate.LEFT_CHAT_MEMBER, goodbye_left_member)
    )
    app.add_handler(
        MessageHandler(
            (filters.TEXT | filters.CAPTION | filters.PHOTO | filters.VIDEO | filters.Document.ALL)
            & ~filters.COMMAND,
            message_guard_filter,
        )
    )

    return app


def main() -> None:
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN is missing.")
    init_db()
    start_keep_alive_server()

    while True:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            app = build_app()
            logging.info("24/7 Group Bot is running...")
            app.run_polling(
                allowed_updates=Update.ALL_TYPES,
                drop_pending_updates=False,
            )
        except Conflict as exc:
            logging.warning(f"Another bot instance is polling ({exc}). Retrying in 10s...")
            time.sleep(10)
        except (TimedOut, NetworkError) as exc:
            logging.warning(f"Network/timeout error ({exc}). Retrying in 5s...")
            time.sleep(5)
        except Exception as exc:
            logging.error(f"Unexpected error ({exc}). Retrying in 5s...")
            time.sleep(5)
        finally:
            try:
                loop.close()
            except Exception:
                pass


if __name__ == "__main__":
    main()
