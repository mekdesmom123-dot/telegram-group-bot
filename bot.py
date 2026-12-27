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
    Update,
)
from telegram.error import Conflict, NetworkError, TimedOut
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

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
BOT_USERNAME = os.getenv("BOT_USERNAME", "ethiorosesupport_bot").strip().lstrip("@")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
PORT = int(os.getenv("PORT", "10000"))
DB_PATH = os.getenv("DB_PATH", "/tmp/group_bot.db")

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

DLS_DIAMOND_PACKAGES: dict[str, tuple[str, str]] = {
    "dls_dia_100": ("100 💎 (Bundle)", "320.00"),
    "dls_dia_250": ("250 💎 (Pile)", "800.00"),
    "dls_dia_525": ("525 💎 (Stack)", "1,600.00"),
    "dls_dia_1100": ("1,100 💎 (Locker)", "3,200.00"),
    "dls_dia_2850": ("2,850 💎 (Sack)", "8,000.00"),
    "dls_dia_6000": ("6,000 💎 (Vault)", "16,000.00"),
}

DLS_SEASON_PASS_PACKAGES: dict[str, tuple[str, str]] = {
    "dls_sp_std": ("Season Pass 🎟️ (20+ Prizes)", "640.00"),
    "dls_sp_prem": ("Premium Season Pass 🎟️ (+33% XP / +50% DP)", "1,920.00"),
}

EFOOTBALL_PACKAGES: dict[str, tuple[str, str]] = {
    "ef_set_suarez": ("Starter Set: Luis Suárez (50 🪙 + 99 CF)", "119.00"),
    "ef_set_casillas": ("Starter Set: Iker Casillas (100 🪙 + 100 GK)", "359.00"),
    "ef_coins_500": ("500 🪙 (477 Paid + 23 Free)", "689.00"),
    "ef_coins_1000": ("1,000 🪙 (937 Paid + 63 Free)", "1,349.00"),
    "ef_coins_2000": ("2,000 🪙 (1,842 Paid + 158 Free)", "2,649.00"),
    "ef_coins_3000": ("3,000 🪙 (2,666 Paid + 334 Free)", "3,849.00"),
    "ef_coins_5000": ("5,000 🪙 (4,281 Paid + 719 Free)", "6,149.00"),
    "ef_coins_10000": ("10,000 🪙 (8,078 Paid + 1,922 Free)", "11,499.00"),
    "ef_coins_15000": ("15,000 🪙 (11,955 Paid + 3,045 Free)", "16,999.00"),
}

ALL_TOPUP_PACKAGES: dict[str, tuple[str, str]] = {
    **DLS_DIAMOND_PACKAGES,
    **DLS_SEASON_PASS_PACKAGES,
    **EFOOTBALL_PACKAGES,
}

FOOTBALL_PLAYER_BANK: list[tuple[list[str], str, str, str, str]] = [
    (["Erling Haaland", "Vinícius Júnior", "Lamine Yamal", "Pedri"], "Erling Haaland", "🟢 ቀላል · 🇳🇴 ኖርዌይ · CF", "🟢 Easy · 🇳🇴 Norway · CF", "easy"),
    (["Cristiano Ronaldo", "Lionel Messi", "Luka Modrić", "Rodri"], "Cristiano Ronaldo", "🟢 ቀላል · 🇵🇹 ፖርቱጋል · #7", "🟢 Easy · 🇵🇹 Portugal · #7", "easy"),
    (["Lionel Messi", "Cristiano Ronaldo", "Kylian Mbappé", "Bukayo Saka"], "Lionel Messi", "🟢 ቀላል · 🇦🇷 አርጀንቲና · #10", "🟢 Easy · 🇦🇷 Argentina · #10", "easy"),
    (["Kylian Mbappé", "Erling Haaland", "Mohamed Salah", "Jude Bellingham"], "Kylian Mbappé", "🟢 ቀላል · 🇫🇷 ፈረንሳይ · FW", "🟢 Easy · 🇫🇷 France · FW", "easy"),
    (["Kevin De Bruyne", "Rodri", "Jude Bellingham", "Vinícius Júnior"], "Kevin De Bruyne", "🟡 መካከለኛ · 🇧🇪 ቤልጂየም · Playmaker AM", "🟡 Medium · 🇧🇪 Belgium · Playmaker AM", "medium"),
    (["Bukayo Saka", "Vinícius Júnior", "Rodri", "Mohamed Salah"], "Bukayo Saka", "🟡 መካከለኛ · 🏴󠁧󠁢󠁥󠁮󠁧󠁿 እንግሊዝ · Left-footed RWF", "🟡 Medium · 🏴󠁧󠁢󠁥󠁮󠁧󠁿 England · Left-footed RWF", "medium"),
    (["Jude Bellingham", "Federico Valverde", "Pedri", "Martin Ødegaard"], "Jude Bellingham", "🟡 መካከለኛ · 🏴󠁧󠁢󠁥󠁮󠁧󠁿 እንግሊዝ · Box-to-box Midfielder", "🟡 Medium · 🏴󠁧󠁢󠁥󠁮󠁧󠁿 England · Box-to-box Midfielder", "medium"),
    (["Rodri", "Casemiro", "Declan Rice", "Alexis Mac Allister"], "Rodri", "🟡 መካከለኛ · 🇪🇸 ስፔን · 2024 Ballon d'Or DMF", "🟡 Medium · 🇪🇸 Spain · 2024 Ballon d'Or DMF", "medium"),
    (["Ronaldinho", "Kaká", "Zinedine Zidane", "Andrés Iniesta"], "Ronaldinho", "🔴 ከባድ · 🇧🇷 ብራዚል · 2005 Ballon d'Or #10", "🔴 Hard · 🇧🇷 Brazil · 2005 Ballon d'Or #10", "hard"),
    (["Luka Modrić", "Toni Kroos", "Xavi Hernández", "Sergio Busquets"], "Luka Modrić", "🔴 ከባድ · 🇭🇷 ክሮኤሺያ · 2018 World Cup Golden Ball", "🔴 Hard · 🇭🇷 Croatia · 2018 World Cup Golden Ball", "hard"),
    (["Iker Casillas", "Gianluigi Buffon", "Manuel Neuer", "Petr Čech"], "Iker Casillas", "🔴 ከባድ · 🇪🇸 ስፔን · 2010 World Cup Captain GK", "🔴 Hard · 🇪🇸 Spain · 2010 World Cup Captain GK", "hard"),
    (["Virgil van Dijk", "Sergio Ramos", "Alessandro Nesta", "Rio Ferdinand"], "Sergio Ramos", "🔴 ከባድ · 🇪🇸 ስፔን · 2014 UCL Final 92:48 Header CB", "🔴 Hard · 🇪🇸 Spain · 2014 UCL Final 92:48 Header CB", "hard"),
]

BOT_START_MONO = time.monotonic()
DB_LOCK = threading.Lock()


