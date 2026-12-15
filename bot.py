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

# DLS Diamond packages (💎 -> ETB)
DLS_DIAMOND_PACKAGES: dict[str, tuple[str, str]] = {
    "dls_dia_100": ("100 💎 (Bundle)", "320.00"),
    "dls_dia_250": ("250 💎 (Pile)", "800.00"),
    "dls_dia_525": ("525 💎 (Stack)", "1,600.00"),
    "dls_dia_1100": ("1,100 💎 (Locker)", "3,200.00"),
    "dls_dia_2850": ("2,850 💎 (Sack)", "8,000.00"),
    "dls_dia_6000": ("6,000 💎 (Vault)", "16,000.00"),
}

# DLS Season Pass packages (ETB)
DLS_SEASON_PASS_PACKAGES: dict[str, tuple[str, str]] = {
    "dls_sp_std": ("Season Pass (20+ Prizes)", "640.00"),
    "dls_sp_prem": ("Premium Season Pass (+33% XP / +50% DP)", "1,920.00"),
}

# eFootball Coins & Starter Sets (ETB)
EFOOTBALL_PACKAGES: dict[str, tuple[str, str]] = {
    "ef_set_suarez": ("Starter Set: Luis Suárez (50 Coins + 99 CF)", "119.00"),
    "ef_set_casillas": ("Starter Set: Iker Casillas (100 Coins + 100 GK)", "359.00"),
    "ef_coins_500": ("500 Coins (477 Paid + 23 Free)", "689.00"),
    "ef_coins_1000": ("1,000 Coins (937 Paid + 63 Free)", "1,349.00"),
    "ef_coins_2000": ("2,000 Coins (1,842 Paid + 158 Free)", "2,649.00"),
    "ef_coins_3000": ("3,000 Coins (2,666 Paid + 334 Free)", "3,849.00"),
    "ef_coins_5000": ("5,000 Coins (4,281 Paid + 719 Free)", "6,149.00"),
    "ef_coins_10000": ("10,000 Coins (8,078 Paid + 1,922 Free)", "11,499.00"),
    "ef_coins_15000": ("15,000 Coins (11,955 Paid + 3,045 Free)", "16,999.00"),
}

ALL_TOPUP_PACKAGES: dict[str, tuple[str, str]] = {
    **DLS_DIAMOND_PACKAGES,
    **DLS_SEASON_PASS_PACKAGES,
    **EFOOTBALL_PACKAGES,
}