def get_db_connection() -> sqlite3.Connection:
    parent = os.path.dirname(DB_PATH)
    if parent:
        os.makedirs(parent, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=30.0, check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    return conn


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


def _resolved_bot_username(bot_username: str | None) -> str:
    return (bot_username or BOT_USERNAME or "ethiorosesupport_bot").strip().lstrip("@")


def build_share_bot_invite_message(bot_username: str | None = None) -> str:
    uname = _resolved_bot_username(bot_username)
    return (
        "✨ ⚡ ፈጣንና አስተማማኝ አገልግሎት! ⚡ ✨\n\n"
        "💎 DLS Diamond &amp; Season Pass 🎟️\n"
        "🪙 eFootball Coins &amp; Starter Sets\n"
        f"🔄 Account Exchange በታማኝ Admin ({ADMIN_EXCHANGE_USERNAME})\n"
        "📲 በ Telebirr ፈጣን ክፍያ\n\n"
        f"👉 አሁኑኑ ይግቡና START ይበሉ፡\nhttps://t.me/{uname}?start=invite"
    )


def _call_gemini_sync(prompt_text: str, sender_name: str | None = None) -> str:
    cleaned = re.sub(r"@\w+", "", prompt_text).strip()
    if not cleaned:
        return "⚡✨ አቤት? ምን ልርዳዎት?"

    api_key = (GEMINI_API_KEY or "").strip()
    if not api_key or api_key == "YOUR_GEMINI_API_KEY":
        return f"⚡✨ ሰላም {esc(sender_name or 'ጓደኛ')}!"

    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-2.5-flash:generateContent?key={api_key}"
    )
    system_instruction = (
        "You are a helpful, friendly Telegram group AI assistant. "
        "Reply clearly and concisely in the same language the user writes in."
    )
    payload = {
        "systemInstruction": {"parts": [{"text": system_instruction}]},
        "contents": [
            {
                "role": "user",
                "parts": [{"text": f"User ({sender_name or 'Member'}): {cleaned}"}],
            }
        ],
        "generationConfig": {"temperature": 0.7, "maxOutputTokens": 450},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            candidates = data.get("candidates") or []
            if candidates:
                parts = candidates[0].get("content", {}).get("parts") or []
                reply_text = "".join(p.get("text", "") for p in parts).strip()
                if reply_text:
                    return f"⚡✨ {esc(reply_text)}"
    except Exception as exc:
        logging.warning(f"Gemini AI request failed: {exc}")

    return "⚡✨ አሁን AI መልስ ማምጣት አልቻለም።"


async def generate_group_ai_reply(prompt_text: str, sender_name: str | None = None) -> str:
    return await asyncio.to_thread(_call_gemini_sync, prompt_text, sender_name)


def _build_grade_specific_quiz_bank() -> list[tuple[str, int, str, list[str], int]]:
    raw_by_grade: dict[int, dict[str, list[tuple[str, list[str], str]]]] = {
        1: {
            "am": [
                ("ሒሳብ (1ኛ)፡ ከ 7 በኋላ የሚመጣው ቁጥር ማነው?", ["8", "6", "9", "5"], "8"),
                ("አካባቢ ሳይንስ (1ኛ)፡ ለመጠጥ የሚሆን ውሃ ምን መሆን አለበት?", ["ንጹህ", "ጭቃማ", "ጨው ያለበት", "ሙቅ"], "ንጹህ"),
                ("ሒሳብ (1ኛ)፡ 3 + 4 ስንት ነው?", ["7", "6", "8", "5"], "7"),
                ("አካባቢ ሳይንስ (1ኛ)፡ የቤት እንስሳ የትኛው ነው?", ["ላም", "አንበሳ", "ነብር", "አዞ"], "ላም"),
                ("ሒሳብ (1ኛ)፡ 9 - 5 ስንት ነው?", ["4", "3", "5", "6"], "4"),
                ("እንግሊዝኛ (1ኛ)፡ 'Cat' ማለት በአማርኛ ምንድን ነው?", ["ድመት", "ውሻ", "ወፍ", "ዓሳ"], "ድመት"),
                ("ሳይንስ (1ኛ)፡ በቀን ሰማይ ላይ ብርሃን የሚሰጠን ማነው?", ["ፀሐይ", "ጨረቃ", "ኮከብ", "ደመና"], "ፀሐይ"),
                ("ሒሳብ (1ኛ)፡ ከ 10 በፊት ያለው ቁጥር ማነው?", ["9", "11", "8", "7"], "9"),
                ("ሳይንስ (1ኛ)፡ ለማየት የምንጠቀመው የአካል ክፍል የትኛው ነው?", ["ዓይን", "ጆሮ", "አፍንጫ", "ምላስ"], "ዓይን"),
                ("እንግሊዝኛ (1ኛ)፡ ከ 'A' ቀጥሎ የሚመጣው ፊደል ማነው?", ["B", "C", "D", "E"], "B"),
            ],
            "en": [
                ("Math (Grade 1): Which number comes right after 7?", ["8", "6", "9", "5"], "8"),
                ("Science (Grade 1): Which one is a domestic animal?", ["Cow", "Lion", "Eagle", "Crocodile"], "Cow"),
                ("Math (Grade 1): What is 3 + 4?", ["7", "6", "8", "5"], "7"),
                ("English (Grade 1): Which letter comes right after 'B'?", ["C", "A", "D", "E"], "C"),
                ("Science (Grade 1): Which organ do we use to see?", ["Eyes", "Ears", "Nose", "Tongue"], "Eyes"),
                ("Math (Grade 1): What is 9 - 5?", ["4", "3", "5", "6"], "4"),
                ("Science (Grade 1): What gives us light during the day?", ["Sun", "Moon", "Star", "Cloud"], "Sun"),
                ("English (Grade 1): What is the opposite of 'Big'?", ["Small", "Tall", "Fast", "Hot"], "Small"),
                ("Math (Grade 1): Which number is smaller: 12 or 8?", ["8", "12", "Both", "Neither"], "8"),
                ("Science (Grade 1): What do we use to hear sounds?", ["Ears", "Eyes", "Hands", "Feet"], "Ears"),
            ],
        },
        2: {
            "am": [
                ("ሒሳብ (2ኛ)፡ 15 - 6 ስንት ነው?", ["9", "8", "10", "7"], "9"),
                ("ሳይንስ (2ኛ)፡ እጽዋት ለማደግ ምን ያስፈልጋቸዋል?", ["ብርሃንና ውሃ", "ድንጋይ", "ፕላስቲክ", "አሸዋ"], "ብርሃንና ውሃ"),
                ("ሒሳብ (2ኛ)፡ 12 + 8 ስንት ነው?", ["20", "18", "22", "19"], "20"),
                ("እንግሊዝኛ (2ኛ)፡ የ 'Book' ብዙ ቁጥር (Plural) የትኛው ነው?", ["Books", "Bookes", "Book", "Boks"], "Books"),
                ("ሳይንስ (2ኛ)፡ የእጽዋት ውሃ የሚመጥ ክፍል የትኛው ነው?", ["ስር", "ቅጠል", "አበባ", "ፍሬ"], "ስር"),
                ("ሒሳብ (2ኛ)፡ 2 × 5 ስንት ነው?", ["10", "7", "12", "8"], "10"),
                ("አካባቢ ሳይንስ (2ኛ)፡ 1 ዓመት ስንት ወራት አሉት?", ["12", "10", "7", "24"], "12"),
                ("እንግሊዝኛ (2ኛ)፡ 'Apple' በየትኛው ፊደል ይጀምራል?", ["A", "B", "P", "E"], "A"),
                ("ሒሳብ (2ኛ)፡ 20 - 11 ስንት ነው?", ["9", "10", "8", "7"], "9"),
                ("ሳይንስ (2ኛ)፡ ለመተንፈስ የምንጠቀመው አካል የትኛው ነው?", ["ሳንባ", "ልብ", "ሆድ", "አጥንት"], "ሳንባ"),
            ],
            "en": [
                ("Math (Grade 2): What is 15 - 6?", ["9", "8", "10", "7"], "9"),
                ("Science (Grade 2): What do plants need to grow?", ["Sunlight and water", "Rocks", "Plastic", "Sand"], "Sunlight and water"),
                ("Math (Grade 2): What is 12 + 8?", ["20", "18", "22", "19"], "20"),
                ("English (Grade 2): What is the plural of 'Book'?", ["Books", "Bookes", "Bookies", "Book"], "Books"),
                ("Science (Grade 2): Which part of a plant absorbs water?", ["Roots", "Leaves", "Flowers", "Seeds"], "Roots"),
                ("Math (Grade 2): What is 2 × 5?", ["10", "7", "12", "8"], "10"),
                ("Social (Grade 2): How many months are in a year?", ["12", "10", "14", "7"], "12"),
                ("English (Grade 2): What is the opposite of 'Hot'?", ["Cold", "Warm", "Dry", "Wet"], "Cold"),
                ("Math (Grade 2): How many sides does a triangle have?", ["3", "4", "5", "6"], "3"),
                ("Science (Grade 2): Which animal lives in water?", ["Fish", "Dog", "Cat", "Horse"], "Fish"),
            ],
        },
        3: {
            "am": [
                ("ሒሳብ (3ኛ)፡ 6 × 4 ስንት ነው?", ["24", "20", "28", "18"], "24"),
                ("አካባቢ (3ኛ)፡ በአንድ ሳምንት ውስጥ ስንት ቀናት አሉ?", ["7", "5", "6", "8"], "7"),
                ("ሒሳብ (3ኛ)፡ 36 ÷ 6 ስንት ነው?", ["6", "5", "7", "8"], "6"),
                ("ሳይንስ (3ኛ)፡ በሰውነት ውስጥ አጥንት የሚሰጠን ጥቅም ምንድን ነው?", ["ድጋፍና ቅርጽ", "ምግብ ማብሰል", "መተንፈስ", "ማየት"], "ድጋፍና ቅርጽ"),
                ("እንግሊዝኛ (3ኛ)፡ የ 'Go' ያለፈ ጊዜ (Past tense) የትኛው ነው?", ["Went", "Goed", "Going", "Goes"], "Went"),
                ("ሒሳብ (3ኛ)፡ 100 + 250 ስንት ነው?", ["350", "250", "450", "300"], "350"),
                ("ጂኦግራፊ (3ኛ)፡ ፀሐይ የምትወጣበት አቅጣጫ የትኛው ነው?", ["ምሥራቅ", "ምዕራብ", "ሰሜን", "ደቡብ"], "ምሥራቅ"),
                ("ሳይንስ (3ኛ)፡ ውሃ ሲበርድ ምን ይሆናል?", ["በረዶ", "እንፋሎት", "አየር", "ጭስ"], "በረዶ"),
                ("ሒሳብ (3ኛ)፡ ካሬ (Square) ስንት ጎኖች አሉት?", ["4", "3", "5", "6"], "4"),
                ("እንግሊዝኛ (3ኛ)፡ 'Happy' የሚለው ቃል ተመሳሳይ (Synonym) ማነው?", ["Glad", "Sad", "Angry", "Tired"], "Glad"),
            ],
            "en": [
                ("Math (Grade 3): What is 6 × 4?", ["24", "20", "28", "18"], "24"),
                ("Social (Grade 3): How many days are in one week?", ["7", "5", "6", "8"], "7"),
                ("Math (Grade 3): What is 36 ÷ 6?", ["6", "5", "7", "8"], "6"),
                ("English (Grade 3): What is the past tense of 'Go'?", ["Went", "Goed", "Goes", "Going"], "Went"),
                ("Science (Grade 3): What does water turn into when it freezes?", ["Ice", "Steam", "Gas", "Smoke"], "Ice"),
                ("Geography (Grade 3): In which direction does the Sun rise?", ["East", "West", "North", "South"], "East"),
                ("Math (Grade 3): How many sides does a rectangle have?", ["4", "3", "5", "6"], "4"),
                ("Science (Grade 3): Which part of the plant makes food?", ["Leaves", "Roots", "Stem", "Seed"], "Leaves"),
                ("English (Grade 3): What is a synonym for 'Happy'?", ["Glad", "Sad", "Angry", "Slow"], "Glad"),
                ("Math (Grade 3): What is 100 + 250?", ["350", "300", "450", "250"], "350"),
            ],
        },
        4: {
            "am": [
                ("ሒሳብ (4ኛ)፡ የካሬ አንድ ጎን 5 ሴ.ሜ ቢሆን ዙሪያው ስንት ነው?", ["20 ሴ.ሜ", "25 ሴ.ሜ", "10 ሴ.ሜ", "15 ሴ.ሜ"], "20 ሴ.ሜ"),
                ("ሳይንስ (4ኛ)፡ የመሬት ዋና የውሃ ክፍል የትኛው ነው?", ["ውቅያኖስ", "ተራራ", "ሸለቆ", "በረሃ"], "ውቅያኖስ"),
                ("ሒሳብ (4ኛ)፡ 8 × 7 ስንት ነው?", ["56", "54", "48", "64"], "56"),
                ("ጂኦግራፊ (4ኛ)፡ የኢትዮጵያ ዋና ከተማ ማነው?", ["አዲስ አበባ", "ባህር ዳር", "ሐዋሳ", "መቀሌ"], "አዲስ አበባ"),
                ("ሳይንስ (4ኛ)፡ ጠጣር (Solid) ቁስ ምን ባህሪ አለው?", ["ቋሚ ቅርጽና መጠን", "ቅርጽ የለውም", "እንደ አየር ይበትናል", "ፈሳሽ ነው"], "ቋሚ ቅርጽና መጠን"),
                ("እንግሊዝኛ (4ኛ)፡ የ 'Child' ብዙ ቁጥር (Plural) የትኛው ነው?", ["Children", "Childs", "Childes", "Childrens"], "Children"),
                ("ሒሳብ (4ኛ)፡ 1/2 + 1/2 ስንት ነው?", ["1", "2", "1/4", "0"], "1"),
                ("ሳይንስ (4ኛ)፡ ምግብን ወደ ደም የሚቀይር የሰውነት ስርዓት የትኛው ነው?", ["የምግብ መፈጨት ስርዓት", "የመተንፈስ ስርዓት", "የነርቭ ስርዓት", "የአጥንት ስርዓት"], "የምግብ መፈጨት ስርዓት"),
                ("ሒሳብ (4ኛ)፡ 72 ÷ 8 ስንት ነው?", ["9", "8", "7", "6"], "9"),
                ("እንግሊዝኛ (4ኛ)፡ 'She ___ a doctor.' ትክክለኛው ቃል?", ["is", "are", "am", "be"], "is"),
            ],
            "en": [
                ("Math (Grade 4): Perimeter of a square with side 5 cm?", ["20 cm", "25 cm", "10 cm", "15 cm"], "20 cm"),
                ("Science (Grade 4): Which state of matter has a fixed shape?", ["Solid", "Gas", "Steam", "Smoke"], "Solid"),
                ("Math (Grade 4): What is 8 × 7?", ["56", "54", "48", "64"], "56"),
                ("Geography (Grade 4): What is the capital city of Ethiopia?", ["Addis Ababa", "Hawassa", "Adama", "Gondar"], "Addis Ababa"),
                ("English (Grade 4): What is the plural of 'Child'?", ["Children", "Childs", "Childes", "Childrens"], "Children"),
                ("Math (Grade 4): What is 72 ÷ 8?", ["9", "8", "7", "6"], "9"),
                ("Science (Grade 4): Which planet is closest to the Sun?", ["Mercury", "Earth", "Mars", "Venus"], "Mercury"),
                ("English (Grade 4): Choose the correct verb: 'She ___ a teacher.'", ["is", "are", "am", "were"], "is"),
                ("Math (Grade 4): What is 1/2 + 1/2?", ["1", "2", "1/4", "0"], "1"),
                ("Science (Grade 4): Which tool measures temperature?", ["Thermometer", "Ruler", "Scale", "Clock"], "Thermometer"),
            ],
        },
        5: {
            "am": [
                ("ሒሳብ (5ኛ)፡ 3/4 በመቶኛ (Percentage) ስንት ነው?", ["75%", "25%", "50%", "80%"], "75%"),
                ("ሳይንስ (5ኛ)፡ እጽዋት ምግብ የሚሰሩበት ሂደት ምን ይባላል?", ["ፎቶሲንተሲስ", "ትነት", "መሟሟት", "መርጋት"], "ፎቶሲንተሲስ"),
                ("ሒሳብ (5ኛ)፡ 12 × 12 ስንት ነው?", ["144", "124", "134", "154"], "144"),
                ("ጂኦግራፊ (5ኛ)፡ በዓለም ትልቁ አህጉር የትኛው ነው?", ["እስያ", "አፍሪካ", "አውሮፓ", "አውስትራሊያ"], "እስያ"),
                ("ሳይንስ (5ኛ)፡ የአየር ንብረትን የምንለካበት መሳሪያ ለሙቀት?", ["ቴርሞሜትር", "ባሮሜትር", "ኮምፓስ", "ሚዛን"], "ቴርሞሜትር"),
                ("እንግሊዝኛ (5ኛ)፡ 'Write' የሚለው ቃል Past Tense?", ["Wrote", "Writed", "Written", "Writes"], "Wrote"),
                ("ሒሳብ (5ኛ)፡ የ 24 እና 36 ትልቁ የጋራ አካፋይ (GCF)?", ["12", "6", "4", "8"], "12"),
                ("ታሪክ (5ኛ)፡ የአድዋ ጦርነት የተካሄደው በየትኛው ዓ.ም ነው?", ["1888 ዓ.ም", "1896 ዓ.ም", "1928 ዓ.ም", "1900 ዓ.ም"], "1888 ዓ.ም"),
                ("ሳይንስ (5ኛ)፡ በሰው አካል ውስጥ ብዙ ጊዜ የሚገኝ ፈሳሽ?", ["ውሃ", "ዘይት", "ወተት", "ጭማቂ"], "ውሃ"),
                ("ሒሳብ (5ኛ)፡ 0.5 በክፍልፋይ (Fraction) ሲጻፍ?", ["1/2", "1/4", "3/4", "1/5"], "1/2"),
            ],
            "en": [
                ("Math (Grade 5): What is 3/4 as a percentage?", ["75%", "25%", "50%", "80%"], "75%"),
                ("Science (Grade 5): How do green plants make food?", ["Photosynthesis", "Evaporation", "Condensation", "Rusting"], "Photosynthesis"),
                ("Math (Grade 5): What is 12 × 12?", ["144", "124", "134", "154"], "144"),
                ("Geography (Grade 5): Which is the largest continent?", ["Asia", "Africa", "Europe", "Australia"], "Asia"),
                ("English (Grade 5): What is the past tense of 'Write'?", ["Wrote", "Writed", "Writes", "Writing"], "Wrote"),
                ("Math (Grade 5): What is the GCF of 24 and 36?", ["12", "6", "4", "8"], "12"),
                ("Science (Grade 5): Which gas do humans breathe in to live?", ["Oxygen", "Carbon dioxide", "Nitrogen", "Helium"], "Oxygen"),
                ("Math (Grade 5): Write 0.5 as a fraction.", ["1/2", "1/4", "3/4", "1/5"], "1/2"),
                ("English (Grade 5): Which word is a noun?", ["Teacher", "Run", "Quickly", "Blue"], "Teacher"),
                ("Science (Grade 5): What force pulls objects toward Earth?", ["Gravity", "Magnetism", "Friction", "Electricity"], "Gravity"),
            ],
        },
        6: {
            "am": [
                ("ሒሳብ (6ኛ)፡ 2³ ስንት ነው?", ["8", "6", "9", "12"], "8"),
                ("ሳይንስ (6ኛ)፡ ደምን የሚረጭ የሰውነት አካል የትኛው ነው?", ["ልብ", "ሳንባ", "ጉበት", "ኩላሊት"], "ልብ"),
                ("ሒሳብ (6ኛ)፡ √81 ስንት ነው?", ["9", "8", "7", "6"], "9"),
                ("ጂኦግራፊ (6ኛ)፡ ኢትዮጵያ የምትገኘው በየትኛው አህጉር ነው?", ["አፍሪካ", "እስያ", "አውሮፓ", "አሜሪካ"], "አፍሪካ"),
                ("ሳይንስ (6ኛ)፡ ኤሌክትሪክ የማያስተላልፍ (Insulator) ቁስ?", ["ፕላስቲክ", "መዳብ", "ብረት", "አሉሚኒየም"], "ፕላስቲክ"),
                ("እንግሊዝኛ (6ኛ)፡ 'They ___ playing football now.'?", ["are", "is", "am", "was"], "are"),
                ("ሒሳብ (6ኛ)፡ 25% of 200 ስንት ነው?", ["50", "25", "75", "100"], "50"),
                ("ታሪክ (6ኛ)፡ የአክሱም ሐውልት የሚገኘው በየትኛው ከተማ ነው?", ["አክሱም", "ላሊበላ", "ጎንደር", "ሐረር"], "አክሱም"),
                ("ሳይንስ (6ኛ)፡ የመሬት የተፈጥሮ ሳተላይት ማናት?", ["ጨረቃ", "ፀሐይ", "ማርስ", "ቬኑስ"], "ጨረቃ"),
                ("ሒሳብ (6ኛ)፡ የሶስት ማዕዘን ውስጣዊ ማዕዘኖች ድምር ስንት ነው?", ["180°", "360°", "90°", "270°"], "180°"),
            ],
            "en": [
                ("Math (Grade 6): What is 2³ equal to?", ["8", "6", "9", "12"], "8"),
                ("Science (Grade 6): Which organ pumps blood in the body?", ["Heart", "Lungs", "Liver", "Kidney"], "Heart"),
                ("Math (Grade 6): What is the square root of 81?", ["9", "8", "7", "6"], "9"),
                ("Geography (Grade 6): In which continent is Ethiopia located?", ["Africa", "Asia", "Europe", "South America"], "Africa"),
                ("Science (Grade 6): Which material is an electrical insulator?", ["Plastic", "Copper", "Iron", "Aluminum"], "Plastic"),
                ("English (Grade 6): Choose: 'They ___ playing football now.'", ["are", "is", "am", "was"], "are"),
                ("Math (Grade 6): What is 25% of 200?", ["50", "25", "75", "100"], "50"),
                ("Science (Grade 6): What is Earth's natural satellite?", ["Moon", "Sun", "Mars", "Venus"], "Moon"),
                ("Math (Grade 6): Sum of angles inside a triangle?", ["180°", "360°", "90°", "270°"], "180°"),
                ("English (Grade 6): What is the antonym of 'Ancient'?", ["Modern", "Old", "Past", "Historic"], "Modern"),
            ],
        },
        7: {
            "am": [
                ("ሒሳብ (7ኛ)፡ 3x + 5 = 20 ቢሆን x ስንት ነው?", ["5", "15", "25", "3"], "5"),
                ("ኬሚስትሪ (7ኛ)፡ የውሃ ኬሚካላዊ ቀመር የትኛው ነው?", ["H₂O", "CO₂", "NaCl", "O₂"], "H₂O"),
                ("ፊዚክስ (7ኛ)፡ የኃይል (Force) መለኪያ አሃድ ማነው?", ["Newton (N)", "Joule (J)", "Watt (W)", "Meter (m)"], "Newton (N)"),
                ("ባዮሎጂ (7ኛ)፡ የህይወት መሰረታዊ አሃድ (Basic unit) ምንድን ነው?", ["ሴል (Cell)", "ቲሹ", "ኦርጋን", "ስርዓት"], "ሴል (Cell)"),
                ("ሒሳብ (7ኛ)፡ (-5) + 8 ስንት ነው?", ["3", "-3", "13", "-13"], "3"),
                ("እንግሊዝኛ (7ኛ)፡ 'If it rains, we ___ stay home.'?", ["will", "would", "did", "was"], "will"),
                ("ኬሚስትሪ (7ኛ)፡ የጨው (Sodium chloride) ቀመር?", ["NaCl", "HCl", "H₂O", "CO₂"], "NaCl"),
                ("ጂኦግራፊ (7ኛ)፡ የአባይ (Blue Nile) መነሻ ሐይቅ ማነው?", ["ጣና", "ዝዋይ", "አባያ", "ላንጋኖ"], "ጣና"),
                ("ሒሳብ (7ኛ)፡ የአራት ማዕዘን ስፋት (l=8, w=5)?", ["40", "13", "26", "35"], "40"),
                ("ባዮሎጂ (7ኛ)፡ በእጽዋት ቅጠል ውስጥ አረንጓዴ ቀለም የሚሰጠው?", ["ክሎሮፊል", "ሄሞግሎቢን", "ኢንሱሊን", "ቫይታሚን"], "ክሎሮፊል"),
            ],
            "en": [
                ("Algebra (Grade 7): If 3x + 5 = 20, find x.", ["5", "15", "25", "3"], "5"),
                ("Chemistry (Grade 7): Chemical formula of water?", ["H₂O", "CO₂", "NaCl", "O₂"], "H₂O"),
                ("Physics (Grade 7): SI unit of Force?", ["Newton (N)", "Joule (J)", "Watt (W)", "Meter (m)"], "Newton (N)"),
                ("Biology (Grade 7): Basic unit of life?", ["Cell", "Tissue", "Organ", "System"], "Cell"),
                ("Math (Grade 7): What is (-5) + 8?", ["3", "-3", "13", "-13"], "3"),
                ("English (Grade 7): 'If it rains, we ___ stay home.'", ["will", "would", "did", "was"], "will"),
                ("Chemistry (Grade 7): Chemical formula of table salt?", ["NaCl", "HCl", "CO₂", "H₂O"], "NaCl"),
                ("Geography (Grade 7): Source lake of the Blue Nile?", ["Lake Tana", "Lake Ziway", "Lake Abaya", "Lake Awasa"], "Lake Tana"),
                ("Math (Grade 7): Area of a rectangle with l=8, w=5?", ["40", "13", "26", "35"], "40"),
                ("Biology (Grade 7): Green pigment in plant leaves?", ["Chlorophyll", "Hemoglobin", "Melanin", "Insulin"], "Chlorophyll"),
            ],
        },
        8: {
            "am": [
                ("ሒሳብ (8ኛ)፡ r = 7 ሴ.ሜ የሆነ ክበብ ስፋት (π=22/7)?", ["154 ሴ.ሜ²", "44 ሴ.ሜ²", "49 ሴ.ሜ²", "22 ሴ.ሜ²"], "154 ሴ.ሜ²"),
                ("ባዮሎጂ (8ኛ)፡ የህዋስ (Cell) ኃይል ማመንጫ ክፍል?", ["ማይቶኮንድሪያ", "ራይቦዞም", "ቫኩዮል", "ሴል ዎል"], "ማይቶኮንድሪያ"),
                ("ፊዚክስ (8ኛ)፡ ስራ (Work) = Force × ___?", ["Distance", "Time", "Speed", "Mass"], "Distance"),
                ("ኬሚስትሪ (8ኛ)፡ የ pH ዋጋ 7 ምን ያሳያል?", ["ገለልተኛ (Neutral)", "አሲድ", "ቤዝ", "ጨው"], "ገለልተኛ (Neutral)"),
                ("ሒሳብ (8ኛ)፡ (x + 2)(x - 2) ሲዘረጋ?", ["x² - 4", "x² + 4", "x² - 2", "x² + 2"], "x² - 4"),
                ("እንግሊዝኛ (8ኛ)፡ Passive voice: 'He wrote a letter.'", ["A letter was written by him.", "A letter is wrote.", "He writes a letter.", "A letter written."], "A letter was written by him."),
                ("ፊዚክስ (8ኛ)፡ የስራ (Work) እና ኃይል (Energy) SI አሃድ?", ["Joule (J)", "Newton (N)", "Watt (W)", "Pascal (Pa)"], "Joule (J)"),
                ("ባዮሎጂ (8ኛ)፡ ፕሮቲን የሚሰራበት የህዋስ ክፍል?", ["ራይቦዞም", "ማይቶኮንድሪያ", "ኒውክሊየስ", "ሊሶዞም"], "ራይቦዞም"),
                ("ሒሳብ (8ኛ)፡ 2x - 6 = 10 ቢሆን x ስንት ነው?", ["8", "2", "4", "16"], "8"),
                ("ኬሚስትሪ (8ኛ)፡ የካርቦን ምልክት (Symbol) ማነው?", ["C", "Ca", "Co", "Cu"], "C"),
            ],
            "en": [
                ("Geometry (Grade 8): Area of circle r=7 cm (π=22/7)?", ["154 cm²", "44 cm²", "49 cm²", "22 cm²"], "154 cm²"),
                ("Biology (Grade 8): Powerhouse of the cell?", ["Mitochondria", "Ribosome", "Vacuole", "Cell wall"], "Mitochondria"),
                ("Physics (Grade 8): Work = Force × ___?", ["Distance", "Time", "Speed", "Mass"], "Distance"),
                ("Chemistry (Grade 8): A pH value of 7 indicates what?", ["Neutral", "Acidic", "Basic", "Gas"], "Neutral"),
                ("Algebra (Grade 8): Expand (x + 2)(x - 2).", ["x² - 4", "x² + 4", "x² - 2", "x² + 2"], "x² - 4"),
                ("English (Grade 8): Passive of 'He wrote a letter.'", ["A letter was written by him.", "A letter is wrote.", "He writes a letter.", "A letter written."], "A letter was written by him."),
                ("Physics (Grade 8): SI unit of Work and Energy?", ["Joule (J)", "Newton (N)", "Watt (W)", "Pascal (Pa)"], "Joule (J)"),
                ("Biology (Grade 8): Site of protein synthesis in a cell?", ["Ribosome", "Mitochondria", "Nucleus", "Lysosome"], "Ribosome"),
                ("Algebra (Grade 8): Solve 2x - 6 = 10.", ["8", "2", "4", "16"], "8"),
                ("Chemistry (Grade 8): Chemical symbol for Carbon?", ["C", "Ca", "Co", "Cu"], "C"),
            ],
        },
        9: {
            "am": [
                ("ፊዚክስ (9ኛ)፡ የፍጥነት (Speed) SI መለኪያ አሃድ?", ["m/s", "kg/m³", "N·m", "J/s"], "m/s"),
                ("ኬሚስትሪ (9ኛ)፡ የ Oxygen አቶሚክ ቁጥር ስንት ነው?", ["8", "6", "12", "16"], "8"),
                ("ሒሳብ (9ኛ)፡ log₁₀(100) ስንት ነው?", ["2", "10", "1", "100"], "2"),
                ("ባዮሎጂ (9ኛ)፡ DNA የሚገኘው በየትኛው የህዋስ ክፍል ነው?", ["ኒውክሊየስ", "ሳይቶፕላዝም", "ሴል ሜምብሬን", "ቫኩዮል"], "ኒውክሊየስ"),
                ("ፊዚክስ (9ኛ)፡ የኒውተን 2ኛ ህግ ቀመር የትኛው ነው?", ["F = ma", "E = mc²", "V = IR", "P = W/t"], "F = ma"),
                ("ኬሚስትሪ (9ኛ)፡ በአቶም ኒውክሊየስ ውስጥ የሚገኙ ቅንጣቶች?", ["ፕሮቶንና ኒውትሮን", "ኤሌክትሮን ብቻ", "ፎቶን", "አዮን"], "ፕሮቶንና ኒውትሮን"),
                ("እንግሊዝኛ (9ኛ)፡ 'He has lived here ___ 2020.'?", ["since", "for", "from", "at"], "since"),
                ("ሒሳብ (9ኛ)፡ የ y = 2x + 3 መስመር slope ስንት ነው?", ["2", "3", "-2", "1/2"], "2"),
                ("ፊዚክስ (9ኛ)፡ Power = Work ÷ ___?", ["Time", "Force", "Distance", "Speed"], "Time"),
                ("ባዮሎጂ (9ኛ)፡ ህዋስን ለሁለት እኩል የሚከፍል የክፍፍል ዓይነት?", ["ማይቶሲስ (Mitosis)", "ሜዮሲስ", "ኦስሞሲስ", "ዲፊውዥን"], "ማይቶሲስ (Mitosis)"),
            ],
            "en": [
                ("Physics (Grade 9): SI unit of speed?", ["m/s", "kg/m³", "N·m", "J/s"], "m/s"),
                ("Chemistry (Grade 9): Atomic number of Oxygen?", ["8", "6", "12", "16"], "8"),
                ("Math (Grade 9): What is log₁₀(100)?", ["2", "10", "1", "100"], "2"),
                ("Biology (Grade 9): Where is DNA found in eukaryotes?", ["Nucleus", "Ribosome", "Cell wall", "Vacuole"], "Nucleus"),
                ("Physics (Grade 9): Newton's second law formula?", ["F = ma", "E = mc²", "V = IR", "P = W/t"], "F = ma"),
                ("Chemistry (Grade 9): Particles inside the nucleus?", ["Protons and neutrons", "Electrons only", "Photons", "Ions"], "Protons and neutrons"),
                ("English (Grade 9): 'He has lived here ___ 2020.'", ["since", "for", "from", "by"], "since"),
                ("Math (Grade 9): Slope of the line y = 2x + 3?", ["2", "3", "-2", "1/2"], "2"),
                ("Physics (Grade 9): Power equals Work divided by ___?", ["Time", "Force", "Distance", "Speed"], "Time"),
                ("Biology (Grade 9): Cell division producing identical cells?", ["Mitosis", "Meiosis", "Osmosis", "Diffusion"], "Mitosis"),
            ],
        },
        10: {
            "am": [
                ("ሒሳብ (10ኛ)፡ የ x² - 16 = 0 መፍትሔዎች?", ["x = 4 ወይም -4", "x = 8 ወይም -8", "x = 2 ወይም -2", "x = 16 ብቻ"], "x = 4 ወይም -4"),
                ("ፊዚክስ (10ኛ)፡ V = IR ሲሆን I=3A, R=4Ω ቢሆን V?", ["12 V", "7 V", "0.75 V", "1.33 V"], "12 V"),
                ("ኬሚስትሪ (10ኛ)፡ የ H₂SO₄ ስም ምንድን ነው?", ["Sulfuric acid", "Hydrochloric acid", "Nitric acid", "Acetic acid"], "Sulfuric acid"),
                ("ሒሳብ (10ኛ)፡ sin(30°) ዋጋ ስንት ነው?", ["0.5", "1", "0", "√3/2"], "0.5"),
                ("ባዮሎጂ (10ኛ)፡ በሰውነት ውስጥ የደም ስኳር የሚቆጣጠር ሆርሞን?", ["ኢንሱሊን", "አድሬናሊን", "ታይሮክሲን", "ግሉካጎን"], "ኢንሱሊን"),
                ("ፊዚክስ (10ኛ)፡ የኤሌክትሪክ ፍሰት (Current) SI አሃድ?", ["Ampere (A)", "Volt (V)", "Ohm (Ω)", "Watt (W)"], "Ampere (A)"),
                ("እንግሊዝኛ (10ኛ)፡ Reported speech: He said, 'I am tired.'", ["He said he was tired.", "He said I am tired.", "He says he is tired.", "He told tired."], "He said he was tired."),
                ("ኬሚስትሪ (10ኛ)፡ በ Periodic Table ውስጥ አግድም (Horizontal) ረድፍ?", ["Period", "Group", "Block", "Shell"], "Period"),
                ("ሒሳብ (10ኛ)፡ sin²θ + cos²θ ዋጋ ስንት ነው?", ["1", "0", "2", "sin(2θ)"], "1"),
                ("ፊዚክስ (10ኛ)፡ የድምጽ ሞገድ (Sound wave) ምን ዓይነት ሞገድ ነው?", ["Longitudinal", "Transverse", "Electromagnetic", "Static"], "Longitudinal"),
            ],
            "en": [
                ("Algebra (Grade 10): Solve x² - 16 = 0.", ["x = 4 or -4", "x = 8 or -8", "x = 2 or -2", "x = 16 only"], "x = 4 or -4"),
                ("Physics (Grade 10): If I=3A and R=4Ω, find V=IR.", ["12 V", "7 V", "0.75 V", "1.33 V"], "12 V"),
                ("Chemistry (Grade 10): Chemical name of H₂SO₄?", ["Sulfuric acid", "Hydrochloric acid", "Nitric acid", "Acetic acid"], "Sulfuric acid"),
                ("Trig (Grade 10): Value of sin(30°)?", ["0.5", "1", "0", "√3/2"], "0.5"),
                ("Biology (Grade 10): Hormone regulating blood sugar?", ["Insulin", "Adrenaline", "Thyroxine", "Melatonin"], "Insulin"),
                ("Physics (Grade 10): SI unit of electric current?", ["Ampere (A)", "Volt (V)", "Ohm (Ω)", "Watt (W)"], "Ampere (A)"),
                ("English (Grade 10): Reported: He said, 'I am tired.'", ["He said he was tired.", "He said I am tired.", "He says he is tired.", "He told tired."], "He said he was tired."),
                ("Chemistry (Grade 10): Horizontal rows on the periodic table?", ["Periods", "Groups", "Blocks", "Families"], "Periods"),
                ("Trig (Grade 10): sin²θ + cos²θ equals?", ["1", "0", "2", "tanθ"], "1"),
                ("Physics (Grade 10): Sound waves are what type?", ["Longitudinal", "Transverse", "Electromagnetic", "Light"], "Longitudinal"),
            ],
        },
        11: {
            "am": [
                ("ፊዚክስ (11ኛ)፡ የፎቶኤሌክትሪክ ውጤት የሚያሳየው የብርሃን ባህሪ?", ["የቅንጣት (Particle / Photon) ባህሪ", "የድምጽ ሞገድ ባህሪ", "ማግኔታዊ ብቻ መሆኑን", "ሙቀት ብቻ መሆኑን"], "የቅንጣት (Particle / Photon) ባህሪ"),
                ("ኬሚስትሪ (11ኛ)፡ Principal quantum number (n) የሚወክለው?", ["ዋና የኃይል ደረጃ (Shell)", "የኦርቢታል ቅርጽ ብቻ", "የስፒን አቅጣጫ", "የኒውትሮን ብዛት"], "ዋና የኃይል ደረጃ (Shell)"),
                ("ሒሳብ (11ኛ)፡ የአንድ function ዋጋዎች ስብስብ (Output values)?", ["Range", "Domain", "Slope", "Vertex"], "Range"),
                ("ፊዚክስ (11ኛ)፡ ከሚከተሉት ውስጥ ረጅሙ ሞገድ (Longest wavelength) ያለው?", ["Radio waves", "X-rays", "Gamma rays", "UV light"], "Radio waves"),
                ("ኬሚስትሪ (11ኛ)፡ Azimuthal quantum number (l=1) የሚወክለው ኦርቢታል?", ["p-orbital", "s-orbital", "d-orbital", "f-orbital"], "p-orbital"),
                ("እንግሊዝኛ (11ኛ)፡ 'Break down' phrasal verb ማለት?", ["መበላሸት (Stop working)", "መሮጥ", "መብላት", "መጻፍ"], "መበላሸት (Stop working)"),
                ("ሒሳብ (11ኛ)፡ f(x) = 2x + 1 እና g(x) = x² ቢሆን f(g(2))?", ["9", "10", "5", "8"], "9"),
                ("ፊዚክስ (11ኛ)፡ በኤሌክትሮማግኔቲክ ስፔክትረም ውስጥ ከፍተኛ ኃይል ያለው?", ["Gamma rays", "Radio waves", "Microwaves", "Infrared"], "Gamma rays"),
                ("ኬሚስትሪ (11ኛ)፡ የአንድ ሞል (1 mol) ቅንጣቶች ብዛት (Avogadro's)?", ["6.022 × 10²³", "3.0 × 10⁸", "6.626 × 10⁻³⁴", "9.81"], "6.022 × 10²³"),
                ("እንግሊዝኛ (11ኛ)፡ 'It's' የሚለው ቃል አጭር መሆኑን የሚያሳየው?", ["It is", "Possessive of it", "Plural of it", "Past of it"], "It is"),
            ],
            "en": [
                ("Physics (Grade 11): Photoelectric effect proves light has?", ["Particle (photon) nature", "Sound wave nature", "Static magnetic nature", "Thermal only"], "Particle (photon) nature"),
                ("Chemistry (Grade 11): Principal quantum number (n) shows?", ["Main energy level (shell)", "Orbital shape only", "Electron spin only", "Neutron count"], "Main energy level (shell)"),
                ("Math (Grade 11): Set of all possible output values of a function?", ["Range", "Domain", "Slope", "Inverse"], "Range"),
                ("Physics (Grade 11): Longest wavelength in the EM spectrum?", ["Radio waves", "X-rays", "Gamma rays", "Ultraviolet"], "Radio waves"),
                ("Chemistry (Grade 11): Which orbital corresponds to l = 1?", ["p-orbital", "s-orbital", "d-orbital", "f-orbital"], "p-orbital"),
                ("English (Grade 11): What does 'break down' mean for a car?", ["Stop working", "Speed up", "Turn left", "Get washed"], "Stop working"),
                ("Math (Grade 11): If f(x)=2x+1 and g(x)=x², find f(g(2)).", ["9", "10", "5", "8"], "9"),
                ("Physics (Grade 11): Highest frequency EM radiation?", ["Gamma rays", "Microwaves", "Infrared", "Radio waves"], "Gamma rays"),
                ("Chemistry (Grade 11): Avogadro's number is?", ["6.022 × 10²³", "3.0 × 10⁸", "6.626 × 10⁻³⁴", "1.6 × 10⁻¹⁹"], "6.022 × 10²³"),
                ("English (Grade 11): 'It's' with an apostrophe stands for?", ["It is / It has", "Belonging to it", "Plural of it", "None"], "It is / It has"),
            ],
        },
        12: {
            "am": [
                ("ሒሳብ (12ኛ)፡ f(x) = x³ ቢሆን f'(x) ምንድን ነው?", ["3x²", "x²", "3x", "6x"], "3x²"),
                ("ፊዚክስ (12ኛ)፡ የአንድ ፎቶን ኃይል ቀመር?", ["E = hf", "E = mc", "E = fd", "E = IR"], "E = hf"),
                ("ሒሳብ (12ኛ)፡ ∫ 2x dx (indefinite integral)?", ["x² + C", "2x² + C", "x + C", "2 + C"], "x² + C"),
                ("ፊዚክስ (12ኛ)፡ የብርሃን ፍጥነት በባዶ ቦታ (Vacuum)?", ["3.0 × 10⁸ m/s", "3.0 × 10⁶ m/s", "340 m/s", "9.8 m/s²"], "3.0 × 10⁸ m/s"),
                ("ኬሚስትሪ (12ኛ)፡ ኤሌክትሮን የሚቀበል ሂደት (Gain of electrons)?", ["Reduction", "Oxidation", "Neutralization", "Hydrolysis"], "Reduction"),
                ("ሒሳብ (12ኛ)፡ lim(x→0) [sin(x) / x] ዋጋ?", ["1", "0", "∞", "Does not exist"], "1"),
                ("ኬሚስትሪ (12ኛ)፡ የ PV = nRT ህግ ምን ይባላል?", ["Ideal Gas Law", "Ohm's Law", "Boyle's Law", "Hess's Law"], "Ideal Gas Law"),
                ("ፊዚክስ (12ኛ)፡ የኤሌክትሪክ ቻርጅ SI መለኪያ አሃድ?", ["Coulomb (C)", "Volt (V)", "Tesla (T)", "Farad (F)"], "Coulomb (C)"),
                ("ሒሳብ (12ኛ)፡ d/dx [sin(x)] ዋጋ?", ["cos(x)", "-cos(x)", "-sin(x)", "tan(x)"], "cos(x)"),
                ("እንግሊዝኛ (12ኛ)፡ 'Once in a blue moon' idiom ማለት?", ["በጣም አልፎ አልፎ", "ሁልጊዜ", "በፍጥነት", "በድንገት"], "በጣም አልፎ አልፎ"),
            ],
            "en": [
                ("Calculus (Grade 12): If f(x) = x³, find f'(x).", ["3x²", "x²", "3x", "6x"], "3x²"),
                ("Physics (Grade 12): Energy of a photon of frequency f?", ["E = hf", "E = mc", "E = fd", "E = IR"], "E = hf"),
                ("Calculus (Grade 12): Indefinite integral ∫ 2x dx?", ["x² + C", "2x² + C", "x + C", "2 + C"], "x² + C"),
                ("Physics (Grade 12): Speed of light in a vacuum?", ["3.0 × 10⁸ m/s", "3.0 × 10⁶ m/s", "340 m/s", "9.8 m/s²"], "3.0 × 10⁸ m/s"),
                ("Chemistry (Grade 12): Gain of electrons is called?", ["Reduction", "Oxidation", "Neutralization", "Hydrolysis"], "Reduction"),
                ("Calculus (Grade 12): lim(x→0) [sin(x)/x] equals?", ["1", "0", "∞", "Undefined"], "1"),
                ("Chemistry (Grade 12): PV = nRT is known as the?", ["Ideal Gas Law", "Ohm's Law", "Boyle's Law", "Hess's Law"], "Ideal Gas Law"),
                ("Physics (Grade 12): SI unit of electric charge?", ["Coulomb (C)", "Volt (V)", "Tesla (T)", "Farad (F)"], "Coulomb (C)"),
                ("Calculus (Grade 12): Derivative d/dx [sin(x)]?", ["cos(x)", "-cos(x)", "-sin(x)", "sec(x)"], "cos(x)"),
                ("English (Grade 12): Idiom 'Once in a blue moon' means?", ["Very rarely", "Every day", "Very quickly", "By accident"], "Very rarely"),
            ],
        },
    }
    bank: list[tuple[str, int, str, list[str], int]] = []
    for grade in range(1, 13):
        for lang in ("am", "en"):
            for q_text, opts, correct_ans in raw_by_grade[grade][lang]:
                shuffled_opts = list(opts)
                random.shuffle(shuffled_opts)
                bank.append((lang, grade, q_text, shuffled_opts, shuffled_opts.index(correct_ans)))
    return bank


QUIZ_BANK: list[tuple[str, int, str, list[str], int]] = _build_grade_specific_quiz_bank()

DEFAULT_RULES = (
    "🛡️✨ <b>የግሩፑ ደንቦች</b>\n"
    "1. እርስ በርስ በአክብሮት ይነጋገሩ።\n"
    "2. ስፓም፣ ሊንክ እና የተከለከሉ ቃላት አይላኩ።\n"
    "3. የግሩፑን ዓላማ ይጠብቁ።"
)

DEFAULT_WELCOME = (
    "✨👑 <b>እንኳን ወደ {chat_title} በደህና መጡ፣ {name}!</b> ⚡\n"
    "🛡️ የግሩፑን ደንቦች ለማየት /rules ይላኩ።"
)

DEFAULT_GOODBYE = "✨⚡ <b>{name}</b> ከ <b>{chat_title}</b> ወጥቷል።"

flood_tracker: dict[tuple[int, int], deque[float]] = defaultdict(deque)
recent_welcomes: dict[tuple[int, int], float] = {}
group_start_users: dict[int, set[int]] = defaultdict(set)
group_famous_announced: set[int] = set()

user_seen_questions: dict[int, set[int]] = defaultdict(set)
user_daily_quiz: dict[tuple[int, str], dict] = {}
user_quiz_session: dict[int, dict] = {}

user_football_lang: dict[int, str] = {}
user_football_difficulty: dict[int, str] = {}
user_football_session: dict[int, dict] = {}
user_seen_football_q: dict[int, set[int]] = defaultdict(set)

HELP_MODULES: dict[str, tuple[str, str]] = {
    "greetings": (
        "✨ Greetings",
        "✨ <b>Greetings</b>\n• /welcome &lt;on|off&gt;\n• /setwelcome &lt;ጽሑፍ&gt;\n• /resetwelcome\n• /goodbye &lt;on|off&gt;",
    ),
    "rules": (
        "🛡️ Rules",
        "🛡️ <b>Rules</b>\n• /setrules &lt;ደንቦች&gt;\n• /rules",
    ),
    "filters": (
        "⚡ Filters",
        "⚡ <b>Filters</b>\n• /filter &lt;ቃል&gt; &lt;ምላሽ&gt;\n• /filters\n• /stop &lt;ቃል&gt;\n• /stopall",
    ),
    "locks": (
        "🔒 Locks",
        "🔒 <b>Locks</b>\n• /lock / /unlock\n• /slowmode &lt;ሰከንድ|off&gt;",
    ),
    "antiflood": (
        "⚡ AntiFlood",
        "⚡ <b>AntiFlood</b>\n• /setflood &lt;ቁጥር&gt;",
    ),
    "blocklists": (
        "🛡️ Blocklists",
        "🛡️ <b>Blocklists</b>\n• /linkremove / /unlinkremove\n• /antilink &lt;on|off&gt;\n• /addword / /delword / /words",
    ),
    "warnings": (
        "⚠️ Warnings",
        f"⚠️ <b>Warnings (Max {MAX_WARNINGS})</b>\n• /warn / /unwarn / /info",
    ),
    "bans": (
        "🛡️ Bans & Mute",
        "🛡️ <b>Bans &amp; Mute</b>\n• /ban / /tban / /unban / /kick / /mute / /unmute",
    ),
    "pin": (
        "📌 Pin",
        "📌 <b>Pin</b>\n• /pin / /unpin",
    ),
    "purges": (
        "🧹 Purges",
        "🧹 <b>Purges</b>\n• /purge",
    ),
    "send_msg": (
        "📩 Send & Broadcast",
        "📩 <b>Send &amp; Broadcast (Admin/Owner)</b>\n• /send &lt;@user|id&gt; &lt;መልእክት&gt;\n• /broadcast &lt;መልእክት&gt;",
    ),
}


def _today_key() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def get_or_create_daily_quiz(user_id: int, start_new_round: bool = False) -> dict:
    key = (user_id, _today_key())
    entry = user_daily_quiz.get(key)
    if entry is None:
        entry = {"round_answered": 0, "round_correct": 0, "daily_answered": 0, "daily_correct": 0, "completed_round": False}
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
        exact = [i for i, item in enumerate(QUIZ_BANK) if item[0] == lang and item[1] == grade]
        if exact:
            return exact
    if lang:
        by_lang = [i for i, item in enumerate(QUIZ_BANK) if item[0] == lang]
        if by_lang:
            return by_lang
    return list(range(len(QUIZ_BANK)))


def pick_random_question_for_user(user_id: int, lang: str | None, grade: int | None) -> tuple[int, str, list[str]]:
    pool = _matching_question_indices(lang, grade)
    seen = user_seen_questions[user_id]
    unseen = [i for i in pool if i not in seen]
    if not unseen:
        for idx in pool:
            seen.discard(idx)
        unseen = pool
    q_idx = random.choice(unseen)
    seen.add(q_idx)
    _, _, question, choices, _ = QUIZ_BANK[q_idx]
    return q_idx, question, choices


def _pick_football_player_item(
    user_id: int, difficulty: str = "easy", exclude_idx: int | None = None
) -> tuple[int, list[str], int, str, str]:
    diff = difficulty if difficulty in ("easy", "medium", "hard") else "easy"
    matching = [i for i, item in enumerate(FOOTBALL_PLAYER_BANK) if item[4] == diff]
    pool = matching if matching else list(range(len(FOOTBALL_PLAYER_BANK)))

    seen = user_seen_football_q[user_id]
    unseen = [i for i in pool if i not in seen and i != exclude_idx]
    if not unseen:
        for idx in pool:
            seen.discard(idx)
        unseen = [i for i in pool if i != exclude_idx] or pool

    q_idx = random.choice(unseen)
    seen.add(q_idx)
    raw_players, correct_player, clue_am, clue_en, _ = FOOTBALL_PLAYER_BANK[q_idx]
    shuffled = list(raw_players)
    random.shuffle(shuffled)
    return q_idx, shuffled, shuffled.index(correct_player), clue_am, clue_en


def _format_football_text(
    session: dict,
    status_banner: str | None = None,
    chosen_idx: int | None = None,
    reveal_result: bool = False,
) -> str:
    lang = session.get("lang", "am")
    diff = session.get("difficulty", "easy")
    diff_label = {"easy": "🟢 Easy", "medium": "🟡 Medium", "hard": "🔴 Hard"}.get(diff, "🟢 Easy")
    q_num = session["q_number"]
    sec = max(0, int(session["remaining_sec"]))
    score = session["score"]
    answered_count = q_num if reveal_result else max(0, q_num - 1)
    prompt = "Who is this player?" if lang == "en" else "ይህ ተጫዋች ማነው?"
    clue = esc(session.get("clue_en") if lang == "en" else session.get("clue_am") or "")
    header = (
        f"🔒 <b>Private</b> | {diff_label} | ⚡ <b>{q_num}/{FOOTBALL_ROUND_LENGTH}</b> | ⏱️ <b>{sec}s</b> | 💎 <b>{score}/{answered_count}</b>"
        if lang == "en"
        else f"🔒 <b>በግል</b> | {diff_label} | ⚡ <b>{q_num}/{FOOTBALL_ROUND_LENGTH}</b> | ⏱️ <b>{sec}s</b> | 💎 <b>{score}/{answered_count}</b>"
    )
    lines = [header]
    if status_banner:
        lines.append(status_banner)
    lines.append(f"\n<b>{esc(prompt)}</b>")
    if clue:
        lines.append(f"<i>{clue}</i>")
    if reveal_result:
        choices = session["choices"]
        correct_idx = session["correct_idx"]
        for idx, opt in enumerate(choices):
            mark = " ✅" if idx == correct_idx else (" ❌" if idx == chosen_idx else "")
            lines.append(f"• {esc(opt)}{mark}")
    return "\n".join(lines)


def build_football_lang_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(text="✨ አማርኛ", callback_data="game_fblang:am"),
                InlineKeyboardButton(text="⚡ English", callback_data="game_fblang:en"),
            ],
            [InlineKeyboardButton(text="⬅️✨ ጨዋታ ምርጫ", callback_data="game_lobby")],
        ]
    )