FOOTBALL_PLAYER_BANK: list[tuple[list[str], str, str, str]] = [
    (["Erling Haaland", "Vinícius Júnior", "Lamine Yamal", "Pedri"], "Erling Haaland", "🇳🇴 ኖርዌይ · #96 CF", "🇳🇴 Norway · #96 CF"),
    (["Cristiano Ronaldo", "Lionel Messi", "Luka Modrić", "Rodri"], "Cristiano Ronaldo", "🇵🇹 ፖርቱጋል · #108 CF", "🇵🇹 Portugal · #108 CF"),
    (["Lionel Messi", "Cristiano Ronaldo", "Kylian Mbappé", "Rodri"], "Lionel Messi", "🇦🇷 አርጀንቲና · #91 SS", "🇦🇷 Argentina · #91 SS"),
    (["Kevin De Bruyne", "Rodri", "Kylian Mbappé", "Vinícius Júnior"], "Kevin De Bruyne", "🇧🇪 ቤልጂየም · #96 AM", "🇧🇪 Belgium · #96 AM"),
    (["Bukayo Saka", "Vinícius Júnior", "Rodri", "Lionel Messi"], "Bukayo Saka", "🏴󠁧󠁢󠁥󠁮󠁧󠁿 እንግሊዝ · #104 RWF", "🏴󠁧󠁢󠁥󠁮󠁧󠁿 England · #104 RWF"),
    (["Ronaldinho", "Kylian Mbappé", "Lionel Messi", "Bukayo Saka"], "Ronaldinho", "🇧🇷 ብራዚል · #105 SS", "🇧🇷 Brazil · #105 SS"),
    (["Kylian Mbappé", "Erling Haaland", "Mohamed Salah", "Rodri"], "Kylian Mbappé", "🇫🇷 ፈረንሳይ · #90 CF", "🇫🇷 France · #90 CF"),
    (["Jude Bellingham", "Federico Valverde", "Erling Haaland", "Alisson"], "Jude Bellingham", "🏴󠁧󠁢󠁥󠁮󠁧󠁿 እንግሊዝ · #89 AM", "🏴󠁧󠁢󠁥󠁮󠁧󠁿 England · #89 AM"),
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
                ("5 - 2 ስንት ነው?", ["3", "2", "4", "1"], "3"),
            ],
            "en": [
                ("Which letter comes right after 'A'?", ["B", "C", "D", "E"], "B"),
                ("What is 1 + 2?", ["3", "2", "4", "5"], "3"),
                ("What is 2 + 3?", ["5", "4", "6", "3"], "5"),
                ("What is 4 - 1?", ["3", "2", "4", "5"], "3"),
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
            ],
            "en": [
                ("What is 6 + 5?", ["11", "10", "12", "9"], "11"),
                ("What is 10 - 4?", ["6", "5", "7", "8"], "6"),
                ("How many days are in a week?", ["7", "5", "6", "8"], "7"),
                ("What is 8 + 3?", ["11", "10", "12", "9"], "11"),
                ("What is 9 - 3?", ["6", "5", "7", "4"], "6"),
            ],
        },
        3: {
            "am": [
                ("3 × 4 ስንት ነው?", ["12", "7", "9", "14"], "12"),
                ("5 × 3 ስንት ነው?", ["15", "8", "12", "18"], "15"),
                ("24 ÷ 4 ስንት ነው?", ["6", "5", "8", "4"], "6"),
                ("በአንድ ዓመት ውስጥ ስንት ወራት አሉ?", ["12 ወራት", "10 ወራት", "7 ወራት", "14 ወራት"], "12 ወራት"),
                ("6 × 2 ስንት ነው?", ["12", "8", "10", "14"], "12"),
            ],
            "en": [
                ("What is 3 × 4?", ["12", "7", "9", "14"], "12"),
                ("What is 5 × 3?", ["15", "8", "12", "18"], "15"),
                ("What is 24 ÷ 4?", ["6", "5", "8", "4"], "6"),
                ("How many months are in a year?", ["12", "10", "7", "14"], "12"),
                ("What is 6 × 2?", ["12", "8", "10", "14"], "12"),
            ],
        },
        4: {
            "am": [
                ("የኢትዮጵያ ዋና ከተማ ማናት?", ["አዲስ አበባ", "ጎንደር", "ጅማ", "ድሬዳዋ"], "አዲስ አበባ"),
                ("7 × 6 ስንት ነው?", ["42", "36", "48", "49"], "42"),
                ("48 ÷ 8 ስንት ነው?", ["6", "7", "8", "5"], "6"),
                ("1/2 የ 20 ስንት ነው?", ["10", "5", "15", "20"], "10"),
                ("የአባይ ወንዝ መነሻ ሐይቅ የትኛው ነው?", ["ጣና ሐይቅ", "ላንጋኖ", "ዝዋይ", "አዋሳ"], "ጣና ሐይቅ"),
            ],
            "en": [
                ("What is the capital city of Ethiopia?", ["Addis Ababa", "Gondar", "Jimma", "Dire Dawa"], "Addis Ababa"),
                ("What is 7 × 6?", ["42", "36", "48", "49"], "42"),
                ("What is 48 ÷ 8?", ["6", "7", "8", "5"], "6"),
                ("What is 1/2 of 20?", ["10", "5", "15", "20"], "10"),
                ("Which lake is the source of the Blue Nile?", ["Lake Tana", "Lake Ziway", "Lake Langano", "Lake Awassa"], "Lake Tana"),
            ],
        },
        5: {
            "am": [
                ("3/4 የ 40 ስንት ነው?", ["30", "20", "25", "35"], "30"),
                ("12 × 6 ስንት ነው?", ["72", "60", "66", "78"], "72"),
                ("84 ÷ 7 ስንት ነው?", ["12", "11", "13", "14"], "12"),
                ("50% የ 80 ስንት ነው?", ["40", "20", "60", "50"], "40"),
                ("የቀጥተኛ ማዕዘን መለኪያ ስንት ዲግሪ ነው?", ["90°", "180°", "45°", "60°"], "90°"),
            ],
            "en": [
                ("What is 3/4 of 40?", ["30", "20", "25", "35"], "30"),
                ("What is 12 × 6?", ["72", "60", "66", "78"], "72"),
                ("What is 84 ÷ 7?", ["12", "11", "13", "14"], "12"),
                ("What is 50% of 80?", ["40", "20", "60", "50"], "40"),
                ("How many degrees is a right angle?", ["90°", "180°", "45°", "60°"], "90°"),
            ],
        },
        6: {
            "am": [
                ("የውሃ ኬሚካላዊ ቀመር ምንድን ነው?", ["H2O", "CO2", "NaCl", "O2"], "H2O"),
                ("25% የ 200 ስንት ነው?", ["50", "25", "75", "40"], "50"),
                ("144 ÷ 12 ስንት ነው?", ["12", "14", "11", "10"], "12"),
                ("የክበብ ዙሪያ ቀመር የትኛው ነው?", ["2πr", "πr²", "2r", "πd²"], "2πr"),
                ("3³ ስንት ነው?", ["27", "9", "81", "6"], "27"),
            ],
            "en": [
                ("What is the chemical formula for water?", ["H2O", "CO2", "NaCl", "O2"], "H2O"),
                ("What is 25% of 200?", ["50", "25", "75", "40"], "50"),
                ("What is 144 ÷ 12?", ["12", "14", "11", "10"], "12"),
                ("Which formula gives the circumference of a circle?", ["2πr", "πr²", "2r", "πd²"], "2πr"),
                ("What is 3³?", ["27", "9", "81", "6"], "27"),
            ],
        },
        7: {
            "am": [
                ("2x + 4 = 14 ከሆነ x ስንት ነው?", ["5", "9", "7", "3"], "5"),
                ("የብርሃን ፍጥነት በቫክዩም ስንት ነው?", ["300,000 km/s", "30,000 km/s", "3,000 km/s", "150,000 km/s"], "300,000 km/s"),
                ("√121 ስንት ነው?", ["11", "12", "13", "9"], "11"),
                ("የኃይል SI መለኪያ ምንድን ነው?", ["Newton (N)", "Joule (J)", "Watt (W)", "Pascal (Pa)"], "Newton (N)"),
                ("3x - 9 = 0 ከሆነ x ስንት ነው?", ["3", "-3", "9", "6"], "3"),
            ],
            "en": [
                ("Solve for x: 2x + 4 = 14", ["x = 5", "x = 9", "x = 7", "x = 3"], "x = 5"),
                ("Approximate speed of light in a vacuum?", ["300,000 km/s", "30,000 km/s", "3,000 km/s", "150,000 km/s"], "300,000 km/s"),
                ("What is the square root of 121?", ["11", "12", "13", "9"], "11"),
                ("What is the SI unit of force?", ["Newton (N)", "Joule (J)", "Watt (W)", "Pascal (Pa)"], "Newton (N)"),
                ("Solve for x: 3x - 9 = 0", ["x = 3", "x = -3", "x = 9", "x = 6"], "x = 3"),
            ],
        },
        8: {
            "am": [
                ("√169 ስንት ነው?", ["13", "12", "14", "15"], "13"),
                ("የ Pythagoras theorem ቀመር የትኛው ነው?", ["a² + b² = c²", "a + b = c", "2a + 2b = c", "a² - b² = c²"], "a² + b² = c²"),
                ("የኤሌክትሪክ ጅረት መለኪያ ምንድን ነው?", ["Ampere (A)", "Volt (V)", "Ohm (Ω)", "Watt (W)"], "Ampere (A)"),
                ("የ Voltage መለኪያ ምንድን ነው?", ["Volt (V)", "Ampere (A)", "Joule (J)", "Tesla (T)"], "Volt (V)"),
                ("የ Resistance መለኪያ ምንድን ነው?", ["Ohm (Ω)", "Volt (V)", "Ampere (A)", "Farad (F)"], "Ohm (Ω)"),
            ],
            "en": [
                ("What is the square root of 169?", ["13", "12", "14", "15"], "13"),
                ("Pythagorean theorem formula?", ["a² + b² = c²", "a + b = c", "2a + 2b = c", "a² - b² = c²"], "a² + b² = c²"),
                ("SI unit of electric current?", ["Ampere (A)", "Volt (V)", "Ohm (Ω)", "Watt (W)"], "Ampere (A)"),
                ("SI unit of voltage?", ["Volt (V)", "Ampere (A)", "Joule (J)", "Tesla (T)"], "Volt (V)"),
                ("SI unit of electrical resistance?", ["Ohm (Ω)", "Volt (V)", "Ampere (A)", "Farad (F)"], "Ohm (Ω)"),
            ],
        },
        9: {
            "am": [
                ("sin(90°) ስንት ነው?", ["1", "0", "-1", "0.5"], "1"),
                ("cos(0°) ስንት ነው?", ["1", "0", "-1", "0.5"], "1"),
                ("የ Newton ሁለተኛ ሕግ ቀመር የትኛው ነው?", ["F = ma", "E = mc²", "p = mv", "v = u + at"], "F = ma"),
                ("tan(45°) ስንት ነው?", ["1", "0", "√3", "∞"], "1"),
                ("log₁₀(100) ስንት ነው?", ["2", "10", "1", "100"], "2"),
            ],
            "en": [
                ("What is sin(90°)?", ["1", "0", "-1", "0.5"], "1"),
                ("What is cos(0°)?", ["1", "0", "-1", "0.5"], "1"),
                ("Newton's second law formula?", ["F = ma", "E = mc²", "p = mv", "v = u + at"], "F = ma"),
                ("What is tan(45°)?", ["1", "0", "√3", "undefined"], "1"),
                ("What is log₁₀(100)?", ["2", "10", "1", "100"], "2"),
            ],
        },
        10: {
            "am": [
                ("የኳድራቲክ እኩልታ ax² + bx + c = 0 Discriminant ምንድን ነው?", ["b² - 4ac", "b² + 4ac", "-b ± √(b² - 4ac)", "2a / b"], "b² - 4ac"),
                ("pH < 7 ያለው መፍትሄ ምን ይባላል?", ["አሲድ (Acidic)", "ቤዝ (Basic)", "ገለልተኛ (Neutral)", "ጨዋማ"], "አሲድ (Acidic)"),
                ("የ d/dx (x³) Derivative ምንድን ነው?", ["3x²", "x²", "3x³", "6x"], "3x²"),
                ("sin(30°) ስንት ነው?", ["0.5", "0.866", "1", "0"], "0.5"),
                ("የ Ohm's law ቀመር የትኛው ነው?", ["V = IR", "P = VI", "E = hf", "F = kq₁q₂/r²"], "V = IR"),
            ],
            "en": [
                ("Discriminant of ax² + bx + c = 0?", ["b² - 4ac", "b² + 4ac", "-b ± √(b² - 4ac)", "2a / b"], "b² - 4ac"),
                ("Solution with pH < 7 is:", ["Acidic", "Basic", "Neutral", "Amphoteric"], "Acidic"),
                ("Derivative d/dx (x³)?", ["3x²", "x²", "3x³", "6x"], "3x²"),
                ("What is sin(30°)?", ["0.5", "0.866", "1", "0"], "0.5"),
                ("Which formula represents Ohm's law?", ["V = IR", "P = VI", "E = hf", "F = kq₁q₂/r²"], "V = IR"),
            ],
        },
        11: {
            "am": [
                ("Principal quantum number (n) ምንን ያሳያል?", ["ዋና የኃይል ደረጃ / Shell", "የኤሌክትሮን ስፒን", "Magnetic orientation", "Orbital shape ብቻ"], "ዋና የኃይል ደረጃ / Shell"),
                ("sin²θ + cos²θ ስንት ይሆናል?", ["1", "0", "2", "sin(2θ)"], "1"),
                ("∫ 2x dx ምንድን ነው?", ["x² + C", "2x² + C", "x + C", "2 + C"], "x² + C"),
                ("የ Photon ኃይል ቀመር ምንድን ነው?", ["E = hf", "E = ½mv²", "E = IR", "E = mgh"], "E = hf"),
                ("d/dx [sin(x)] ምንድን ነው?", ["cos(x)", "-cos(x)", "-sin(x)", "tan(x)"], "cos(x)"),
            ],
            "en": [
                ("Principal quantum number (n) indicates:", ["Main energy level / shell", "Electron spin", "Magnetic subshell", "Orbital shape only"], "Main energy level / shell"),
                ("What does sin²θ + cos²θ equal?", ["1", "0", "2", "sin(2θ)"], "1"),
                ("Indefinite integral ∫ 2x dx?", ["x² + C", "2x² + C", "x + C", "2 + C"], "x² + C"),
                ("Energy formula of a photon?", ["E = hf", "E = ½mv²", "E = IR", "E = mgh"], "E = hf"),
                ("What is d/dx [sin(x)]?", ["cos(x)", "-cos(x)", "-sin(x)", "tan(x)"], "cos(x)"),
            ],
        },
        12: {
            "am": [
                ("በ Photoelectric effect ውስጥ K_max ቀመር የትኛው ነው?", ["hf - φ (Work function)", "hf + φ", "mgh", "½CV²"], "hf - φ (Work function)"),
                ("f(x) = e^(3x) ቢሆን f'(x) ስንት ነው?", ["3e^(3x)", "e^(3x)", "3e^x", "e^(3x)/3"], "3e^(3x)"),
                ("d/dx [ln(x)] ለ x > 0 ስንት ነው?", ["1/x", "ln(x)", "e^x", "-1/x²"], "1/x"),
                ("∫ e^x dx ስንት ነው?", ["e^x + C", "xe^(x-1) + C", "ln(x) + C", "e^(x+1) + C"], "e^x + C"),
                ("cos(2x) Derivative ምንድን ነው?", ["-2sin(2x)", "2sin(2x)", "-sin(2x)", "2cos(2x)"], "-2sin(2x)"),
            ],
            "en": [
                ("In photoelectric effect, K_max equals:", ["hf - φ (work function)", "hf + φ", "mgh", "½CV²"], "hf - φ (work function)"),
                ("If f(x) = e^(3x), what is f'(x)?", ["3e^(3x)", "e^(3x)", "3e^x", "e^(3x)/3"], "3e^(3x)"),
                ("What is d/dx [ln(x)] for x > 0?", ["1/x", "ln(x)", "e^x", "-1/x²"], "1/x"),
                ("What is ∫ e^x dx?", ["e^x + C", "xe^(x-1) + C", "ln(x) + C", "e^(x+1) + C"], "e^x + C"),
                ("What is the derivative of cos(2x)?", ["-2sin(2x)", "2sin(2x)", "-sin(2x)", "2cos(2x)"], "-2sin(2x)"),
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
        "/welcome on ሲደረግ አዲስ ሰው ወይም ተመላሽ ሰው join ሲል ቦቱ ሰላምታ ይልካል፦\n"
        "• /welcome &lt;on|off&gt; - ሰላምታ ማብራት ወይም ማጥፋት (Admin)\n"
        "• /goodbye &lt;on|off&gt; - መሰናበቻ ማብራት ወይም ማጥፋት (Admin)\n"
        "• /setwelcome &lt;ጽሑፍ&gt; - የሰላምታ መልእክት ማዘጋጀት\n"
        "• /resetwelcome - ወደ መደበኛ welcome መመለስ",
    ),
    "rules": (
        "📜 Rules (ደንቦች)",
        "📜 <b>Rules (የግሩፑ ደንቦች)</b>\n"
        "• /setrules &lt;ደንቦች&gt; - ደንቦችን ማዘጋጀት (Admin)\n"
        "• /rules - ደንቦችን ማየት",
    ),
    "filters": (
        "💬 Filters (ራስ-ሰር ምላሽ)",
        "💬 <b>Filters (ራስ-ሰር ምላሽ)</b>\n"
        "• /filter &lt;ቃል&gt; &lt;ምላሽ&gt; - Filter መጨመር (Admin)\n"
        "• /filters - Filters ማየት\n"
        "• /stop &lt;ቃል&gt; - Filter ማጥፋት (Admin)\n"
        "• /stopall - ሁሉንም Filters ማጥፋት (Admin)",
    ),
    "locks": (
        "🔒 Locks (መቆለፊያዎች)",
        "🔒 <b>Locks (ግሩፕ መቆለፍና መክፈት)</b>\n"
        "• /lock - ግሩፑን መቆለፍ (Admin)\n"
        "• /unlock - ግሩፑን መክፈት (Admin)\n"
        "• /slowmode &lt;ሰከንድ|off&gt; - Slow mode ማዘጋጀት (Admin)",
    ),
    "antiflood": (
        "🌊 AntiFlood",
        "🌊 <b>AntiFlood (የፍጥነት ገደብ)</b>\n"
        "• /setflood &lt;ቁጥር&gt; - የፍጥነት ገደብ ማዘጋጀት (Admin)",
    ),
    "blocklists": (
        "🚫 Blocklists (ክልክል ቃላትና ሊንክ)",
        "🚫 <b>Blocklists (ክልክል ቃላት፣ ብልግና/Lonko እና ሊንክ)</b>\n"
        "• /linkremove - Link፣ ብልግና ወይም Lonko ሰርዞ ማስጠንቀቂያ ይሰጣል (Owner)\n"
        "• /unlinkremove - /linkremove ማጥፋት (Owner)\n"
        "• /antilink &lt;on|off&gt; - ሊንክ መከልከል (Admin)\n"
        "• /addword &lt;ቃል&gt; / /delword &lt;ቃል&gt; / /words",
    ),
    "warnings": (
        "⚠️ Warnings (ማስጠንቀቂያ)",
        f"⚠️ <b>Warnings (ከፍተኛ {MAX_WARNINGS} ማስጠንቀቂያ)</b>\n"
        "• /warn [ምክንያት] (Reply)\n"
        "• /unwarn (Reply)\n"
        "• /info",
    ),
    "bans": (
        "🔨 Bans & Mute",
        "🔨 <b>Bans, Kick &amp; Mute</b>\n"
        "• /ban / /tban &lt;ደቂቃ&gt; / /unban @username\n"
        "• /kick / /mute [ደቂቃ] / /unmute",
    ),
    "pin": (
        "📌 Pin",
        "📌 <b>Pin</b>\n• /pin (Reply)\n• /unpin",
    ),
    "purges": (
        "🧹 Purges",
        "🧹 <b>Purges</b>\n• /purge (Reply)",
    ),
    "reports": (
        "🚨 Reports",
        "🚨 <b>Reports</b>\n• /report ወይም @admin (Reply)\n• /admins",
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
) -> tuple[int, list[str], int, str, str]:
    seen = user_seen_football_q[user_id]
    all_indices = list(range(len(FOOTBALL_PLAYER_BANK)))
    unseen = [i for i in all_indices if i not in seen and i != exclude_idx]
    if not unseen:
        seen.clear()
        unseen = [i for i in all_indices if i != exclude_idx] or all_indices
    q_idx = random.choice(unseen)
    seen.add(q_idx)

    raw_players, correct_player, clue_am, clue_en = FOOTBALL_PLAYER_BANK[q_idx]
    shuffled = list(raw_players)
    random.shuffle(shuffled)
    correct_idx = shuffled.index(correct_player)
    return q_idx, shuffled, correct_idx, clue_am, clue_en


def _format_football_text(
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
    prompt = "Who is this player?" if lang == "en" else "ይህ ተጫዋች ማነው?"
    clue = esc(session.get("clue_en") if lang == "en" else session.get("clue_am") or "")

    if lang == "en":
        header = f"🔒 <b>Private</b> | ⚽ <b>{q_num}/{FOOTBALL_ROUND_LENGTH}</b> | ⏱️ <b>{sec}s</b> | ⭐ <b>{score}/{answered_count}</b>"
    else:
        header = f"🔒 <b>በግል</b> | ⚽ <b>{q_num}/{FOOTBALL_ROUND_LENGTH}</b> | ⏱️ <b>{sec}s</b> | ⭐ <b>{score}/{answered_count}</b>"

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


async def _prompt_football_language_in_private(
    context: ContextTypes.DEFAULT_TYPE,
    user_id: int,
    source_message=None,
) -> None:
    old_fb = user_football_session.get(user_id)
    if old_fb and old_fb.get("task") and not old_fb["task"].done():
        old_fb["finished"] = True
        old_fb["task"].cancel()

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


async def _launch_private_football_game(
    context: ContextTypes.DEFAULT_TYPE,
    user_id: int,
    lang: str,
) -> None:
    old_fb = user_football_session.get(user_id)
    if old_fb and old_fb.get("task") and not old_fb["task"].done():
        old_fb["finished"] = True
        old_fb["task"].cancel()

    user_football_lang[user_id] = lang
    q_idx, choices, correct_idx, clue_am, clue_en = _pick_football_player_item(user_id)

    session = {
        "chat_id": user_id,
        "message_id": 0,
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
        "task": None,
    }
    text = _format_football_text(session)
    markup = build_football_keyboard(session, locked=False)
    sent = await context.bot.send_message(
        chat_id=user_id,
        text=text,
        reply_markup=markup,
        parse_mode="HTML",
    )
    session["message_id"] = sent.message_id
    user_football_session[user_id] = session
    _schedule_football_countdown(user_id, session, context)


def _prepare_next_football_question(user_id: int, session: dict) -> None:
    q_idx, choices, correct_idx, clue_am, clue_en = _pick_football_player_item(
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


async def _update_football_message(
    context: ContextTypes.DEFAULT_TYPE,
    session: dict,
    text: str,
    markup: InlineKeyboardMarkup,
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
        await _update_football_message(
            context=context,
            session=session,
            text=summary,
            markup=build_football_finished_keyboard(),
        )
        return

    _prepare_next_football_question(user_id, session)
    text = _format_football_text(session)
    markup = build_football_keyboard(session, locked=False)
    await _update_football_message(
        context=context,
        session=session,
        text=text,
        markup=markup,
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
                text = _format_football_text(session)
                markup = build_football_keyboard(session, locked=False)
                await _update_football_message(context, session, text, markup)
            else:
                session["answered"] = True
                correct_ans = esc(session["choices"][session["correct_idx"]])
                banner = (
                    f"⏰ <b>Time up!</b> <b>{correct_ans}</b>"
                    if session.get("lang") == "en"
                    else f"⏰ <b>ጊዜ አልቋል!</b> <b>{correct_ans}</b>"
                )
                timeout_text = _format_football_text(
                    session,
                    status_banner=banner,
                    reveal_result=True,
                )
                await _update_football_message(
                    context,
                    session,
                    timeout_text,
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
        InlineKeyboardButton(text="🔒⚽ ኳስ ጨዋታ (Private 10s)", url=fb_link)
        if fb_link
        else InlineKeyboardButton(text="🔒⚽ ኳስ ጨዋታ (Private 10s)", callback_data="game_open:football")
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
                InlineKeyboardButton(text="⚽ DLS", callback_data="shop_pay_acc:dls"),
                InlineKeyboardButton(text="🎮 eFootball", callback_data="shop_pay_acc:efootball"),
            ],
            [InlineKeyboardButton(text="🏠 ወደ /start ተመለስ", callback_data="start_back_main")],
        ]
    )


def build_dls_categories_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton(text="💎 Diamond", callback_data="shop_dls_cat:diamond")],
            [InlineKeyboardButton(text="🎟️ Season Pass", callback_data="shop_dls_cat:seasonpass")],
            [InlineKeyboardButton(text="⬅️ ወደ Payment ምርጫ", callback_data="shop_pay_menu")],
        ]
    )


def build_dls_diamond_keyboard() -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(text="100 💎 — 320 ብር", callback_data="shop_pkg:dls_dia_100"),
            InlineKeyboardButton(text="250 💎 — 800 ብር", callback_data="shop_pkg:dls_dia_250"),
        ],
        [
            InlineKeyboardButton(text="525 💎 — 1,600 ብር", callback_data="shop_pkg:dls_dia_525"),
            InlineKeyboardButton(text="1,100 💎 — 3,200 ብር", callback_data="shop_pkg:dls_dia_1100"),
        ],
        [
            InlineKeyboardButton(text="2,850 💎 — 8,000 ብር", callback_data="shop_pkg:dls_dia_2850"),
            InlineKeyboardButton(text="6,000 💎 — 16,000 ብር", callback_data="shop_pkg:dls_dia_6000"),
        ],
        [InlineKeyboardButton(text="⬅️ ወደ DLS ምርጫ", callback_data="shop_pay_acc:dls")],
    ]
    return InlineKeyboardMarkup(rows)


def build_dls_season_pass_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    text="🎟️ Season Pass — 640 ብር",
                    callback_data="shop_pkg:dls_sp_std",
                )
            ],
            [
                InlineKeyboardButton(
                    text="👑 Premium Season Pass — 1,920 ብር",
                    callback_data="shop_pkg:dls_sp_prem",
                )
            ],
            [InlineKeyboardButton(text="⬅️ ወደ DLS ምርጫ", callback_data="shop_pay_acc:dls")],
        ]
    )