def build_football_difficulty_keyboard(lang: str) -> InlineKeyboardMarkup:
    if lang == "en":
        return InlineKeyboardMarkup(
            [
                [InlineKeyboardButton(text="🟢 Easy", callback_data="game_fbdiff:easy")],
                [InlineKeyboardButton(text="🟡 Medium", callback_data="game_fbdiff:medium")],
                [InlineKeyboardButton(text="🔴 Hard", callback_data="game_fbdiff:hard")],
                [InlineKeyboardButton(text="⬅️✨ ጨዋታ ምርጫ", callback_data="game_lobby")],
            ]
        )
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton(text="🟢 ቀላል (Easy)", callback_data="game_fbdiff:easy")],
            [InlineKeyboardButton(text="🟡 መካከለኛ (Medium)", callback_data="game_fbdiff:medium")],
            [InlineKeyboardButton(text="🔴 ከባድ (Hard)", callback_data="game_fbdiff:hard")],
            [InlineKeyboardButton(text="⬅️✨ ጨዋታ ምርጫ", callback_data="game_lobby")],
        ]
    )


def build_football_keyboard(session: dict, chosen_idx: int | None = None, locked: bool = False) -> InlineKeyboardMarkup:
    choices = session["choices"]
    correct_idx = session["correct_idx"]
    token = session["token"]
    buttons: list[list[InlineKeyboardButton]] = []
    for idx, opt in enumerate(choices):
        label = opt
        if locked:
            if idx == correct_idx:
                label = f"✅ {opt}"
            elif idx == chosen_idx:
                label = f"❌ {opt}"
        buttons.append([InlineKeyboardButton(text=label, callback_data=f"game_fb:{token}:{idx}")])
    buttons.append([InlineKeyboardButton(text="⬅️⚡ Lobby", callback_data="game_lobby")])
    return InlineKeyboardMarkup(buttons)