def build_efootball_packages_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(text="500 Coins — 689 ብር", callback_data="shop_pkg:ef_coins_500"),
                InlineKeyboardButton(text="1,000 Coins — 1,349 ብር", callback_data="shop_pkg:ef_coins_1000"),
            ],
            [
                InlineKeyboardButton(text="2,000 Coins — 2,649 ብር", callback_data="shop_pkg:ef_coins_2000"),
                InlineKeyboardButton(text="3,000 Coins — 3,849 ብር", callback_data="shop_pkg:ef_coins_3000"),
            ],
            [
                InlineKeyboardButton(text="5,000 Coins — 6,149 ብር", callback_data="shop_pkg:ef_coins_5000"),
                InlineKeyboardButton(text="10,000 Coins — 11,499 ብር", callback_data="shop_pkg:ef_coins_10000"),
            ],
            [
                InlineKeyboardButton(text="15,000 Coins — 16,999 ብር", callback_data="shop_pkg:ef_coins_15000"),
            ],
            [
                InlineKeyboardButton(text="Suárez Set — 119 ብር", callback_data="shop_pkg:ef_set_suarez"),
                InlineKeyboardButton(text="Casillas Set — 359 ብር", callback_data="shop_pkg:ef_set_casillas"),
            ],
            [InlineKeyboardButton(text="⬅️ ወደ Payment ምርጫ", callback_data="shop_pay_menu")],
        ]
    )


def build_yes_no_buy_keyboard(pkg_code: str, back_callback: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(text="✅ አዎ", callback_data=f"shop_buy_yes:{pkg_code}"),
                InlineKeyboardButton(text="❌ ይቅር", callback_data=f"shop_buy_no:{pkg_code}"),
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
            InlineKeyboardButton(text="🔄 Admin (Exchanging Tools)", callback_data="shop_ex_menu"),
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
            InlineKeyboardButton(text="🔄 Admin (Exchanging Tools)", callback_data="shop_ex_menu"),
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
        if len(parts) < 2:
            return None
        return parts[0].strip(), parts[1].strip()
    if len(tokens) < 2:
        return None
    trigger = tokens[0].strip()
    reply = " ".join(tokens[1:]).strip()
    return (trigger, reply) if trigger and reply else None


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
    if now - recent_welcomes.get(key, 0.0) < WELCOME_DEDUP_SECONDS:
        return
    recent_welcomes[key] = now

    text = format_member_message(get_active_welcome_template(s), member, chat_title)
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

    bot_is_admin = bool(bot_member and bot_member.status in ("administrator", "creator"))
    bot_status_line = (
        "✅ ቦቱ ወደ ግሩፑ ገብቷል፤ በ <b>Admin</b> ደረጃ ዝግጁ ነው!"
        if bot_is_admin
        else "✅ ቦቱ ወደ ግሩፑ ገብቷል፤ ሙሉ ስራ እንዲሰራ <b>Admin</b> ያድርጉት!"
    )

    title_esc = esc(chat_title)
    if owner_user:
        owner_mention = f'<a href="tg://user?id={owner_user.id}">{esc(owner_user.first_name)}</a>'
        owner_line = f"👑 <b>የግሩፕ Owner ({owner_mention}):</b> ቦቱን <b>Admin</b> በማድረግ ሙሉ ጥበቃ እንዲያግዝዎ ያድርጉ።"
    else:
        owner_line = "👑 <b>የግሩፕ Owner:</b> ቦቱን <b>Admin</b> በማድረግ ሙሉ ጥበቃ እንዲያግዝዎ ያድርጉ።"

    message_text = (
        f"🎉 <b>እንኳን ወደ {title_esc} በደህና መጣሁ!</b> 🥀\n\n"
        f"{bot_status_line}\n"
        f"{owner_line}\n\n"
        "🚀 <b>/start</b> ይላኩ ወይም <b>/game</b> ይጫወቱ!"
    )
    await context.bot.send_message(
        chat_id=chat_id,
        text=message_text,
        reply_markup=build_group_added_keyboard(context.bot.username),
        parse_mode="HTML",
    )


def get_private_start_message_text() -> str:
    return (
        "👋 <b>እንኳን በደህና መጡ!</b> 🥀\n\n"
        "ይህን ትልቅ ቦት የሰራ ድንቁ እኔ ዮናታን አስማማው ነኝ።\n\n"
        "• 🎮 ጨዋታ ለመጀመር <b>/game</b> ይላኩ\n"
        "• ⚽ DLS ለማየት <b>/dls</b> ይላኩ\n"
        "• 🎮 eFootball ለማየት <b>/efootball</b> ይላኩ"
    )


def get_group_start_message_text(chat_title: str, total_started: int) -> str:
    return (
        f"👋 <b>እንኳን ወደ {esc(chat_title)} በደህና መጡ!</b> 🥀\n\n"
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
        "የሚፈልጉትን ጨዋታ ይምረጡ፦",
        reply_markup=build_game_lobby_keyboard(context.bot.username),
        parse_mode="HTML",
    )


async def dls_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    if update.effective_user:
        remember_user(update.effective_user)
    await update.message.reply_text(
        "⚽ <b>DLS — ምርጫ ይምረጡ</b>\n"
        "• 💎 <b>Diamond</b>\n"
        "• 🎟️ <b>Season Pass</b>",
        reply_markup=build_dls_categories_keyboard(),
        parse_mode="HTML",
    )


async def efootball_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    if update.effective_user:
        remember_user(update.effective_user)
    await update.message.reply_text(
        "🎮 <b>eFootball — Coins &amp; Starter Sets</b>\n"
        "የሚፈልጉትን ጥቅል እና የብር መጠን ይምረጡ፦",
        reply_markup=build_efootball_packages_keyboard(),
        parse_mode="HTML",
    )


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_user or not update.effective_chat:
        return
    remember_user(update.effective_user)
    is_private = update.effective_chat.type == "private"

    if is_private and context.args and context.args[0].lower() == "football":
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
        "📚 <b>የእገዛ ዝርዝር (Help Menu)</b> 🥀",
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

    if data == "shop_ex_menu":
        await query.answer()
        await query.edit_message_text(
            "🔄 <b>Admin (Exchanging Tools)</b>\n\n"
            f"ከሰው ጋር እንደ <b>Admin</b> ሆኖ ለመቀያየር (Exchange) የሚፈልጉትን ጨዋታ ይምረጡ።\n"
            f"👉 Admin፡ <b>{esc(ADMIN_EXCHANGE_USERNAME)}</b>",
            reply_markup=build_exchange_games_keyboard(),
            parse_mode="HTML",
        )
        return

    if data.startswith("shop_ex_game:"):
        await query.answer()
        game_key = data.split(":", 1)[1]
        game_labels = {"dls": "DLS", "efootball": "eFootball", "fc": "FC"}
        game_name = game_labels.get(game_key, game_key.upper())
        await query.edit_message_text(
            f"🔄 <b>{esc(game_name)} — Admin (Exchanging Tools)</b>\n\n"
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
        await query.edit_message_text(
            "💳 <b>Payment</b>\n\n"
            "የሚፈልጉትን ይምረጡ፦\n"
            "• ⚽ <b>DLS</b> (Diamond &amp; Season Pass)\n"
            "• 🎮 <b>eFootball</b> (Coins &amp; Starter Sets)",
            reply_markup=build_payment_accounts_keyboard(),
            parse_mode="HTML",
        )
        return

    if data.startswith("shop_pay_acc:"):
        await query.answer()
        acc_type = data.split(":", 1)[1]
        if acc_type == "dls":
            await query.edit_message_text(
                "⚽ <b>DLS</b>\n\n"
                "• 💎 <b>Diamond</b>\n"
                "• 🎟️ <b>Season Pass</b>",
                reply_markup=build_dls_categories_keyboard(),
                parse_mode="HTML",
            )
        elif acc_type == "efootball":
            await query.edit_message_text(
                "🎮 <b>eFootball</b>\n\nየሚፈልጉትን ጥቅል እና የኢትዮጵያ ብር ዋጋ ይምረጡ፦",
                reply_markup=build_efootball_packages_keyboard(),
                parse_mode="HTML",
            )
        return

    if data.startswith("shop_dls_cat:"):
        await query.answer()
        cat = data.split(":", 1)[1]
        if cat == "diamond":
            await query.edit_message_text(
                "💎 <b>DLS Diamond</b>\n\nየሚፈልጉትን Diamond እና የብር መጠን ይምረጡ፦",
                reply_markup=build_dls_diamond_keyboard(),
                parse_mode="HTML",
            )
        elif cat == "seasonpass":
            await query.edit_message_text(
                "🎟️ <b>DLS Season Pass</b>\n\nየሚፈልጉትን Season Pass እና የብር መጠን ይምረጡ፦",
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
        if pkg_code.startswith("dls_dia_"):
            back_cb = "shop_dls_cat:diamond"
        elif pkg_code.startswith("dls_sp_"):
            back_cb = "shop_dls_cat:seasonpass"
        else:
            back_cb = "shop_pay_acc:efootball"

        await query.edit_message_text(
            f"📦 <b>{esc(label)}</b>\n"
            f"💵 ዋጋ፡ <b>{esc(birr)} ብር</b>\n\n"
            f"በ <b>{esc(birr)} ብር</b> ይህንን ይገዛሉ?",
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
            f"📲 <b>Telebirr</b>\n\n"
            f"• የተመረጠው፡ <b>{esc(label)}</b>\n"
            f"• መግባት ያለበት የብር መጠን፡ <b>{esc(birr)} ብር</b>\n"
            f"• Telebirr ቁጥር፡ <code>{esc(TELEBIRR_PHONE)}</code>\n\n"
            f"ቁጥሩን Copy አድርገው በ Telebirr <b>{esc(birr)} ብር</b> ካስገቡ በኋላ <b>Screenshot</b> እዚህ ይላኩ።"
        )
        await query.edit_message_text(pay_text, parse_mode="HTML")
        return

    if data.startswith("shop_buy_no:"):
        await query.answer()
        context.user_data["awaiting_payment_ss"] = None
        await query.edit_message_text(
            "❌ ግዢው ተሰርዟል።\n\n/start ይላኩ።",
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
                "🔒 ⚽ ኳስ ጨዋታ (10s) በግል (Private) ብቻ ይሰራል!",
                show_alert=True,
            )
            if link:
                await context.bot.send_message(
                    chat_id=query.message.chat_id,
                    text=f"🔒 <b>{esc(query.from_user.first_name)}</b>፣ <b>⚽ ኳስ ጨዋታ (10s)</b> በግል (Private) ብቻ ይሰራል።",
                    reply_markup=InlineKeyboardMarkup(
                        [[InlineKeyboardButton(text="🔒 በግል (Private) ክፈት", url=link)]]
                    ),
                    parse_mode="HTML",
                )
            return

        await query.answer()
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

        result_text = _format_football_text(
            session,
            status_banner=banner,
            chosen_idx=chosen_idx,
            reveal_result=True,
        )
        await _update_football_message(
            context=context,
            session=session,
            text=result_text,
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
            "🎉 <b>በትክክል አገኙት!</b>"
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
            "✊✋✌️ <b>ድንጋይ · ወረቀት · መቀስ</b>",
            reply_markup=build_rps_keyboard(),
            parse_mode="HTML",
        )
        return

    if data.startswith("game_rps:"):
        user_choice = data.split(":", 1)[1]
        bot_choice = random.choice(["rock", "paper", "scissors"])
        labels = {"rock": "✊ ድንጋይ", "paper": "✋ ወረቀት", "scissors": "✌️ መቀስ"}
        if user_choice == bot_choice:
            verdict = "🤝 <b>አቻ (Draw)!</b>"
        elif (
            (user_choice == "rock" and bot_choice == "scissors")
            or (user_choice == "paper" and bot_choice == "rock")
            or (user_choice == "scissors" and bot_choice == "paper")
        ):
            verdict = "🏆 <b>እርስዎ አሸነፉ!</b>"
        else:
            verdict = "🤖 <b>ቦቱ አሸነፈ!</b>"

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
            "🌐 <b>የ Quiz ቋንቋ ይምረጡ (Choose Quiz Language)</b>",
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
            f"📚 <b>ክፍል / ደረጃ ይምረጡ (Select Grade 1–12)</b>\n• የተመረጠው ቋንቋ፡ <b>{lang_label}</b>",
            reply_markup=build_quiz_grade_keyboard(lang_code),
            parse_mode="HTML",
        )
        return

    if data == "game_change_grade":
        session = get_quiz_session(user_id)
        lang_code = session.get("lang") or "am"
        lang_label = "🇪🇹 አማርኛ" if lang_code == "am" else "🇬🇧 English"
        await query.edit_message_text(
            f"📚 <b>አዲስ ክፍል / ደረጃ ይምረጡ (1–12)</b>\n• ቋንቋ፡ <b>{lang_label}</b>",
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
        rate_str = f"{state['daily_correct']}/{state['daily_answered']}" if state["daily_answered"] > 0 else "0/10"
        lang_badge = "🇪🇹 አማርኛ" if lang_code == "am" else "🇬🇧 English"
        grade_badge = f"Grade {grade_num}" if lang_code == "en" else f"{grade_num}ኛ ክፍል"

        await query.edit_message_text(
            f"❓ <b>Quiz ({q_num}/{QUIZ_ROUND_LENGTH})</b> | {lang_badge} • <b>{grade_badge}</b> | 📊 Rate፡ <b>{rate_str}</b>\n\n"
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
        rate_str = f"{state['daily_correct']}/{state['daily_answered']}" if state["daily_answered"] > 0 else "0/10"
        lang_badge = "🇪🇹 አማርኛ" if lang_code == "am" else "🇬🇧 English"
        grade_badge = f"Grade {grade_num}" if lang_code == "en" else f"{grade_num}ኛ ክፍል"

        await query.edit_message_text(
            f"❓ <b>Quiz (1/{QUIZ_ROUND_LENGTH})</b> | {lang_badge} • <b>{grade_badge}</b> | 📊 Rate፡ <b>{rate_str}</b>\n\n"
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
        result_line = (
            f"✅ <b>ትክክለኛ መልስ!</b> ({correct_ans_esc}) 🎉"
            if is_correct
            else f"❌ <b>የተሳሳተ መልስ!</b> ትክክለኛው መልስ፡ <b>{correct_ans_esc}</b>"
        )

        if state["round_answered"] >= QUIZ_ROUND_LENGTH:
            state["completed_round"] = True
            round_score = state["round_correct"]
            daily_score = state["daily_correct"]
            daily_total = state["daily_answered"]
            percent = int((round_score / QUIZ_ROUND_LENGTH) * 100)
            await query.edit_message_text(
                f"{result_line}\n\n"
                f"🏁 <b>የ 10 ጥያቄ ዙር ተጠናቋል!</b>\n"
                f"• ውጤት፡ <b>{round_score}/{QUIZ_ROUND_LENGTH}</b> (<b>{percent}%</b>)\n"
                f"• የዛሬ Rate፡ <b>{daily_score}/{daily_total}</b>",
                reply_markup=build_quiz_finished_keyboard(),
                parse_mode="HTML",
            )
            return

        session = get_quiz_session(user_id)
        lang_code = session.get("lang") or q_lang
        grade_num = session.get("grade") or q_grade
        next_idx, next_q, next_choices = pick_random_question_for_user(user_id, lang_code, grade_num)
        next_q_num = state["round_answered"] + 1
        rate_str = f"{state['daily_correct']}/{state['daily_answered']}"
        lang_badge = "🇪🇹 አማርኛ" if lang_code == "am" else "🇬🇧 English"
        grade_badge = f"Grade {grade_num}" if lang_code == "en" else f"{grade_num}ኛ ክፍል"

        await query.edit_message_text(
            f"{result_line}\n📊 የዛሬ Rate፡ <b>{rate_str}</b>\n\n"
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
            "📚 <b>የእገዛ ዝርዝር (Help Menu)</b> 🥀",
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
        await query.edit_message_text(
            "✍️ <b>Greetings ምሳሌ አጠቃቀም 🥀：</b>\n\n"
            "/setwelcome 🥀 ሰላም {name} ({username})፣ ወደ {chat_title} በደህና መጡ!\n"
            "/welcome on",
            reply_markup=build_module_keyboard("greetings"),
            parse_mode="HTML",
        )


async def linkremove_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat or update.effective_chat.type == "private":
        return
    if not await is_user_owner(update, context):
        return
    update_single_setting(update.effective_chat.id, "linkremove_enabled", True)
    await update.message.reply_text("🔗🚫 <b>Link Remove በርቷል!</b>", parse_mode="HTML")


async def unlinkremove_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat or update.effective_chat.type == "private":
        return
    if not await is_user_owner(update, context):
        return
    update_single_setting(update.effective_chat.id, "linkremove_enabled", False)
    await update.message.reply_text("🔗✅ <b>Link Remove ጠፍቷል!</b>", parse_mode="HTML")


async def setwelcome_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat or update.effective_chat.type == "private":
        return
    if not await is_user_admin(update, context):
        return
    new_welcome = extract_command_text(update.message.text)
    s = get_chat_settings(update.effective_chat.id)
    if not new_welcome:
        await update.message.reply_text("🥀 አጠቃቀም፡ /setwelcome &lt;ጽሑፍ&gt;", parse_mode="HTML")
        return
    s["welcome_text"] = new_welcome
    s["has_custom_welcome"] = True
    upsert_settings(update.effective_chat.id, s)
    await update.message.reply_text("✅ የሰላምታ መልእክት ተቀምጧል 🥀")


async def resetwelcome_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat or update.effective_chat.type == "private":
        return
    if not await is_user_admin(update, context):
        return
    s = get_chat_settings(update.effective_chat.id)
    s["welcome_text"] = DEFAULT_WELCOME
    s["has_custom_welcome"] = False
    upsert_settings(update.effective_chat.id, s)
    await update.message.reply_text("🔄 ወደ Default Welcome ተመልሷል 🥀")


async def setgoodbye_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat or update.effective_chat.type == "private":
        return
    if not await is_user_admin(update, context):
        return
    new_goodbye = extract_command_text(update.message.text)
    if not new_goodbye:
        await update.message.reply_text("🥀 አጠቃቀም፡ /setgoodbye &lt;ጽሑፍ&gt;", parse_mode="HTML")
        return
    s = get_chat_settings(update.effective_chat.id)
    s["goodbye_text"] = new_goodbye
    s["has_custom_goodbye"] = True
    upsert_settings(update.effective_chat.id, s)
    await update.message.reply_text("✅ የመሰናበቻ መልእክት ተቀምጧል 🥀")


async def resetgoodbye_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat or update.effective_chat.type == "private":
        return
    if not await is_user_admin(update, context):
        return
    s = get_chat_settings(update.effective_chat.id)
    s["goodbye_text"] = DEFAULT_GOODBYE
    s["has_custom_goodbye"] = False
    upsert_settings(update.effective_chat.id, s)
    await update.message.reply_text("🔄 ወደ Default Goodbye ተመልሷል 🥀")


async def welcome_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat or update.effective_chat.type == "private":
        return
    if not await is_user_admin(update, context):
        return
    s = get_chat_settings(update.effective_chat.id)
    if not context.args:
        badge = "🟢 ON" if s["welcome_enabled"] else "🔴 OFF"
        await update.message.reply_text(f"🥀 Welcome፡ <b>{badge}</b>", parse_mode="HTML")
        return
    arg = context.args[0].lower()
    if arg not in ("on", "off", "yes", "no"):
        return
    enabled = arg in ("on", "yes")
    update_single_setting(update.effective_chat.id, "welcome_enabled", enabled)
    await update.message.reply_text(f"🥀 Welcome <b>{'🟢 ON' if enabled else '🔴 OFF'}</b> ሆኗል።", parse_mode="HTML")


async def goodbye_toggle_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat or update.effective_chat.type == "private":
        return
    if not await is_user_admin(update, context):
        return
    s = get_chat_settings(update.effective_chat.id)
    if not context.args or context.args[0].lower() not in ("on", "off", "yes", "no"):
        return
    enabled = context.args[0].lower() in ("on", "yes")
    update_single_setting(update.effective_chat.id, "goodbye_enabled", enabled)
    await update.message.reply_text(f"🥀 Goodbye <b>{'🟢 ON' if enabled else '🔴 OFF'}</b> ሆኗል።", parse_mode="HTML")


async def setrules_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat or update.effective_chat.type == "private":
        return
    if not await is_user_admin(update, context):
        return
    new_rules = extract_command_text(update.message.text)
    if not new_rules:
        await update.message.reply_text("📜 አጠቃቀም፡ /setrules &lt;ደንቦች&gt;", parse_mode="HTML")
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
    for member in update.message.new_chat_members:
        if member.id == context.bot.id:
            await handle_bot_added_to_group_once(context, chat_id, chat_title, update.message.from_user)
        else:
            await send_welcome_for_member(context, chat_id, chat_title, member, update.message.message_id)


async def chat_member_join_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    cmu = update.chat_member
    if not cmu or not cmu.chat:
        return
    chat_id = cmu.chat.id
    chat_title = cmu.chat.title or "ግሩፑ"
    if _is_bot_added_to_group(cmu, context.bot.id):
        await handle_bot_added_to_group_once(context, chat_id, chat_title, cmu.from_user)
    elif _is_joining_member(cmu):
        await send_welcome_for_member(context, chat_id, chat_title, cmu.new_chat_member.user)


async def goodbye_left_member(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.message.left_chat_member or not update.effective_chat:
        return
    member = update.message.left_chat_member
    if member.is_bot:
        return
    s = get_chat_settings(update.effective_chat.id)
    if not s["goodbye_enabled"]:
        return
    text = format_member_message(get_active_goodbye_template(s), member, update.effective_chat.title or "ግሩፑ")
    await update.message.reply_text(text, parse_mode="HTML")


async def filter_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat or not await is_user_admin(update, context):
        return
    parsed = parse_filter_args(extract_command_text(update.message.text))
    if not parsed:
        return
    set_chat_filter(update.effective_chat.id, parsed[0], parsed[1])
    await update.message.reply_text(f"✅ Filter ተቀምጧል፡ <code>{esc(parsed[0].lower())}</code>", parse_mode="HTML")


async def filters_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    items = get_chat_filters(update.effective_chat.id)
    if not items:
        await update.message.reply_text("💬 ምንም Filter የለም።")
        return
    await update.message.reply_text("\n".join(f"• <code>{esc(t)}</code> → {esc(r)}" for t, r in items), parse_mode="HTML")


async def stop_filter_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat or not await is_user_admin(update, context):
        return
    raw_trigger = extract_command_text(update.message.text)
    if raw_trigger and delete_chat_filter(update.effective_chat.id, raw_trigger):
        await update.message.reply_text("🛑 Filter ተሰርዟል።")


async def stopall_filters_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat or not await is_user_admin(update, context):
        return
    removed = clear_all_chat_filters(update.effective_chat.id)
    await update.message.reply_text(f"🧹 <b>{removed}</b> Filters ተሰርዘዋል።", parse_mode="HTML")


async def antilink_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat or not await is_user_admin(update, context):
        return
    if not context.args or context.args[0].lower() not in ("on", "off"):
        return
    enabled = context.args[0].lower() == "on"
    update_single_setting(update.effective_chat.id, "antilink", enabled)
    await update.message.reply_text(f"🔗 Anti-Link <b>{'ON' if enabled else 'OFF'}</b>", parse_mode="HTML")


async def setflood_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat or not await is_user_admin(update, context):
        return
    if context.args:
        try:
            limit = max(0, int(context.args[0]))
            update_single_setting(update.effective_chat.id, "flood_limit", limit)
            await update.message.reply_text(f"🌊 Flood limit፡ <b>{limit}</b>", parse_mode="HTML")
        except ValueError:
            pass


async def addword_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat or not await is_user_admin(update, context):
        return
    word = extract_command_text(update.message.text)
    if word:
        add_bad_word(update.effective_chat.id, word)
        await update.message.reply_text(f"🚫 <code>{esc(word.lower())}</code> ተጨምሯል።", parse_mode="HTML")


async def delword_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat or not await is_user_admin(update, context):
        return
    word = extract_command_text(update.message.text)
    if word and remove_bad_word(update.effective_chat.id, word):
        await update.message.reply_text(f"✅ <code>{esc(word.lower())}</code> ተወግዷል።", parse_mode="HTML")


async def words_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    words = get_bad_words(update.effective_chat.id)
    await update.message.reply_text("\n".join(f"• <code>{esc(w)}</code>" for w in words) or "📝 ቃላት የሉም።", parse_mode="HTML")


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
    warns = get_user_warnings(update.effective_chat.id, target.id)
    await update.message.reply_text(
        f"👤 <b>{esc(target.first_name)}</b> | ID: <code>{target.id}</code> | Warns: <b>{warns}/{MAX_WARNINGS}</b>",
        parse_mode="HTML",
    )


async def admins_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat or update.effective_chat.type == "private":
        return
    admins = await context.bot.get_chat_administrators(update.effective_chat.id)
    lines = [
        f"{'👑 Owner' if a.status == 'creator' else '🛡️ Admin'}: {esc(a.user.first_name)}"
        for a in admins
    ]
    await update.message.reply_text("\n".join(lines), parse_mode="HTML")


async def notify_admins_about_reply(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat or update.effective_chat.type == "private":
        return
    if not update.message.reply_to_message:
        return
    admins = await context.bot.get_chat_administrators(update.effective_chat.id)
    mentions = [f'<a href="tg://user?id={a.user.id}">{esc(a.user.first_name)}</a>' for a in admins if not a.user.is_bot]
    await update.message.reply_to_message.reply_text(f"🚨 ለ፡ {' '.join(mentions)}", parse_mode="HTML")


async def report_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await notify_admins_about_reply(update, context)


async def ban_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat or not await is_user_admin(update, context):
        return
    if update.message.reply_to_message and update.message.reply_to_message.from_user:
        u = update.message.reply_to_message.from_user
        await context.bot.ban_chat_member(update.effective_chat.id, u.id)
        await update.message.reply_text(f"🚫 {esc(u.first_name)} ታግዷል።", parse_mode="HTML")


async def tban_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat or not await is_user_admin(update, context):
        return
    if update.message.reply_to_message and update.message.reply_to_message.from_user and context.args:
        mins = max(1, int(context.args[0]))
        u = update.message.reply_to_message.from_user
        await context.bot.ban_chat_member(update.effective_chat.id, u.id, until_date=datetime.now(timezone.utc) + timedelta(minutes=mins))
        await update.message.reply_text(f"⏳🚫 {esc(u.first_name)} ለ <b>{mins} ደቂቃ</b> ታግዷል።", parse_mode="HTML")


async def kick_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat or not await is_user_admin(update, context):
        return
    if update.message.reply_to_message and update.message.reply_to_message.from_user:
        u = update.message.reply_to_message.from_user
        await context.bot.ban_chat_member(update.effective_chat.id, u.id)
        await context.bot.unban_chat_member(update.effective_chat.id, u.id)
        await update.message.reply_text(f"👢 {esc(u.first_name)} ወጥቷል።", parse_mode="HTML")


async def unban_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat or not await is_user_admin(update, context):
        return
    user_id = None
    if context.args:
        arg = context.args[0].strip()
        if arg.startswith("@"):
            user_id = lookup_user_id_by_username(arg)
        else:
            try:
                user_id = int(arg)
            except ValueError:
                pass
    elif update.message.reply_to_message and update.message.reply_to_message.from_user:
        user_id = update.message.reply_to_message.from_user.id
    if user_id:
        await context.bot.unban_chat_member(update.effective_chat.id, user_id)
        set_user_warnings(update.effective_chat.id, user_id, 0)
        await update.message.reply_text("✅ እገዳ ተነስቷል።")


async def warn_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat or not await is_user_admin(update, context):
        return
    if not update.message.reply_to_message or not update.message.reply_to_message.from_user:
        return
    u = update.message.reply_to_message.from_user
    count = get_user_warnings(update.effective_chat.id, u.id) + 1
    if count >= MAX_WARNINGS:
        await context.bot.ban_chat_member(update.effective_chat.id, u.id)
        set_user_warnings(update.effective_chat.id, u.id, 0)
        await update.message.reply_text(f"🚫 {esc(u.first_name)} ታግዷል።", parse_mode="HTML")
    else:
        set_user_warnings(update.effective_chat.id, u.id, count)
        await update.message.reply_text(f"⚠️ {esc(u.first_name)} (<b>{count}/{MAX_WARNINGS}</b>)", parse_mode="HTML")


async def unwarn_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat or not await is_user_admin(update, context):
        return
    if update.message.reply_to_message and update.message.reply_to_message.from_user:
        set_user_warnings(update.effective_chat.id, update.message.reply_to_message.from_user.id, 0)
        await update.message.reply_text("✅ ማስጠንቀቂያ ተሰርዟል።")


async def mute_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat or not await is_user_admin(update, context):
        return
    if update.message.reply_to_message and update.message.reply_to_message.from_user:
        mins = int(context.args[0]) if context.args else 60
        u = update.message.reply_to_message.from_user
        await context.bot.restrict_chat_member(
            update.effective_chat.id,
            u.id,
            permissions=ChatPermissions(can_send_messages=False),
            until_date=datetime.now(timezone.utc) + timedelta(minutes=mins),
        )
        await update.message.reply_text(f"🔇 {esc(u.first_name)} ተገድቧል።", parse_mode="HTML")


async def unmute_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat or not await is_user_admin(update, context):
        return
    if update.message.reply_to_message and update.message.reply_to_message.from_user:
        u = update.message.reply_to_message.from_user
        await context.bot.restrict_chat_member(
            update.effective_chat.id,
            u.id,
            permissions=ChatPermissions(can_send_messages=True, can_send_photos=True, can_send_videos=True),
        )
        await update.message.reply_text(f"🔊 {esc(u.first_name)} ተፈቅዶለታል።", parse_mode="HTML")


async def lock_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat or not await is_user_admin(update, context):
        return
    await context.bot.set_chat_permissions(update.effective_chat.id, ChatPermissions(can_send_messages=False))
    await update.message.reply_text("🔒 ግሩፑ ተቆልፏል።")


async def unlock_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat or not await is_user_admin(update, context):
        return
    await context.bot.set_chat_permissions(
        update.effective_chat.id,
        ChatPermissions(can_send_messages=True, can_send_photos=True, can_send_videos=True),
    )
    await update.message.reply_text("🔓 ግሩፑ ተከፍቷል።")


async def slowmode_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat or not await is_user_admin(update, context):
        return
    if context.args:
        sec = 0 if context.args[0].lower() in ("off", "0") else max(0, int(context.args[0]))
        await context.bot.set_chat_slow_mode_delay(update.effective_chat.id, sec)
        await update.message.reply_text(f"🐢 Slow mode፡ <b>{sec}s</b>", parse_mode="HTML")


async def pin_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat or not await is_user_admin(update, context):
        return
    if update.message.reply_to_message:
        await context.bot.pin_chat_message(update.effective_chat.id, update.message.reply_to_message.message_id, disable_notification=True)
        await update.message.reply_text("📌 ተቀምጧል።")


async def unpin_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat or not await is_user_admin(update, context):
        return
    await context.bot.unpin_chat_message(update.effective_chat.id)
    await update.message.reply_text("📍 ተነስቷል።")


async def purge_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat or not await is_user_admin(update, context):
        return
    if update.message.reply_to_message:
        for mid in range(update.message.reply_to_message.message_id, update.message.message_id + 1):
            try:
                await context.bot.delete_message(update.effective_chat.id, mid)
            except Exception:
                pass


async def _issue_instant_warning_and_delete(update: Update, context: ContextTypes.DEFAULT_TYPE, notice_text: str) -> None:
    msg = update.message
    chat = update.effective_chat
    user = update.effective_user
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
        await context.bot.send_message(chat.id, f"🚫 {esc(user.first_name)} ታግዷል።", parse_mode="HTML")
    else:
        set_user_warnings(chat.id, user.id, count)
        await context.bot.send_message(chat.id, f"{notice_text}\n⚠️ (<b>{count}/{MAX_WARNINGS}</b>)", parse_mode="HTML")


async def message_guard_filter(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    if update.effective_user:
        remember_user(update.effective_user)

    text = update.message.text or update.message.caption or ""

    if update.effective_chat.type == "private":
        pending_pkg = context.user_data.get("awaiting_payment_ss")
        if pending_pkg:
            pkg_info = ALL_TOPUP_PACKAGES.get(pending_pkg)
            label, birr = pkg_info if pkg_info else (pending_pkg, "—")
            if update.message.photo or update.message.document:
                context.user_data["awaiting_payment_ss"] = None
                sender = update.effective_user
                sender_info = f"@{sender.username}" if sender and sender.username else str(sender.id if sender else "")
                try:
                    await context.bot.send_message(
                        chat_id=ADMIN_EXCHANGE_USERNAME,
                        text=(
                            f"🧾 <b>የክፍያ Screenshot ({esc(label)} — {esc(birr)} ብር)</b>\n"
                            f"• ከ፡ {esc(sender_info)}"
                        ),
                        parse_mode="HTML",
                    )
                    await update.message.forward(chat_id=ADMIN_EXCHANGE_USERNAME)
                except Exception as exc:
                    logging.warning(f"Forward payment proof failed: {exc}")

                await update.message.reply_text(
                    f"⏳ የላኩት <b>{esc(birr)} ብር</b> የክፍያ Screenshot ለ <b>{esc(ADMIN_EXCHANGE_USERNAME)}</b> ተልኳል።\n"
                    "Admin ክፍያውን ካረጋገጠ በኋላ ያገኛሉ።",
                    parse_mode="HTML",
                )
            else:
                await update.message.reply_text(
                    f"❌ እባክዎን የ <b>{esc(birr)} ብር</b> Telebirr ክፍያ <b>Screenshot ፎቶ</b> ይላኩ።",
                    parse_mode="HTML",
                )
            return
        return

    if text and re.search(r"(^|\s)@admin(s)?(\s|$)", text, re.IGNORECASE):
        await notify_admins_about_reply(update, context)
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
                    await _issue_instant_warning_and_delete(update, context, f"🔗🚫 <b>{user_name_esc}</b> ሊንክ ክልክል ነው።")
                    return
                if BILGINA_LONKO_PATTERN.search(text):
                    await _issue_instant_warning_and_delete(update, context, f"🚫 <b>{user_name_esc}</b> ብልግና/Lonko ክልክል ነው።")
                    return
            if LINK_PATTERN.search(text) and s["antilink"]:
                try:
                    await update.message.delete()
                except Exception:
                    pass
                return
            for word in bad_words:
                if word in lower_text:
                    await _issue_instant_warning_and_delete(update, context, f"🚫 <b>{user_name_esc}</b> ክልክል ቃል።")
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
                BotCommand("start", "ቦቱን ለመጀመር"),
                BotCommand("game", "የቦቱ መዝናኛ ጨዋታ"),
                BotCommand("dls", "DLS Diamond & Season Pass"),
                BotCommand("efootball", "eFootball Coins & Sets"),
                BotCommand("help", "የእገዛ ዝርዝር"),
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
    app.add_handler(CommandHandler("dls", dls_command))
    app.add_handler(CommandHandler("efootball", efootball_command))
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
    app.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, welcome_new_member))
    app.add_handler(MessageHandler(filters.StatusUpdate.LEFT_CHAT_MEMBER, goodbye_left_member))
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