def build_football_finished_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton(text="🔄⚡ ድጋሚ ተጫወት", callback_data="game_open:football")],
            [InlineKeyboardButton(text="⬅️✨ ጨዋታ ምርጫ", callback_data="game_lobby")],
        ]
    )


def _private_football_deeplink(bot_username: str | None) -> str | None:
    uname = _resolved_bot_username(bot_username)
    return f"https://t.me/{uname}?start=football" if uname else None


async def _prompt_football_language_in_private(context: ContextTypes.DEFAULT_TYPE, user_id: int, source_message=None) -> None:
    old_fb = user_football_session.get(user_id)
    if old_fb and old_fb.get("task") and not old_fb["task"].done():
        old_fb["finished"] = True
        old_fb["task"].cancel()
    try:
        await context.bot.send_message(
            chat_id=user_id,
            text="⚡💎 <b>Football Quiz (10s)</b> ✨\nቋንቋ ይምረጡ / Choose language:",
            reply_markup=build_football_lang_keyboard(),
            parse_mode="HTML",
        )
    except Exception:
        link = _private_football_deeplink(context.bot.username)
        if source_message and link:
            await source_message.reply_text(
                "🔒⚡ በግል (Private) ብቻ ይሰራል።",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(text="🔒⚡ በግል ክፈት", url=link)]]),
                parse_mode="HTML",
            )


async def _launch_private_football_game(
    context: ContextTypes.DEFAULT_TYPE, user_id: int, lang: str, difficulty: str = "easy"
) -> None:
    old_fb = user_football_session.get(user_id)
    if old_fb and old_fb.get("task") and not old_fb["task"].done():
        old_fb["finished"] = True
        old_fb["task"].cancel()

    diff = difficulty if difficulty in ("easy", "medium", "hard") else "easy"
    user_football_lang[user_id] = lang
    user_football_difficulty[user_id] = diff
    q_idx, choices, correct_idx, clue_am, clue_en = _pick_football_player_item(user_id, difficulty=diff)
    session = {
        "chat_id": user_id,
        "message_id": 0,
        "token": 1,
        "lang": lang,
        "difficulty": diff,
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
        "task": None,
    }
    sent = await context.bot.send_message(
        chat_id=user_id,
        text=_format_football_text(session),
        reply_markup=build_football_keyboard(session, locked=False),
        parse_mode="HTML",
    )
    session["message_id"] = sent.message_id
    user_football_session[user_id] = session
    _schedule_football_countdown(user_id, session, context)


def _prepare_next_football_question(user_id: int, session: dict) -> None:
    diff = session.get("difficulty", "easy")
    q_idx, choices, correct_idx, clue_am, clue_en = _pick_football_player_item(
        user_id, difficulty=diff, exclude_idx=session.get("q_idx")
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


async def _update_football_message(
    context: ContextTypes.DEFAULT_TYPE, session: dict, text: str, markup: InlineKeyboardMarkup
) -> None:
    try:
        await context.bot.edit_message_text(
            chat_id=session["chat_id"],
            message_id=session["message_id"],
            text=text,
            reply_markup=markup,
            parse_mode="HTML",
        )
    except Exception:
        pass


async def _advance_to_next_football_step(user_id: int, session: dict, context: ContextTypes.DEFAULT_TYPE) -> None:
    if session.get("finished"):
        return
    if session["q_number"] >= FOOTBALL_ROUND_LENGTH:
        session["finished"] = True
        final_score = session["score"]
        percent = int((final_score / FOOTBALL_ROUND_LENGTH) * 100)
        summary = (
            f"🏁✨ <b>Finished!</b>\n• Score: <b>{final_score}/{FOOTBALL_ROUND_LENGTH}</b> (<b>{percent}%</b>)"
            if session.get("lang") == "en"
            else f"🏁✨ <b>ተጠናቋል!</b>\n• ውጤት፡ <b>{final_score}/{FOOTBALL_ROUND_LENGTH}</b> (<b>{percent}%</b>)"
        )
        await _update_football_message(context, session, summary, build_football_finished_keyboard())
        return
    _prepare_next_football_question(user_id, session)
    await _update_football_message(
        context, session, _format_football_text(session), build_football_keyboard(session, locked=False)
    )
    _schedule_football_countdown(user_id, session, context)


async def _football_countdown_loop(user_id: int, token: int, context: ContextTypes.DEFAULT_TYPE) -> None:
    try:
        while True:
            await asyncio.sleep(2)
            session = user_football_session.get(user_id)
            if not session or session.get("finished") or session.get("answered") or session.get("token") != token:
                return
            session["remaining_sec"] = max(0, session["remaining_sec"] - 2)
            if session["remaining_sec"] > 0:
                await _update_football_message(
                    context, session, _format_football_text(session), build_football_keyboard(session, locked=False)
                )
            else:
                session["answered"] = True
                correct_ans = esc(session["choices"][session["correct_idx"]])
                banner = (
                    f"⏰⚡ <b>Time up!</b> <b>{correct_ans}</b>"
                    if session.get("lang") == "en"
                    else f"⏰⚡ <b>ጊዜ አልቋል!</b> <b>{correct_ans}</b>"
                )
                await _update_football_message(
                    context,
                    session,
                    _format_football_text(session, status_banner=banner, reveal_result=True),
                    build_football_keyboard(session, locked=True),
                )
                await asyncio.sleep(1.2)
                current = user_football_session.get(user_id)
                if current is session and not current.get("finished"):
                    await _advance_to_next_football_step(user_id, session, context)
                return
    except asyncio.CancelledError:
        return


def _schedule_football_countdown(user_id: int, session: dict, context: ContextTypes.DEFAULT_TYPE) -> None:
    old_task = session.get("task")
    if old_task and not old_task.done():
        old_task.cancel()
    session["task"] = asyncio.create_task(_football_countdown_loop(user_id, session["token"], context))


def build_quiz_lang_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(text="✨ አማርኛ", callback_data="game_qlang:am"),
                InlineKeyboardButton(text="⚡ English", callback_data="game_qlang:en"),
            ],
            [InlineKeyboardButton(text="⬅️✨ ጨዋታ ምርጫ", callback_data="game_lobby")],
        ]
    )


def build_quiz_grade_keyboard(lang: str) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for start_g in (1, 5, 9):
        rows.append(
            [
                InlineKeyboardButton(text=f"{g} ⚡" if lang == "en" else f"{g}ኛ ✨", callback_data=f"game_qgrade:{g}")
                for g in range(start_g, start_g + 4)
            ]
        )
    rows.append([InlineKeyboardButton(text="⬅️✨ ጨዋታ ምርጫ", callback_data="game_lobby")])
    return InlineKeyboardMarkup(rows)


def build_game_lobby_keyboard(bot_username: str | None = None) -> InlineKeyboardMarkup:
    fb_link = _private_football_deeplink(bot_username)
    fb_button = (
        InlineKeyboardButton(text="🔒⚡ Quiz ኳስ (10s)", url=fb_link)
        if fb_link
        else InlineKeyboardButton(text="🔒⚡ Quiz ኳስ (10s)", callback_data="game_open:football")
    )
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(text="🎲⚡ ዕድል ቁጥር", callback_data="game_open:dice"),
                InlineKeyboardButton(text="✊✋✌️✨ RPS", callback_data="game_open:rps"),
            ],
            [
                fb_button,
                InlineKeyboardButton(text="💎⚡ Quiz (10)", callback_data="game_open:quiz"),
            ],
            [
                InlineKeyboardButton(text="💳💎 Payment", callback_data="shop_pay_menu"),
                InlineKeyboardButton(text="⬅️✨ ወደ /start", callback_data="start_back_main"),
            ],
        ]
    )


def build_dice_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton(text=f"{n} ⚡", callback_data=f"game_dice:{n}") for n in range(1, 6)],
            [InlineKeyboardButton(text=f"{n} 💎", callback_data=f"game_dice:{n}") for n in range(6, 11)],
            [InlineKeyboardButton(text="⬅️✨ ጨዋታ ምርጫ", callback_data="game_lobby")],
        ]
    )


def build_rps_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(text="✊⚡", callback_data="game_rps:rock"),
                InlineKeyboardButton(text="✋💎", callback_data="game_rps:paper"),
                InlineKeyboardButton(text="✌️✨", callback_data="game_rps:scissors"),
            ],
            [InlineKeyboardButton(text="⬅️✨ ጨዋታ ምርጫ", callback_data="game_lobby")],
        ]
    )


def build_quiz_keyboard(q_idx: int, choices: list[str]) -> InlineKeyboardMarkup:
    buttons = [
        [InlineKeyboardButton(text=f"💎 {c}", callback_data=f"game_quiz:{q_idx}:{i}")] for i, c in enumerate(choices)
    ]
    buttons.append([InlineKeyboardButton(text="⬅️✨ ጨዋታ ምርጫ", callback_data="game_lobby")])
    return InlineKeyboardMarkup(buttons)


def build_quiz_finished_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton(text="🔄⚡ ድጋሚ ተጫወት", callback_data="game_quiz_restart")],
            [InlineKeyboardButton(text="⬅️✨ ጨዋታ ምርጫ", callback_data="game_lobby")],
        ]
    )


def build_payment_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(text="💎✨ DLS", callback_data="shop_pay_acc:dls"),
                InlineKeyboardButton(text="🪙⚡ eFootball", callback_data="shop_pay_acc:efootball"),
            ],
            [InlineKeyboardButton(text="⬅️✨ ወደ /start", callback_data="start_back_main")],
        ]
    )


def build_share_bot_keyboard(bot_username: str | None = None) -> InlineKeyboardMarkup:
    share_query = build_share_bot_invite_message(bot_username)
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton(text="📤✨ Share this bot", switch_inline_query=share_query)],
            [InlineKeyboardButton(text="⬅️⚡ ወደ /start", callback_data="start_back_main")],
        ]
    )


def build_exchange_info_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton(text="💳💎 ወደ Payment", callback_data="shop_pay_menu")],
            [InlineKeyboardButton(text="⬅️✨ ወደ /start", callback_data="start_back_main")],
        ]
    )


def build_dls_categories_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton(text="💎✨ Diamond", callback_data="shop_dls_cat:diamond")],
            [InlineKeyboardButton(text="🎟️⚡ Season Pass", callback_data="shop_dls_cat:seasonpass")],
            [InlineKeyboardButton(text="⬅️💎 ወደ Payment", callback_data="shop_pay_menu")],
        ]
    )


def build_dls_diamond_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(text="100 💎 · 320 ብር", callback_data="shop_pkg:dls_dia_100"),
                InlineKeyboardButton(text="250 💎 · 800 ብር", callback_data="shop_pkg:dls_dia_250"),
            ],
            [
                InlineKeyboardButton(text="525 💎 · 1,600 ብር", callback_data="shop_pkg:dls_dia_525"),
                InlineKeyboardButton(text="1,100 💎 · 3,200 ብር", callback_data="shop_pkg:dls_dia_1100"),
            ],
            [
                InlineKeyboardButton(text="2,850 💎 · 8,000 ብር", callback_data="shop_pkg:dls_dia_2850"),
                InlineKeyboardButton(text="6,000 💎 · 16,000 ብር", callback_data="shop_pkg:dls_dia_6000"),
            ],
            [InlineKeyboardButton(text="⬅️💎 ተመለስ", callback_data="shop_pay_acc:dls")],
        ]
    )


def build_dls_season_pass_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton(text="🎟️✨ Season Pass · 640 ብር", callback_data="shop_pkg:dls_sp_std")],
            [InlineKeyboardButton(text="🎟️👑 Premium Pass · 1,920 ብር", callback_data="shop_pkg:dls_sp_prem")],
            [InlineKeyboardButton(text="⬅️💎 ተመለስ", callback_data="shop_pay_acc:dls")],
        ]
    )


def build_efootball_packages_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(text="500 🪙 · 689 ብር", callback_data="shop_pkg:ef_coins_500"),
                InlineKeyboardButton(text="1,000 🪙 · 1,349 ብር", callback_data="shop_pkg:ef_coins_1000"),
            ],
            [
                InlineKeyboardButton(text="2,000 🪙 · 2,649 ብር", callback_data="shop_pkg:ef_coins_2000"),
                InlineKeyboardButton(text="3,000 🪙 · 3,849 ብር", callback_data="shop_pkg:ef_coins_3000"),
            ],
            [
                InlineKeyboardButton(text="5,000 🪙 · 6,149 ብር", callback_data="shop_pkg:ef_coins_5000"),
                InlineKeyboardButton(text="10,000 🪙 · 11,499 ብር", callback_data="shop_pkg:ef_coins_10000"),
            ],
            [InlineKeyboardButton(text="15,000 🪙 · 16,999 ብር", callback_data="shop_pkg:ef_coins_15000")],
            [
                InlineKeyboardButton(text="Suárez Set · 119 ብር", callback_data="shop_pkg:ef_set_suarez"),
                InlineKeyboardButton(text="Casillas Set · 359 ብር", callback_data="shop_pkg:ef_set_casillas"),
            ],
            [InlineKeyboardButton(text="⬅️💎 ወደ Payment", callback_data="shop_pay_menu")],
        ]
    )


def build_yes_no_buy_keyboard(pkg_code: str, back_callback: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(text="✅💎 አዎ፣ እገዛለሁ", callback_data=f"shop_buy_yes:{pkg_code}"),
                InlineKeyboardButton(text="❌⚡ ይቅር", callback_data=f"shop_buy_no:{pkg_code}"),
            ],
            [InlineKeyboardButton(text="⬅️✨ ተመለስ", callback_data=back_callback)],
        ]
    )


def build_start_keyboard(bot_username: str | None = None, is_private: bool = True) -> InlineKeyboardMarkup:
    uname = _resolved_bot_username(bot_username)
    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(text="⚡💎 ጨዋታ", callback_data="game_lobby"),
            InlineKeyboardButton(text="🛡️✨ Help", callback_data="help_back"),
        ],
        [
            InlineKeyboardButton(text="💳💎 Payment", callback_data="shop_pay_menu"),
        ],
    ]
    if is_private and uname:
        rows.append(
            [
                InlineKeyboardButton(
                    text="➕⚡ ወደ ግሩፕ ያክሉ",
                    url=f"https://t.me/{uname}?startgroup=true",
                )
            ]
        )
    rows.append(
        [
            InlineKeyboardButton(text="📤✨ Share this bot", callback_data="shop_share_view"),
            InlineKeyboardButton(text="🔄💎 Admin (Exchanging Tools)", callback_data="shop_ex_info"),
        ]
    )
    return InlineKeyboardMarkup(rows)


def build_group_added_keyboard(bot_username: str | None = None) -> InlineKeyboardMarkup:
    uname = _resolved_bot_username(bot_username)
    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(text="🛡️✨ Help", callback_data="help_back"),
            InlineKeyboardButton(text="⚡💎 ጨዋታ", callback_data="game_lobby"),
        ],
        [
            InlineKeyboardButton(text="💳💎 Payment", callback_data="shop_pay_menu"),
        ],
        [
            InlineKeyboardButton(text="📤✨ Share this bot", callback_data="shop_share_view"),
            InlineKeyboardButton(text="🔄💎 Admin (Exchanging Tools)", callback_data="shop_ex_info"),
        ],
    ]
    if uname:
        rows.append(
            [
                InlineKeyboardButton(
                    text="⚡👑 በግል ይጀምሩ",
                    url=f"https://t.me/{uname}?start=from_group",
                )
            ]
        )
    return InlineKeyboardMarkup(rows)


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
        "send_msg",
    ]
    rows: list[list[InlineKeyboardButton]] = []
    for idx in range(0, len(ordered_keys), 2):
        pair = ordered_keys[idx : idx + 2]
        rows.append([InlineKeyboardButton(text=HELP_MODULES[k][0], callback_data=f"help_mod:{k}") for k in pair])
    rows.append([InlineKeyboardButton(text="💳💎 Payment", callback_data="shop_pay_menu")])
    rows.append([InlineKeyboardButton(text="⬅️✨ ወደ /start", callback_data="start_back_main")])
    return InlineKeyboardMarkup(rows)


def build_module_keyboard(module_key: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[InlineKeyboardButton(text="⬅️🛡️ Help", callback_data="help_back")]])


def init_db() -> None:
    with DB_LOCK, get_db_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            "CREATE TABLE IF NOT EXISTS warnings ("
            "chat_id INTEGER NOT NULL, user_id INTEGER NOT NULL, count INTEGER NOT NULL DEFAULT 0, "
            "PRIMARY KEY (chat_id, user_id))"
        )
        cur.execute(
            "CREATE TABLE IF NOT EXISTS chat_settings ("
            "chat_id INTEGER PRIMARY KEY, welcome_text TEXT, rules_text TEXT, "
            "antilink INTEGER NOT NULL DEFAULT 1, flood_limit INTEGER NOT NULL DEFAULT 5, "
            "welcome_enabled INTEGER NOT NULL DEFAULT 0, goodbye_enabled INTEGER NOT NULL DEFAULT 0, "
            "goodbye_text TEXT, has_custom_welcome INTEGER NOT NULL DEFAULT 0, "
            "has_custom_goodbye INTEGER NOT NULL DEFAULT 0, linkremove_enabled INTEGER NOT NULL DEFAULT 0, "
            "block_media INTEGER NOT NULL DEFAULT 0, bot_added_announced INTEGER NOT NULL DEFAULT 0)"
        )
        cur.execute(
            "CREATE TABLE IF NOT EXISTS bad_words ("
            "chat_id INTEGER NOT NULL, word TEXT NOT NULL, PRIMARY KEY (chat_id, word))"
        )
        cur.execute(
            "CREATE TABLE IF NOT EXISTS chat_filters ("
            "chat_id INTEGER NOT NULL, trigger_word TEXT NOT NULL, reply_text TEXT NOT NULL, "
            "PRIMARY KEY (chat_id, trigger_word))"
        )
        cur.execute(
            "CREATE TABLE IF NOT EXISTS known_users ("
            "user_id INTEGER PRIMARY KEY, username TEXT, first_name TEXT)"
        )
        cur.execute(
            "CREATE TABLE IF NOT EXISTS known_chats ("
            "chat_id INTEGER PRIMARY KEY, title TEXT)"
        )
        conn.commit()


def remember_user(user) -> None:
    if not user or getattr(user, "is_bot", False):
        return
    raw_username = getattr(user, "username", None)
    first_name = getattr(user, "first_name", None) or getattr(user, "title", None)
    clean_username = raw_username.strip().lstrip("@").lower() if raw_username else None
    with DB_LOCK, get_db_connection() as conn:
        conn.execute(
            "INSERT INTO known_users (user_id, username, first_name) VALUES (?, ?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET "
            "username = COALESCE(excluded.username, known_users.username), "
            "first_name = COALESCE(excluded.first_name, known_users.first_name)",
            (user.id, clean_username, first_name),
        )
        conn.commit()


def remember_chat(chat) -> None:
    if not chat or chat.type == "private":
        return
    with DB_LOCK, get_db_connection() as conn:
        conn.execute(
            "INSERT INTO known_chats (chat_id, title) VALUES (?, ?) "
            "ON CONFLICT(chat_id) DO UPDATE SET title = COALESCE(excluded.title, known_chats.title)",
            (chat.id, chat.title or "Group"),
        )
        conn.commit()


def get_known_chat_ids() -> list[int]:
    with DB_LOCK, get_db_connection() as conn:
        rows = conn.execute("SELECT chat_id FROM known_chats").fetchall()
        return [int(r[0]) for r in rows]


def lookup_user_id_by_username(raw_username: str) -> int | None:
    clean_username = raw_username.strip().lstrip("@").lower()
    if not clean_username:
        return None
    with DB_LOCK, get_db_connection() as conn:
        row = conn.execute("SELECT user_id FROM known_users WHERE LOWER(username) = ?", (clean_username,)).fetchone()
        return int(row[0]) if row else None


def get_chat_settings(chat_id: int) -> dict:
    with DB_LOCK, get_db_connection() as conn:
        row = conn.execute(
            "SELECT welcome_text, rules_text, antilink, flood_limit, welcome_enabled, goodbye_enabled, "
            "goodbye_text, has_custom_welcome, has_custom_goodbye, linkremove_enabled, block_media, bot_added_announced "
            "FROM chat_settings WHERE chat_id = ?",
            (chat_id,),
        ).fetchone()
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
        "welcome_text": row[0] or DEFAULT_WELCOME,
        "rules_text": row[1] or DEFAULT_RULES,
        "antilink": bool(row[2]),
        "flood_limit": int(row[3]) if row[3] is not None else 5,
        "welcome_enabled": bool(row[4]),
        "goodbye_enabled": bool(row[5]),
        "goodbye_text": row[6] or DEFAULT_GOODBYE,
        "has_custom_welcome": bool(row[7]),
        "has_custom_goodbye": bool(row[8]),
        "linkremove_enabled": bool(row[9]),
        "block_media": bool(row[10]),
        "bot_added_announced": bool(row[11]),
    }


def upsert_settings(chat_id: int, settings: dict) -> None:
    with DB_LOCK, get_db_connection() as conn:
        conn.execute(
            "INSERT INTO chat_settings "
            "(chat_id, welcome_text, rules_text, antilink, flood_limit, welcome_enabled, goodbye_enabled, "
            "goodbye_text, has_custom_welcome, has_custom_goodbye, linkremove_enabled, block_media, bot_added_announced) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(chat_id) DO UPDATE SET "
            "welcome_text = excluded.welcome_text, rules_text = excluded.rules_text, antilink = excluded.antilink, "
            "flood_limit = excluded.flood_limit, welcome_enabled = excluded.welcome_enabled, "
            "goodbye_enabled = excluded.goodbye_enabled, goodbye_text = excluded.goodbye_text, "
            "has_custom_welcome = excluded.has_custom_welcome, has_custom_goodbye = excluded.has_custom_goodbye, "
            "linkremove_enabled = excluded.linkremove_enabled, block_media = excluded.block_media, "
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
    s = get_chat_settings(chat_id)
    if s.get("bot_added_announced"):
        return False
    s["bot_added_announced"] = True
    upsert_settings(chat_id, s)
    return True


def get_active_welcome_template(settings: dict) -> str:
    return (
        settings["welcome_text"]
        if settings["has_custom_welcome"] and settings["welcome_text"].strip()
        else DEFAULT_WELCOME
    )


def get_active_goodbye_template(settings: dict) -> str:
    return (
        settings["goodbye_text"]
        if settings["has_custom_goodbye"] and settings["goodbye_text"].strip()
        else DEFAULT_GOODBYE
    )


def add_bad_word(chat_id: int, word: str) -> None:
    clean_word = word.strip().lower()
    if clean_word:
        with DB_LOCK, get_db_connection() as conn:
            conn.execute("INSERT OR IGNORE INTO bad_words (chat_id, word) VALUES (?, ?)", (chat_id, clean_word))
            conn.commit()


def remove_bad_word(chat_id: int, word: str) -> bool:
    clean_word = word.strip().lower()
    with DB_LOCK, get_db_connection() as conn:
        cur = conn.execute("DELETE FROM bad_words WHERE chat_id = ? AND word = ?", (chat_id, clean_word))
        conn.commit()
        return cur.rowcount > 0


def get_bad_words(chat_id: int) -> list[str]:
    with DB_LOCK, get_db_connection() as conn:
        return [
            r[0] for r in conn.execute("SELECT word FROM bad_words WHERE chat_id = ? ORDER BY word", (chat_id,)).fetchall()
        ]


def set_chat_filter(chat_id: int, trigger: str, reply: str) -> None:
    clean_trigger = trigger.strip().lower()
    with DB_LOCK, get_db_connection() as conn:
        conn.execute(
            "INSERT INTO chat_filters (chat_id, trigger_word, reply_text) VALUES (?, ?, ?) "
            "ON CONFLICT(chat_id, trigger_word) DO UPDATE SET reply_text = excluded.reply_text",
            (chat_id, clean_trigger, reply),
        )
        conn.commit()


def get_chat_filters(chat_id: int) -> list[tuple[str, str]]:
    with DB_LOCK, get_db_connection() as conn:
        return [
            (r[0], r[1])
            for r in conn.execute(
                "SELECT trigger_word, reply_text FROM chat_filters WHERE chat_id = ? ORDER BY trigger_word", (chat_id,)
            ).fetchall()
        ]


def delete_chat_filter(chat_id: int, trigger: str) -> bool:
    clean_trigger = trigger.strip().lower()
    with DB_LOCK, get_db_connection() as conn:
        cur = conn.execute("DELETE FROM chat_filters WHERE chat_id = ? AND trigger_word = ?", (chat_id, clean_trigger))
        conn.commit()
        return cur.rowcount > 0


def clear_all_chat_filters(chat_id: int) -> int:
    with DB_LOCK, get_db_connection() as conn:
        cur = conn.execute("DELETE FROM chat_filters WHERE chat_id = ?", (chat_id,))
        conn.commit()
        return cur.rowcount


def get_user_warnings(chat_id: int, user_id: int) -> int:
    with DB_LOCK, get_db_connection() as conn:
        row = conn.execute("SELECT count FROM warnings WHERE chat_id = ? AND user_id = ?", (chat_id, user_id)).fetchone()
        return int(row[0]) if row else 0


def set_user_warnings(chat_id: int, user_id: int, count: int) -> None:
    with DB_LOCK, get_db_connection() as conn:
        conn.execute(
            "INSERT INTO warnings (chat_id, user_id, count) VALUES (?, ?, ?) "
            "ON CONFLICT(chat_id, user_id) DO UPDATE SET count = excluded.count",
            (chat_id, user_id, max(0, count)),
        )
        conn.commit()


async def get_member_status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> str | None:
    if not update.effective_chat or update.effective_chat.type == "private":
        return None
    if update.message and update.message.sender_chat and update.message.sender_chat.id == update.effective_chat.id:
        return "administrator"
    if not update.effective_user:
        return None
    try:
        member = await context.bot.get_chat_member(update.effective_chat.id, update.effective_user.id)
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
    return (await get_member_status(update, context)) == "creator"


async def is_user_admin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    return (await get_member_status(update, context)) in ("administrator", "creator")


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
        return (parts[0].strip(), parts[1].strip()) if len(parts) >= 2 else None
    if len(tokens) < 2:
        return None
    trigger, reply = tokens[0].strip(), " ".join(tokens[1:]).strip()
    return (trigger, reply) if trigger and reply else None


def format_member_message(template: str, member, chat_title: str) -> str:
    name = esc(member.first_name or member.username or "አባል")
    username = esc(f"@{member.username}" if member.username else name)
    return (
        template.replace("{name}", name)
        .replace("{username}", username)
        .replace("{chat_title}", esc(chat_title))
    )


async def send_welcome_for_member(
    context: ContextTypes.DEFAULT_TYPE, chat_id: int, chat_title: str, member, reply_to_message_id: int | None = None
) -> None:
    if not member or member.is_bot:
        return
    remember_user(member)
    s = get_chat_settings(chat_id)
    if not s["welcome_enabled"]:
        return
    now = time.monotonic()
    key = (chat_id, member.id)
    if now - recent_welcomes.get(key, 0.0) < WELCOME_DEDUP_SECONDS:
        return
    recent_welcomes[key] = now
    text = format_member_message(get_active_welcome_template(s), member, chat_title)
    await context.bot.send_message(
        chat_id=chat_id, text=text, parse_mode="HTML", reply_to_message_id=reply_to_message_id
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


async def handle_bot_added_to_group_once(
    context: ContextTypes.DEFAULT_TYPE, chat_id: int, chat_title: str, adder_user=None
) -> None:
    if not mark_bot_added_announced_once(chat_id):
        return
    if adder_user and not adder_user.is_bot:
        remember_user(adder_user)
    msg = (
        f"✨👑 <b>እንኳን ወደ {esc(chat_title)} በደህና መጡ!</b> ⚡💎\n\n"
        "💎 DLS Diamond &amp; Season Pass 🎟️ · 🪙 eFootball Coins · 🔄 Account Exchange\n"
        "🛡️ ለመጀመር <b>/start</b> ይላኩ!"
    )
    await context.bot.send_message(
        chat_id=chat_id,
        text=msg,
        reply_markup=build_group_added_keyboard(context.bot.username),
        parse_mode="HTML",
    )


def get_pre_start_notice_text() -> str:
    return (
        "⚡✨ <b>ፈጣን ማስታወቂያ 💎</b>\n"
        f"ታማኝ አገልግሎት · ፈጣን ማስረከብ · Admin <b>{esc(ADMIN_EXCHANGE_USERNAME)}</b> · Telebirr 📲"
    )


def get_private_start_message_text() -> str:
    return (
        f"{get_pre_start_notice_text()}\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "✨👑 <b>ሰላም! እንኳን በደህና መጡ!</b> ⚡💎\n\n"
        "• 💎✨ <b>DLS:</b> Diamond &amp; Season Pass 🎟️ በታማኝና ፈጣን አገልግሎት\n"
        "• 🪙⚡ <b>eFootball:</b> Coins &amp; Starter Sets በቀጥታ በ Telebirr 📲\n"
        f"• 🔄🛡️ <b>Admin (Exchanging Tools):</b> በታማኝ Admin (<b>{esc(ADMIN_EXCHANGE_USERNAME)}</b>)\n"
        "• 🛡️⚡ <b>Group Tools:</b> ግሩፕዎን ለመጠበቅና ለማስተዳደር ሙሉ ድጋፍ\n\n"
        "🎯 ከታች ካሉት ቁልፎች የሚፈልጉትን ይምረጡ።"
    )


def get_group_start_message_text(chat_title: str, total_started: int) -> str:
    return (
        f"{get_pre_start_notice_text()}\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"✨👑 <b>እንኳን ወደ {esc(chat_title)} በደህና መጡ!</b> ⚡💎\n\n"
        f"• 💎⚡ /start ያሉ አባላት፡ <b>{total_started}</b>\n"
        "• 🛡️✨ ለእገዛ <b>Help</b> ቁልፍን ይጫኑ።"
    )


async def game_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    if update.effective_user:
        remember_user(update.effective_user)
    await update.message.reply_text(
        "⚡💎 <b>የመዝናኛ ጨዋታ</b> ✨🎯\nጨዋታ ይምረጡ፦",
        reply_markup=build_game_lobby_keyboard(context.bot.username),
        parse_mode="HTML",
    )


async def dls_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    if update.effective_user:
        remember_user(update.effective_user)
    await update.message.reply_text(
        "💎✨ <b>DLS</b> ⚡\n• 💎 <b>Diamond</b>\n• 🎟️ <b>Season Pass</b>",
        reply_markup=build_dls_categories_keyboard(),
        parse_mode="HTML",
    )


async def efootball_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    if update.effective_user:
        remember_user(update.effective_user)
    await update.message.reply_text(
        "🪙⚡ <b>eFootball</b> ✨\nጥቅል እና የብር መጠን ይምረጡ፦",
        reply_markup=build_efootball_packages_keyboard(),
        parse_mode="HTML",
    )


async def send_to_user_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    if update.effective_chat.type != "private" and not await is_user_admin(update, context):
        return
    raw = extract_command_text(update.message.text)
    parts = raw.split(maxsplit=1)
    if len(parts) < 2:
        await update.message.reply_text("📩✨ አጠቃቀም፡ /send &lt;@username ወይም ID&gt; &lt;መልእክት&gt;", parse_mode="HTML")
        return
    target_token, msg_body = parts[0].strip(), parts[1].strip()
    target_id: int | None = None
    if target_token.startswith("@"):
        target_id = lookup_user_id_by_username(target_token)
        if target_id is None:
            try:
                c = await context.bot.get_chat(target_token)
                target_id = c.id
            except Exception:
                target_id = None
    else:
        try:
            target_id = int(target_token)
        except ValueError:
            target_id = None
    if not target_id:
        await update.message.reply_text("⚠️✨ ተጠቃሚው አልተገኘም።")
        return
    try:
        await context.bot.send_message(
            chat_id=target_id,
            text=f"📩✨ <b>ከ {esc(ADMIN_EXCHANGE_USERNAME)} የተላከ መልእክት</b> ⚡\n\n{esc(msg_body)}",
            parse_mode="HTML",
        )
        await update.message.reply_text("✅💎 መልእክቱ ተልኳል።")
    except Exception as exc:
        await update.message.reply_text(f"❌⚡ መላክ አልተቻለም፡ {esc(exc)}")


async def broadcast_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    if update.effective_chat.type != "private" and not await is_user_admin(update, context):
        return
    body = extract_command_text(update.message.text)
    if not body:
        await update.message.reply_text("📢✨ አጠቃቀም፡ /broadcast &lt;መልእክት&gt;", parse_mode="HTML")
        return
    chat_ids = get_known_chat_ids()
    if update.effective_chat.type != "private" and update.effective_chat.id not in chat_ids:
        chat_ids.append(update.effective_chat.id)
    sent_count = 0
    for cid in chat_ids:
        try:
            await context.bot.send_message(
                chat_id=cid,
                text=f"📢⚡ <b>ማስታወቂያ ✨</b>\n\n{esc(body)}",
                parse_mode="HTML",
            )
            sent_count += 1
        except Exception:
            pass
    await update.message.reply_text(f"📢💎 በ <b>{sent_count}</b> ግሩፖች ተልኳል።", parse_mode="HTML")


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_user or not update.effective_chat:
        return
    remember_user(update.effective_user)
    if update.effective_chat.type != "private":
        remember_chat(update.effective_chat)

    is_private = update.effective_chat.type == "private"
    if is_private and context.args and context.args[0].lower() == "football":
        await _prompt_football_language_in_private(
            context=context, user_id=update.effective_user.id, source_message=update.message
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
            text=f"⚡💎 <b>{esc(chat_title)}</b> ውስጥ <b>{total_started}</b> አባላት /start ብለዋል! ✨🔥",
            parse_mode="HTML",
        )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    if update.effective_user:
        remember_user(update.effective_user)
    await update.message.reply_text(
        "🛡️✨ <b>Help Menu</b> ⚡",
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

    if data == "shop_pay_menu":
        await query.answer()
        context.user_data["awaiting_payment_ss"] = None
        await query.edit_message_text(
            "💳💎 <b>Payment</b> ✨⚡\n\n"
            "የሚፈልጉትን ምርጫ ይምረጡ፦\n"
            "• 💎✨ <b>DLS</b> (Diamond &amp; Season Pass 🎟️)\n"
            "• 🪙⚡ <b>eFootball</b> (Coins &amp; Starter Sets)",
            reply_markup=build_payment_menu_keyboard(),
            parse_mode="HTML",
        )
        return

    if data == "shop_share_view":
        await query.answer()
        await query.edit_message_text(
            f"📤✨ <b>Share this bot</b> ⚡💎\n\n{build_share_bot_invite_message(context.bot.username)}",
            reply_markup=build_share_bot_keyboard(context.bot.username),
            parse_mode="HTML",
        )
        return

    if data == "shop_ex_info":
        await query.answer()
        await query.edit_message_text(
            "🔄💎 <b>Admin (Exchanging Tools)</b> ✨⚡\n\n"
            f"የ <b>DLS</b> ወይም <b>eFootball</b> አካውንትዎን ከሰው ጋር በአስተማማኝ ሁኔታ እንደ <b>Admin</b> "
            f"ሆኖ ለማቀያየር (Exchange) <b>{esc(ADMIN_EXCHANGE_USERNAME)}</b> ያነጋግሩ።\n\n"
            f"🛡️👑 የታመነ Admin፡ <b>{esc(ADMIN_EXCHANGE_USERNAME)}</b>",
            reply_markup=build_exchange_info_keyboard(),
            parse_mode="HTML",
        )
        return

    if data.startswith("shop_pay_acc:"):
        await query.answer()
        acc_type = data.split(":", 1)[1]
        if acc_type == "dls":
            await query.edit_message_text(
                "💎✨ <b>DLS</b> ⚡\n• 💎 <b>Diamond</b>\n• 🎟️ <b>Season Pass</b>",
                reply_markup=build_dls_categories_keyboard(),
                parse_mode="HTML",
            )
        elif acc_type == "efootball":
            await query.edit_message_text(
                "🪙⚡ <b>eFootball</b> ✨\nጥቅል እና የብር መጠን ይምረጡ፦",
                reply_markup=build_efootball_packages_keyboard(),
                parse_mode="HTML",
            )
        return

    if data.startswith("shop_dls_cat:"):
        await query.answer()
        cat = data.split(":", 1)[1]
        if cat == "diamond":
            await query.edit_message_text(
                "💎✨ <b>DLS Diamond</b> ⚡\nየሚፈልጉትን ጥቅል ይምረጡ፦",
                reply_markup=build_dls_diamond_keyboard(),
                parse_mode="HTML",
            )
        elif cat == "seasonpass":
            await query.edit_message_text(
                "🎟️⚡ <b>DLS Season Pass</b> ✨\nየሚፈልጉትን Pass ይምረጡ፦",
                reply_markup=build_dls_season_pass_keyboard(),
                parse_mode="HTML",
            )
        return

    if data.startswith("shop_pkg:"):
        await query.answer()
        pkg_code = data.split(":", 1)[1]
        pkg_info = ALL_TOPUP_PACKAGES.get(pkg_code)
        if not pkg_info:
            return
        label, birr = pkg_info
        back_cb = (
            "shop_dls_cat:diamond"
            if pkg_code.startswith("dls_dia_")
            else ("shop_dls_cat:seasonpass" if pkg_code.startswith("dls_sp_") else "shop_pay_acc:efootball")
        )
        await query.edit_message_text(
            f"💎⚡ <b>{esc(label)}</b> ✨\n"
            f"💵💰 ዋጋ፡ <b>{esc(birr)} ብር</b>\n"
            f"🛡️👑 አገልግሎት፡ ፈጣንና አስተማማኝ (<b>{esc(ADMIN_EXCHANGE_USERNAME)}</b>)\n\n"
            f"በ <b>{esc(birr)} ብር</b> ይገዛሉ?",
            reply_markup=build_yes_no_buy_keyboard(pkg_code, back_cb),
            parse_mode="HTML",
        )
        return

    if data.startswith("shop_buy_yes:"):
        await query.answer()
        pkg_code = data.split(":", 1)[1]
        pkg_info = ALL_TOPUP_PACKAGES.get(pkg_code)
        label, birr = pkg_info if pkg_info else (pkg_code, "—")
        context.user_data["awaiting_payment_ss"] = pkg_code

        pay_text = (
            f"📲⚡ <b>Telebirr ክፍያ</b> 💎✨\n\n"
            f"• 🎯 ጥቅል፡ <b>{esc(label)}</b>\n"
            f"• 💰 የሚገባ የብር መጠን፡ <b>{esc(birr)} ብር</b>\n"
            f"• 📲 Telebirr ቁጥር፡ <code>{esc(TELEBIRR_PHONE)}</code>\n"
            f"• 🛡️👑 ማረጋገጫ Admin፡ <b>{esc(ADMIN_EXCHANGE_USERNAME)}</b>\n\n"
            f"ቁጥሩን Copy አድርገው በ Telebirr <b>{esc(birr)} ብር</b> ካስገቡ በኋላ <b>Screenshot 🧾</b> እዚህ ይላኩ። "
            "ክፍያዎ ሲረጋገጥ ወዲያውኑ በታማኝነት እናስረክባለን።"
        )
        await query.edit_message_text(pay_text, parse_mode="HTML")
        return

    if data.startswith("shop_buy_no:"):
        await query.answer()
        context.user_data["awaiting_payment_ss"] = None
        await query.edit_message_text(
            "✨⚡ ግዢው ተሰርዟል።",
            reply_markup=build_start_keyboard(context.bot.username, is_private=is_private),
            parse_mode="HTML",
        )
        return

    if data == "game_lobby":
        await query.answer()
        await query.edit_message_text(
            "⚡💎 <b>የመዝናኛ ጨዋታ</b> ✨🎯",
            reply_markup=build_game_lobby_keyboard(context.bot.username),
            parse_mode="HTML",
        )
        return

    if data == "game_open:football":
        if not is_private:
            link = _private_football_deeplink(context.bot.username)
            await query.answer("🔒⚡ በግል (Private) ብቻ ይሰራል!", show_alert=True)
            if link:
                await context.bot.send_message(
                    chat_id=query.message.chat_id,
                    text="🔒⚡ በግል (Private) ብቻ ይሰራል።",
                    reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(text="🔒⚡ በግል ክፈት", url=link)]]),
                    parse_mode="HTML",
                )
            return
        await query.answer()
        await _prompt_football_language_in_private(context=context, user_id=user_id)
        return

    if data.startswith("game_fblang:"):
        if not is_private:
            await query.answer("🔒⚡ በግል (Private) ብቻ ይሰራል።", show_alert=True)
            return
        await query.answer()
        lang_code = data.split(":", 1)[1]
        user_football_lang[user_id] = lang_code
        prompt = "Choose difficulty level:" if lang_code == "en" else "የጨዋታውን ደረጃ ይምረጡ፦"
        await query.edit_message_text(
            f"⚡💎 <b>Football Quiz (10s)</b> ✨\n{esc(prompt)}",
            reply_markup=build_football_difficulty_keyboard(lang_code),
            parse_mode="HTML",
        )
        return

    if data.startswith("game_fbdiff:"):
        if not is_private:
            await query.answer("🔒⚡ በግል (Private) ብቻ ይሰራል።", show_alert=True)
            return
        await query.answer()
        diff_code = data.split(":", 1)[1]
        lang_code = user_football_lang.get(user_id, "am")
        await _launch_private_football_game(
            context=context, user_id=user_id, lang=lang_code, difficulty=diff_code
        )
        return

    if data.startswith("game_fb:"):
        if not is_private:
            await query.answer("🔒⚡ በግል (Private) ብቻ ይሰራል።", show_alert=True)
            return
        await query.answer()
        _, tok_str, c_str = data.split(":", 2)
        tok_val, chosen_idx = int(tok_str), int(c_str)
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
                f"✅💎 <b>Correct!</b> <b>{correct_ans}</b>"
                if session.get("lang") == "en"
                else f"✅💎 <b>ትክክል!</b> <b>{correct_ans}</b>"
            )
        else:
            banner = (
                f"❌⚡ <b>Wrong!</b> <b>{correct_ans}</b>"
                if session.get("lang") == "en"
                else f"❌⚡ <b>ስህተት!</b> <b>{correct_ans}</b>"
            )
        await _update_football_message(
            context,
            session,
            _format_football_text(session, status_banner=banner, chosen_idx=chosen_idx, reveal_result=True),
            build_football_keyboard(session, chosen_idx=chosen_idx, locked=True),
        )
        await asyncio.sleep(1.0)
        current = user_football_session.get(user_id)
        if current is session and not current.get("finished"):
            await _advance_to_next_football_step(user_id, session, context)
        return

    await query.answer()

    if data == "game_open:dice":
        await query.edit_message_text(
            "🎲⚡ <b>ዕድል ቁጥር (1–10)</b> ✨", reply_markup=build_dice_keyboard(), parse_mode="HTML"
        )
        return

    if data.startswith("game_dice:"):
        guess = int(data.split(":", 1)[1])
        bot_num = random.randint(1, 10)
        outcome = "🎉💎 <b>ትክክል!</b>" if guess == bot_num else f"⚡ የቦቱ ቁጥር <b>{bot_num}</b> ነበር።"
        await query.edit_message_text(
            f"🎲⚡ <b>{guess}</b> vs <b>{bot_num}</b>\n\n{outcome}",
            reply_markup=build_dice_keyboard(),
            parse_mode="HTML",
        )
        return

    if data == "game_open:rps":
        await query.edit_message_text("✊✋✌️✨ <b>RPS</b>", reply_markup=build_rps_keyboard(), parse_mode="HTML")
        return

    if data.startswith("game_rps:"):
        user_choice = data.split(":", 1)[1]
        bot_choice = random.choice(["rock", "paper", "scissors"])
        labels = {"rock": "✊⚡", "paper": "✋💎", "scissors": "✌️✨"}
        if user_choice == bot_choice:
            verdict = "🤝✨ <b>Draw!</b>"
        elif (
            (user_choice == "rock" and bot_choice == "scissors")
            or (user_choice == "paper" and bot_choice == "rock")
            or (user_choice == "scissors" and bot_choice == "paper")
        ):
            verdict = "🏆💎 <b>አሸነፉ!</b>"
        else:
            verdict = "⚡🔥 <b>ቦቱ አሸነፈ!</b>"
        await query.edit_message_text(
            f"{labels[user_choice]} vs {labels[bot_choice]}\n\n{verdict}",
            reply_markup=build_rps_keyboard(),
            parse_mode="HTML",
        )
        return

    if data == "game_open:quiz":
        session = get_quiz_session(user_id)
        session["lang"] = None
        session["grade"] = None
        await query.edit_message_text(
            "💎⚡ <b>Quiz Language</b> ✨", reply_markup=build_quiz_lang_keyboard(), parse_mode="HTML"
        )
        return

    if data.startswith("game_qlang:"):
        lang_code = data.split(":", 1)[1]
        session = get_quiz_session(user_id)
        session["lang"] = lang_code
        session["grade"] = None
        await query.edit_message_text(
            "💎⚡ <b>Grade (1–12)</b> ✨", reply_markup=build_quiz_grade_keyboard(lang_code), parse_mode="HTML"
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
        await query.edit_message_text(
            f"💎⚡ <b>Quiz ({state['round_answered'] + 1}/{QUIZ_ROUND_LENGTH})</b> ✨\n\n<b>{esc(question)}</b>",
            reply_markup=build_quiz_keyboard(q_idx, choices),
            parse_mode="HTML",
        )
        return

    if data == "game_quiz_restart":
        session = get_quiz_session(user_id)
        lang_code = session.get("lang") or "am"
        grade_num = session.get("grade") or 1
        get_or_create_daily_quiz(user_id, start_new_round=True)
        q_idx, question, choices = pick_random_question_for_user(user_id, lang_code, grade_num)
        await query.edit_message_text(
            f"💎⚡ <b>Quiz (1/{QUIZ_ROUND_LENGTH})</b> ✨\n\n<b>{esc(question)}</b>",
            reply_markup=build_quiz_keyboard(q_idx, choices),
            parse_mode="HTML",
        )
        return

    if data.startswith("game_quiz:"):
        _, q_str, c_str = data.split(":", 2)
        q_idx, c_idx = int(q_str), int(c_str)
        q_lang, q_grade, _, choices, correct_idx = QUIZ_BANK[q_idx]
        is_correct = c_idx == correct_idx
        state = get_or_create_daily_quiz(user_id)
        state["round_answered"] += 1
        state["daily_answered"] += 1
        if is_correct:
            state["round_correct"] += 1
            state["daily_correct"] += 1
        correct_ans_esc = esc(choices[correct_idx])
        result_line = f"✅💎 <b>{correct_ans_esc}</b>" if is_correct else f"❌⚡ <b>{correct_ans_esc}</b>"
        if state["round_answered"] >= QUIZ_ROUND_LENGTH:
            state["completed_round"] = True
            await query.edit_message_text(
                f"{result_line}\n\n🏁✨ <b>{state['round_correct']}/{QUIZ_ROUND_LENGTH}</b>",
                reply_markup=build_quiz_finished_keyboard(),
                parse_mode="HTML",
            )
            return
        session = get_quiz_session(user_id)
        next_idx, next_q, next_choices = pick_random_question_for_user(
            user_id, session.get("lang") or q_lang, session.get("grade") or q_grade
        )
        await query.edit_message_text(
            f"{result_line}\n\n💎⚡ <b>{state['round_answered'] + 1}/{QUIZ_ROUND_LENGTH}</b>\n<b>{esc(next_q)}</b>",
            reply_markup=build_quiz_keyboard(next_idx, next_choices),
            parse_mode="HTML",
        )
        return

    if data == "start_back_main":
        await query.edit_message_text(
            get_private_start_message_text()
            if is_private
            else get_group_start_message_text(
                query.message.chat.title or "ግሩፑ", len(group_start_users[query.message.chat_id])
            ),
            reply_markup=build_start_keyboard(context.bot.username, is_private=is_private),
            parse_mode="HTML",
        )
        return

    if data == "help_back":
        await query.edit_message_text(
            "🛡️✨ <b>Help Menu</b> ⚡", reply_markup=build_main_help_keyboard(), parse_mode="HTML"
        )
        return

    if data.startswith("help_mod:"):
        mod_key = data.split(":", 1)[1]
        if mod_key in HELP_MODULES:
            await query.edit_message_text(
                HELP_MODULES[mod_key][1], reply_markup=build_module_keyboard(mod_key), parse_mode="HTML"
            )


async def linkremove_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if (
        update.message
        and update.effective_chat
        and update.effective_chat.type != "private"
        and await is_user_owner(update, context)
    ):
        update_single_setting(update.effective_chat.id, "linkremove_enabled", True)
        await update.message.reply_text("🛡️⚡ Link Remove ON ✨", parse_mode="HTML")


async def unlinkremove_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if (
        update.message
        and update.effective_chat
        and update.effective_chat.type != "private"
        and await is_user_owner(update, context)
    ):
        update_single_setting(update.effective_chat.id, "linkremove_enabled", False)
        await update.message.reply_text("🛡️⚡ Link Remove OFF ✨", parse_mode="HTML")


async def setwelcome_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if (
        update.message
        and update.effective_chat
        and update.effective_chat.type != "private"
        and await is_user_admin(update, context)
    ):
        txt = extract_command_text(update.message.text)
        if txt:
            s = get_chat_settings(update.effective_chat.id)
            s["welcome_text"], s["has_custom_welcome"] = txt, True
            upsert_settings(update.effective_chat.id, s)
            await update.message.reply_text("✨💎 Welcome saved")


async def resetwelcome_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if (
        update.message
        and update.effective_chat
        and update.effective_chat.type != "private"
        and await is_user_admin(update, context)
    ):
        s = get_chat_settings(update.effective_chat.id)
        s["welcome_text"], s["has_custom_welcome"] = DEFAULT_WELCOME, False
        upsert_settings(update.effective_chat.id, s)
        await update.message.reply_text("✨⚡ Welcome reset")


async def setgoodbye_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if (
        update.message
        and update.effective_chat
        and update.effective_chat.type != "private"
        and await is_user_admin(update, context)
    ):
        txt = extract_command_text(update.message.text)
        if txt:
            s = get_chat_settings(update.effective_chat.id)
            s["goodbye_text"], s["has_custom_goodbye"] = txt, True
            upsert_settings(update.effective_chat.id, s)
            await update.message.reply_text("✨💎 Goodbye saved")


async def resetgoodbye_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if (
        update.message
        and update.effective_chat
        and update.effective_chat.type != "private"
        and await is_user_admin(update, context)
    ):
        s = get_chat_settings(update.effective_chat.id)
        s["goodbye_text"], s["has_custom_goodbye"] = DEFAULT_GOODBYE, False
        upsert_settings(update.effective_chat.id, s)
        await update.message.reply_text("✨⚡ Goodbye reset")


async def welcome_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if (
        update.message
        and update.effective_chat
        and update.effective_chat.type != "private"
        and await is_user_admin(update, context)
    ):
        if context.args and context.args[0].lower() in ("on", "off", "yes", "no"):
            enabled = context.args[0].lower() in ("on", "yes")
            update_single_setting(update.effective_chat.id, "welcome_enabled", enabled)
            await update.message.reply_text(f"✨💎 Welcome {'ON' if enabled else 'OFF'}")


async def goodbye_toggle_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if (
        update.message
        and update.effective_chat
        and update.effective_chat.type != "private"
        and await is_user_admin(update, context)
    ):
        if context.args and context.args[0].lower() in ("on", "off", "yes", "no"):
            enabled = context.args[0].lower() in ("on", "yes")
            update_single_setting(update.effective_chat.id, "goodbye_enabled", enabled)
            await update.message.reply_text(f"✨💎 Goodbye {'ON' if enabled else 'OFF'}")


async def setrules_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if (
        update.message
        and update.effective_chat
        and update.effective_chat.type != "private"
        and await is_user_admin(update, context)
    ):
        txt = extract_command_text(update.message.text)
        if txt:
            update_single_setting(update.effective_chat.id, "rules_text", txt)
            await update.message.reply_text("🛡️💎 Rules updated")


async def rules_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message and update.effective_chat:
        await update.message.reply_text(get_chat_settings(update.effective_chat.id)["rules_text"], parse_mode="HTML")


async def welcome_new_member(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.message.new_chat_members or not update.effective_chat:
        return
    remember_chat(update.effective_chat)
    for member in update.message.new_chat_members:
        if member.id == context.bot.id:
            await handle_bot_added_to_group_once(
                context, update.effective_chat.id, update.effective_chat.title or "ግሩፑ", update.message.from_user
            )
        else:
            await send_welcome_for_member(
                context,
                update.effective_chat.id,
                update.effective_chat.title or "ግሩፑ",
                member,
                update.message.message_id,
            )


async def chat_member_join_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    cmu = update.chat_member
    if not cmu or not cmu.chat:
        return
    remember_chat(cmu.chat)
    if _is_bot_added_to_group(cmu, context.bot.id):
        await handle_bot_added_to_group_once(context, cmu.chat.id, cmu.chat.title or "ግሩፑ", cmu.from_user)
    elif _is_joining_member(cmu):
        await send_welcome_for_member(context, cmu.chat.id, cmu.chat.title or "ግሩፑ", cmu.new_chat_member.user)


async def goodbye_left_member(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.message.left_chat_member or not update.effective_chat:
        return
    member = update.message.left_chat_member
    if member.is_bot:
        return
    s = get_chat_settings(update.effective_chat.id)
    if s["goodbye_enabled"]:
        await update.message.reply_text(
            format_member_message(get_active_goodbye_template(s), member, update.effective_chat.title or "ግሩፑ"),
            parse_mode="HTML",
        )


async def filter_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message and update.effective_chat and await is_user_admin(update, context):
        parsed = parse_filter_args(extract_command_text(update.message.text))
        if parsed:
            set_chat_filter(update.effective_chat.id, parsed[0], parsed[1])
            await update.message.reply_text("⚡💎 Filter saved")


async def filters_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message and update.effective_chat:
        items = get_chat_filters(update.effective_chat.id)
        await update.message.reply_text(
            "\n".join(f"•⚡ <code>{esc(t)}</code> → {esc(r)}" for t, r in items) or "⚡✨ None", parse_mode="HTML"
        )


async def stop_filter_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message and update.effective_chat and await is_user_admin(update, context):
        trig = extract_command_text(update.message.text)
        if trig and delete_chat_filter(update.effective_chat.id, trig):
            await update.message.reply_text("⚡✨ Filter removed")


async def stopall_filters_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message and update.effective_chat and await is_user_admin(update, context):
        removed = clear_all_chat_filters(update.effective_chat.id)
        await update.message.reply_text(f"⚡💎 {removed} removed")


async def antilink_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if (
        update.message
        and update.effective_chat
        and await is_user_admin(update, context)
        and context.args
        and context.args[0].lower() in ("on", "off")
    ):
        enabled = context.args[0].lower() == "on"
        update_single_setting(update.effective_chat.id, "antilink", enabled)
        await update.message.reply_text(f"🛡️⚡ Anti-Link {'ON' if enabled else 'OFF'}")


async def setflood_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message and update.effective_chat and await is_user_admin(update, context) and context.args:
        try:
            limit = max(0, int(context.args[0]))
            update_single_setting(update.effective_chat.id, "flood_limit", limit)
            await update.message.reply_text(f"⚡💎 Flood: {limit}")
        except ValueError:
            pass


async def addword_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message and update.effective_chat and await is_user_admin(update, context):
        w = extract_command_text(update.message.text)
        if w:
            add_bad_word(update.effective_chat.id, w)
            await update.message.reply_text("🛡️💎 Added")


async def delword_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message and update.effective_chat and await is_user_admin(update, context):
        w = extract_command_text(update.message.text)
        if w and remove_bad_word(update.effective_chat.id, w):
            await update.message.reply_text("🛡️✨ Removed")


async def words_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message and update.effective_chat:
        words = get_bad_words(update.effective_chat.id)
        await update.message.reply_text("\n".join(f"•🛡️ <code>{esc(w)}</code>" for w in words) or "🛡️✨ Empty", parse_mode="HTML")


async def info_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message and update.effective_chat:
        target = (
            update.message.reply_to_message.from_user
            if update.message.reply_to_message and update.message.reply_to_message.from_user
            else update.effective_user
        )
        if target:
            warns = get_user_warnings(update.effective_chat.id, target.id)
            await update.message.reply_text(
                f"💎👑 <b>{esc(target.first_name)}</b> | <code>{target.id}</code> | ⚠️ {warns}/{MAX_WARNINGS}",
                parse_mode="HTML",
            )


async def ban_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if (
        update.message
        and update.effective_chat
        and await is_user_admin(update, context)
        and update.message.reply_to_message
        and update.message.reply_to_message.from_user
    ):
        u = update.message.reply_to_message.from_user
        await context.bot.ban_chat_member(update.effective_chat.id, u.id)
        await update.message.reply_text(f"🛡️⚡ {esc(u.first_name)} banned", parse_mode="HTML")


async def tban_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if (
        update.message
        and update.effective_chat
        and await is_user_admin(update, context)
        and update.message.reply_to_message
        and update.message.reply_to_message.from_user
        and context.args
    ):
        mins = max(1, int(context.args[0]))
        u = update.message.reply_to_message.from_user
        await context.bot.ban_chat_member(
            update.effective_chat.id, u.id, until_date=datetime.now(timezone.utc) + timedelta(minutes=mins)
        )
        await update.message.reply_text(f"🛡️⚡ {esc(u.first_name)} ({mins}m)", parse_mode="HTML")


async def kick_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if (
        update.message
        and update.effective_chat
        and await is_user_admin(update, context)
        and update.message.reply_to_message
        and update.message.reply_to_message.from_user
    ):
        u = update.message.reply_to_message.from_user
        await context.bot.ban_chat_member(update.effective_chat.id, u.id)
        await context.bot.unban_chat_member(update.effective_chat.id, u.id)
        await update.message.reply_text(f"🛡️⚡ {esc(u.first_name)} kicked", parse_mode="HTML")


async def unban_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message and update.effective_chat and await is_user_admin(update, context):
        user_id = None
        if context.args:
            arg = context.args[0].strip()
            user_id = lookup_user_id_by_username(arg) if arg.startswith("@") else (int(arg) if arg.isdigit() else None)
        elif update.message.reply_to_message and update.message.reply_to_message.from_user:
            user_id = update.message.reply_to_message.from_user.id
        if user_id:
            await context.bot.unban_chat_member(update.effective_chat.id, user_id)
            set_user_warnings(update.effective_chat.id, user_id, 0)
            await update.message.reply_text("🛡️💎 Unbanned")


async def warn_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if (
        update.message
        and update.effective_chat
        and await is_user_admin(update, context)
        and update.message.reply_to_message
        and update.message.reply_to_message.from_user
    ):
        u = update.message.reply_to_message.from_user
        count = get_user_warnings(update.effective_chat.id, u.id) + 1
        if count >= MAX_WARNINGS:
            await context.bot.ban_chat_member(update.effective_chat.id, u.id)
            set_user_warnings(update.effective_chat.id, u.id, 0)
            await update.message.reply_text(f"🛡️⚡ {esc(u.first_name)} banned", parse_mode="HTML")
        else:
            set_user_warnings(update.effective_chat.id, u.id, count)
            await update.message.reply_text(f"⚠️⚡ {esc(u.first_name)} ({count}/{MAX_WARNINGS})", parse_mode="HTML")


async def unwarn_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if (
        update.message
        and update.effective_chat
        and await is_user_admin(update, context)
        and update.message.reply_to_message
        and update.message.reply_to_message.from_user
    ):
        set_user_warnings(update.effective_chat.id, update.message.reply_to_message.from_user.id, 0)
        await update.message.reply_text("🛡️💎 Cleared")


async def mute_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if (
        update.message
        and update.effective_chat
        and await is_user_admin(update, context)
        and update.message.reply_to_message
        and update.message.reply_to_message.from_user
    ):
        mins = int(context.args[0]) if context.args and context.args[0].isdigit() else 60
        u = update.message.reply_to_message.from_user
        await context.bot.restrict_chat_member(
            update.effective_chat.id,
            u.id,
            permissions=ChatPermissions(can_send_messages=False),
            until_date=datetime.now(timezone.utc) + timedelta(minutes=mins),
        )
        await update.message.reply_text(f"🛡️⚡ {esc(u.first_name)} muted", parse_mode="HTML")


async def unmute_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if (
        update.message
        and update.effective_chat
        and await is_user_admin(update, context)
        and update.message.reply_to_message
        and update.message.reply_to_message.from_user
    ):
        u = update.message.reply_to_message.from_user
        await context.bot.restrict_chat_member(
            update.effective_chat.id,
            u.id,
            permissions=ChatPermissions(can_send_messages=True, can_send_photos=True, can_send_videos=True),
        )
        await update.message.reply_text(f"🛡️💎 {esc(u.first_name)} unmuted", parse_mode="HTML")


async def lock_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message and update.effective_chat and await is_user_admin(update, context):
        await context.bot.set_chat_permissions(update.effective_chat.id, ChatPermissions(can_send_messages=False))
        await update.message.reply_text("🔒⚡ Locked")


async def unlock_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message and update.effective_chat and await is_user_admin(update, context):
        await context.bot.set_chat_permissions(
            update.effective_chat.id,
            ChatPermissions(can_send_messages=True, can_send_photos=True, can_send_videos=True),
        )
        await update.message.reply_text("🔓💎 Unlocked")


async def slowmode_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message and update.effective_chat and await is_user_admin(update, context) and context.args:
        sec = 0 if context.args[0].lower() in ("off", "0") else max(0, int(context.args[0]))
        await context.bot.set_chat_slow_mode_delay(update.effective_chat.id, sec)
        await update.message.reply_text(f"⚡💎 Slowmode: {sec}s")


async def pin_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message and update.effective_chat and await is_user_admin(update, context) and update.message.reply_to_message:
        await context.bot.pin_chat_message(
            update.effective_chat.id, update.message.reply_to_message.message_id, disable_notification=True
        )
        await update.message.reply_text("📌💎 Pinned")


async def unpin_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message and update.effective_chat and await is_user_admin(update, context):
        await context.bot.unpin_chat_message(update.effective_chat.id)
        await update.message.reply_text("📍⚡ Unpinned")


async def purge_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message and update.effective_chat and await is_user_admin(update, context) and update.message.reply_to_message:
        for mid in range(update.message.reply_to_message.message_id, update.message.message_id + 1):
            try:
                await context.bot.delete_message(update.effective_chat.id, mid)
            except Exception:
                pass


async def _issue_instant_warning_and_delete(
    update: Update, context: ContextTypes.DEFAULT_TYPE, notice_text: str
) -> None:
    msg, chat, user = update.message, update.effective_chat, update.effective_user
    if not msg or not chat:
        return
    try:
        await msg.delete()
    except Exception:
        pass
    if not user:
        return
    count = get_user_warnings(chat.id, user.id) + 1
    if count >= MAX_WARNINGS:
        await context.bot.ban_chat_member(chat.id, user.id)
        set_user_warnings(chat.id, user.id, 0)
        await context.bot.send_message(chat.id, f"🛡️⚡ {esc(user.first_name)} banned", parse_mode="HTML")
    else:
        set_user_warnings(chat.id, user.id, count)
        await context.bot.send_message(chat.id, f"{notice_text}\n⚠️⚡ ({count}/{MAX_WARNINGS})", parse_mode="HTML")


async def message_guard_filter(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    if update.effective_user:
        remember_user(update.effective_user)
    if update.effective_chat.type != "private":
        remember_chat(update.effective_chat)

    text = update.message.text or update.message.caption or ""

    if update.effective_chat.type == "private":
        pending_pkg = context.user_data.get("awaiting_payment_ss")
        if pending_pkg:
            pkg_info = ALL_TOPUP_PACKAGES.get(pending_pkg)
            label, birr = pkg_info if pkg_info else (pending_pkg, "—")
            if update.message.photo or update.message.document:
                context.user_data["awaiting_payment_ss"] = None
                sender = update.effective_user
                sender_info = (
                    f"@{sender.username}" if sender and sender.username else str(sender.id if sender else "")
                )
                try:
                    await context.bot.send_message(
                        chat_id=ADMIN_EXCHANGE_USERNAME,
                        text=f"🧾💎 <b>Screenshot ({esc(label)} — {esc(birr)} ብር)</b>\n• ከ፡ {esc(sender_info)}",
                        parse_mode="HTML",
                    )
                    await update.message.forward(chat_id=ADMIN_EXCHANGE_USERNAME)
                except Exception as exc:
                    logging.warning(f"Forward payment proof failed: {exc}")

                await update.message.reply_text(
                    f"🧾💎 የ <b>{esc(birr)} ብር</b> Screenshot ለ <b>{esc(ADMIN_EXCHANGE_USERNAME)}</b> ተልኳል። ✨⚡\n"
                    "ክፍያዎ ሲረጋገጥ ወዲያውኑ በታማኝነት እናስረክባለን።",
                    parse_mode="HTML",
                )
            else:
                await update.message.reply_text(
                    f"📲⚡ እባክዎን የ <b>{esc(birr)} ብር</b> Telebirr <b>Screenshot 🧾</b> ይላኩ።",
                    parse_mode="HTML",
                )
            return
        return

    is_admin = await is_user_admin(update, context)
    s = get_chat_settings(update.effective_chat.id)
    bad_words = get_bad_words(update.effective_chat.id)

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
                    await context.bot.restrict_chat_member(
                        update.effective_chat.id,
                        update.effective_user.id,
                        permissions=ChatPermissions(can_send_messages=False),
                        until_date=datetime.now(timezone.utc) + timedelta(minutes=2),
                    )
                except Exception:
                    pass
                return

        if text:
            lower_text = text.lower()
            if s["linkremove_enabled"]:
                if LINK_PATTERN.search(text):
                    await _issue_instant_warning_and_delete(
                        update, context, f"🛡️⚡ <b>{user_name_esc}</b> ሊንክ ክልክል ነው።"
                    )
                    return
                if BILGINA_LONKO_PATTERN.search(text):
                    await _issue_instant_warning_and_delete(
                        update, context, f"🛡️⚡ <b>{user_name_esc}</b> ብልግና/Lonko ክልክል ነው።"
                    )
                    return
            if LINK_PATTERN.search(text) and s["antilink"]:
                try:
                    await update.message.delete()
                except Exception:
                    pass
                return
            for word in bad_words:
                if word in lower_text:
                    await _issue_instant_warning_and_delete(
                        update, context, f"🛡️⚡ <b>{user_name_esc}</b> ክልክል ቃል።"
                    )
                    return

    if text:
        lower_text = text.lower()
        for trigger_word, reply_text in get_chat_filters(update.effective_chat.id):
            if trigger_word in lower_text:
                await update.message.reply_text(reply_text)
                return

        bot_username_lower = (_resolved_bot_username(context.bot.username)).lower()
        replied_to_bot = bool(
            update.message.reply_to_message
            and update.message.reply_to_message.from_user
            and update.message.reply_to_message.from_user.id == context.bot.id
        )
        mentioned_bot = bool(bot_username_lower and f"@{bot_username_lower}" in lower_text)
        looks_like_question = "?" in text or "？" in text or any(
            q_word in lower_text
            for q_word in ("ምንድን", "ማነው", "ማናት", "እንዴት", "ለምን", "ስንት", "የት", "what", "who", "how", "why")
        )
        if replied_to_bot or mentioned_bot or looks_like_question:
            sender_name = update.effective_user.first_name if update.effective_user else None
            ai_reply = await generate_group_ai_reply(text, sender_name=sender_name)
            await update.message.reply_text(ai_reply, parse_mode="HTML")


async def post_init(application) -> None:
    try:
        await application.bot.set_my_commands(
            [
                BotCommand("start", "ጀምር"),
                BotCommand("help", "እገዛ"),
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
    app = ApplicationBuilder().token(BOT_TOKEN).request(request).post_init(post_init).build()

    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("game", game_command))
    app.add_handler(CommandHandler("dls", dls_command))
    app.add_handler(CommandHandler("efootball", efootball_command))
    app.add_handler(CommandHandler("send", send_to_user_command))
    app.add_handler(CommandHandler("broadcast", broadcast_command))
    app.add_handler(CallbackQueryHandler(help_callback_handler, pattern=r"^(help_|start_|game_|shop_)"))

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
    app.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, welcome_new_member))
    app.add_handler(MessageHandler(filters.StatusUpdate.LEFT_CHAT_MEMBER, goodbye_left_member))
    app.add_handler(
        MessageHandler(
            (filters.TEXT | filters.CAPTION | filters.PHOTO | filters.VIDEO | filters.Document.ALL) & ~filters.COMMAND,
            message_guard_filter,
        )
    )
    return app


def main() -> None:
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN environment variable is missing.")
    init_db()
    start_keep_alive_server()

    backoff = 5
    while True:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            app = build_app()
            logging.info("24/7 Group Bot is running...")
            app.run_polling(
                allowed_updates=Update.ALL_TYPES,
                drop_pending_updates=False,
                stop_signals=None,
            )
            backoff = 5
        except Conflict as exc:
            logging.warning(f"Another bot instance is polling ({exc}). Retrying in {backoff * 2}s...")
            time.sleep(min(backoff * 2, 60))
        except (TimedOut, NetworkError) as exc:
            logging.warning(f"Network/timeout error ({exc}). Retrying in {backoff}s...")
            time.sleep(backoff)
            backoff = min(backoff * 2, 60)
        except Exception as exc:
            logging.error(f"Unexpected error ({exc}). Retrying in {backoff}s...")
            time.sleep(backoff)
            backoff = min(backoff * 2, 60)
        finally:
            try:
                loop.close()
            except Exception:
                pass


if __name__ == "__main__":
    main()
