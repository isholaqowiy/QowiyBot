import os
import re
import uuid
import asyncio
from telethon import TelegramClient, events, Button
from telethon.sessions import StringSession
from telethon.tl.types import (
    MessageMediaPhoto,
    MessageMediaDocument,
    MessageMediaWebPage,
)
from telethon.errors import (
    SessionExpiredError,
    SessionRevokedError,
    AuthKeyUnregisteredError,
    MessageNotModifiedError,
    MessageIdInvalidError,
)
from deep_translator import GoogleTranslator

# --- ENVIRONMENT CONFIGURATION ---
API_ID = int(os.environ.get("API_ID"))
API_HASH = os.environ.get("API_HASH")
SESSION_STRING = os.environ.get("SESSION_STRING")
BOT_TOKEN = os.environ.get("BOT_TOKEN")
OWNER_ID = int(os.environ.get("OWNER_ID"))
ADMIN_ID = 7559409737  # Omar

# --- CHANNEL ROUTING ---
CHANNEL_MAP = {
    -1003745031724: -1003820544434,  # HardScalping → SCALPING JZ GOLD
    -1003189185116: -1003912710963,  # Daytrading → DAYTRADING JZ GOLD
}

# --- NAMES TO REPLACE ---
NAMES_TO_REPLACE = [
    (r"Analisis Heury,?\s*Elián\s*y\s*Jafet\s*[🧠📊🔠]*\s*",
     ""),
    (r"Analisis Heury,?\s*", ""),
    (r"Elián\s*y\s*Jafet\s*", ""),
    (r"Elián\s*", ""),
    (r"Jafet\s*", ""),
    (r"Heury\s*", ""),
]

# --- CHANNEL/BRAND NAMES TO REMOVE ---
NAMES_TO_REMOVE = [
    r"Golden\s*\"?HardScalping\"?\s*Room\s*",
    r"Golden\s*\"?Daytrading\"?\s*Room\s*",
    r"SCALPING JZ\s*💸?\s*GOLD\s*🌿?\s*",
    r"DAYTRADING JZ\s*💰?\s*GOLD\s*🌿?\s*",
    r"SCALPING JZ\s*🦅?\s*GOLD\s*🏆?\s*",
    r"SCALPING JZ\s*",
    r"DAYTRADING JZ\s*",
    r"BlockSavvyMxQ\s*",
    r"MyForexSignals\s*",
    r"HARDSCALPING\s*",
    r"Los Visionarios\s*",
    r"LOS VISIONARIOS\s*",
    r"Visionarios\s*",
]

# --- IMAGES TO BLOCK ---
BLOCKED_IMAGE_PHRASES = [
    r"los visionarios",
    r"visionarios",
    r"cuánto habrías ganado",
    r"cuanto habrias ganado",
    r"pips netos",
    r"resultado semanal",
    r"resultado acumulado",
    r"rendimiento diario",
    r"rendimiento del canal",
    r"beneficio neto",
    r"tasa de ganancia",
    r"reporte",
    r"canal vip",
    r"participantes",
    r"subscribe",
    r"suscri",
    r"únete",
    r"promotion",
    r"promo",
]

# --- PROMO / EVENT / NON-SIGNAL CONTENT (blocked for text AND images) ---
# Anything matching these is never copied, whether it arrives as plain
# text, a photo caption, or an album caption.
BLOCKED_PROMO_PHRASES = [
    r"\bzoom\b",
    r"webinar",
    r"masterclass",
    r"mentor[ií]a",
    r"\benlace\b",
    r"\blink\b",
    r"mandaremos",
    r"compartamos",
    r"no se lo pierdan",
    r"no te lo pierdas",
    r"(operar|operamos|operaremos|clase|sesi[oó]n)\s+en\s+vivo",
    r"buena oportunidad en el mercado",
    r"cuenta\s+demo",
    r"nueva\s+herramienta",
    r"\bherramienta\b",
    r"nuestro\s+indicador",
    r"indicador\s+oficial",
    r"\bcomunidad\b",
    r"unificaci[oó]n",
    r"\bcanales\b",
    r"hora\s+rd",
    r"sorteo",
    r"giveaway",
    r"\bregalo\b",
    r"\bbono\b",
    r"\boferta\b",
    r"\binvit",
    r"\breferid",
    r"whatsapp",
    r"instagram",
    r"youtube",
    r"tiktok",
    r"facebook",
    r"membres[ií]a",
    r"(?:grupo|canal|acceso|plan)\s+vip",
    r"vip\s+(?:grupo|canal|acceso)",
]

# --- VALID MESSAGES TO COPY ---
ALLOWED_PATTERNS = [
    r"señal lista",
    r"pendientes",
    r"vender\b",
    r"comprar\b",
    r"sell\b",
    r"buy\b",
    r"entrar entre",
    r"entrada",
    r"entry",
    r"xauusd",
    r"eurusd",
    r"gbpusd",
    r"usdjpy",
    r"\bsl\b",
    r"stop loss",
    r"\btp1\b",
    r"\btp2\b",
    r"\btp3\b",
    r"\btp4\b",
    r"\btp\s*\d\b",
    r"\btp\b",
    r"take profit",
    r"asegura",
    r"secure",
    r"break even",
    r"breakeven",
    r"break en",
    r"\bbe\b",
    r"colocar break",
    r"coloquen break",
    r"place break",
    r"reentrada",
    r"re.entrada",
    r"segunda entrada",
    r"2da entrada",
    r"50%",
    r"ganancias",
    r"pagando",
    r"dentro\b",
    r"seguimos",
    r"cierra",
    r"razón para",
    r"patrón",
    r"engulfing",
    r"alcanzado",
    r"invalidada",
    r"retroceso",
    r"corriendo",
    r"colocar",
    r"super entrada",
    r"hit tp",
    r"operaci[oó]n",
    r"posici[oó]n",
    r"\bpips\b",
    r"a nuestro favor",
    r"abierta",
]

# --- STRICT "REAL SIGNAL" TEST (used for every image) ---
_INSTRUMENT = r"(?:xauusd|xau/usd|xau|oro|gold|eurusd|gbpusd|usdjpy)"
_DIRECTION = r"(?:vender|comprar|sell|buy|venta|compra)"
_RE_FLAGS = re.IGNORECASE | re.DOTALL

# Real trade-update wording (TP hit, pips in favour, keep it open,
# move SL / break even, secure profit, partial close). Used so that
# genuine follow-up images and texts are NOT dropped.
_UPDATE_PATTERNS = [
    r"\btp\s*\d?\s*(?:alcanzad[oa]|hit|cumplid[oa]|tocad[oa]|logrado)",
    r"(?:alcanzad[oa]|cumplid[oa]).{0,20}\btp\s*\d?\b",
    r"\bsl\s*(?:alcanzad[oa]|hit|tocad[oa])",
    r"[+]\s*\d+(?:[.,]\d+)?\s*pips?\s+a\s+(?:nuestro|tu|su)\s+favor",
    r"\bhacia\s+el\s+tp\b",
    r"(?:no\s+cierren|dejen|mantengan|mantengamos).{0,60}(?:operaci[oó]n|posici[oó]n|entrada)",
    r"\b(?:break\s*even|breakeven|break\s+en|punto\s+de\s+equilibrio)\b",
    r"\b(?:mover|muevan|mueve|coloquen?|colocar|poner|pongan)\b.{0,30}\b(?:sl|stop\s*loss|break)\b",
    r"\basegur\w+.{0,30}(?:ganancias?|parcial|\d+\s*%|pips)",
    r"\bcerr\w+.{0,30}(?:operaci[oó]n|posici[oó]n|parcial|mitad|50\s*%)",
]

# --- SYSTEM VARIABLES ---
SETTINGS = {
    "ai_translate": False,
    "target_language": "es",
    "paused": False,
    "allow_photos": True,
    "custom_replacements": {},
    "blocked_words": [],
}

print("Starting Omar Channel Replicator Bot...")

user_client = TelegramClient(
    StringSession(SESSION_STRING), API_ID, API_HASH
)
bot_client = TelegramClient(StringSession(), API_ID, API_HASH)


# -------------------------------------------------------------------
# PERSISTENT, SHARED PAUSE STATE
# -------------------------------------------------------------------
# The pause flag used to live only in memory, so any restart or
# redeploy (or a second running copy of the bot) silently went back
# to "running". It is now ALSO saved in the userbot account's Saved
# Messages and re-read every few seconds, so /pause survives restarts
# and applies to every running copy. The local flag is always set
# FIRST, so a pause takes effect instantly even if saving is slow.
INSTANCE_ID = uuid.uuid4().hex[:6]
STATE_TAG = "MIRRORFLOW_OMAR_STATE"
_state_msg_id = None
_state_lock = asyncio.Lock()
_dirty = None  # pause value not yet saved (None = nothing pending)


async def _find_state_message():
    global _state_msg_id
    async for msg in user_client.iter_messages("me", limit=200):
        if msg.message and msg.message.startswith(STATE_TAG):
            _state_msg_id = msg.id
            return msg
    return None


async def _write_state(paused):
    global _state_msg_id
    text = f"{STATE_TAG} paused={1 if paused else 0}"
    if _state_msg_id:
        try:
            await user_client.edit_message("me", _state_msg_id, text)
            return
        except MessageNotModifiedError:
            return
        except MessageIdInvalidError:
            # The saved message was deleted: create a fresh one below.
            # (Any other error is raised so it is retried on the SAME
            # message instead of creating duplicates.)
            _state_msg_id = None
    sent = await user_client.send_message("me", text)
    _state_msg_id = sent.id


async def _flush_dirty():
    global _dirty
    if _dirty is None:
        return
    value = _dirty
    try:
        async with _state_lock:
            await asyncio.wait_for(_write_state(value), timeout=10)
        if _dirty == value:
            _dirty = None
    except Exception as e:
        print(f"⚠️ Pause state not saved yet "
              f"(local pause is active, will retry): {e}")


async def set_paused(value):
    """Apply pause/resume instantly, then persist it."""
    global _dirty
    SETTINGS["paused"] = value
    _dirty = value
    await _flush_dirty()


async def load_pause_state():
    """On startup, restore the last pause/resume choice."""
    global _dirty
    try:
        msg = await asyncio.wait_for(_find_state_message(), timeout=30)
        if msg:
            SETTINGS["paused"] = "paused=1" in msg.message
            state = "PAUSED" if SETTINGS["paused"] else "RUNNING"
            print(f"💾 Pause state restored: {state}")
        else:
            _dirty = SETTINGS["paused"]
            await _flush_dirty()
            print("💾 Pause state initialised: RUNNING")
    except Exception as e:
        print(f"⚠️ Could not load pause state (starting as is): {e}")


async def pause_sync_loop(interval=10):
    """Keep every running copy in step with the saved pause state."""
    global _dirty, _state_msg_id
    while True:
        await asyncio.sleep(interval)
        try:
            if _dirty is not None:
                await _flush_dirty()
                continue
            async with _state_lock:
                if _state_msg_id is None:
                    msg = await asyncio.wait_for(
                        _find_state_message(), timeout=15
                    )
                else:
                    msg = await asyncio.wait_for(
                        user_client.get_messages("me", ids=_state_msg_id),
                        timeout=15,
                    )
            if _dirty is not None:
                continue
            if msg is None or not getattr(msg, "message", None) \
                    or not msg.message.startswith(STATE_TAG):
                # Saved message was deleted: write the current state back.
                _state_msg_id = None
                _dirty = SETTINGS["paused"]
                continue
            remote = "paused=1" in msg.message
            if remote != SETTINGS["paused"]:
                SETTINGS["paused"] = remote
                label = "PAUSED" if remote else "RESUMED"
                print(f"🔄 Pause state synced from saved state: {label}")
        except asyncio.CancelledError:
            raise
        except Exception as e:
            print(f"⚠️ Pause sync check failed (will retry): {e}")


# -------------------------------------------------------------------
# FORMAT TRANSFORMER
# -------------------------------------------------------------------
def transform_signal_format(text):
    """
    Transforms the signal from source format to Omar's
    desired format exactly.

    Source:
    📉 VENDER XAUUSD 📉
    📍 Entrada: 4420
    ├ ❌ SL: 4424
    └ 🔒 BE: 4415
    🔄 Reentrada: 4424
    ├ ❌ SL: 4430
    └ 🔒 BE: 4420
    🎯 TP: 4414 | 4408

    Desired:
    🚨 VENDER XAUUSD 🚨
    Analisis hecho por Manuel Jimenez

    📍 ENTRAR : 4420
    STOP LOSS : 4424
    COLOCAR BREAK EN : 4415

    🔄 2da ENTRADA: 4424
    STOP LOSS: 4430
    COLOCAR BREAK EN : 4420

    🎯 TP: 4414 | 4408
    """
    if not text:
        return text

    lines = text.split('\n')
    new_lines = []
    analyst_added = False

    for line in lines:
        stripped = line.strip()
        if not stripped:
            new_lines.append('')
            continue

        # --- Direction line (VENDER/COMPRAR/SELL/BUY) ---
        # Replace leading emoji with 🚨 and trailing emoji with 🚨
        direction_match = re.match(
            r'^[^\w]*\s*((?:VENDER|COMPRAR|SELL|BUY)\s+\w+)\s*[^\w]*$',
            stripped, re.IGNORECASE
        )
        if direction_match:
            signal_text = direction_match.group(1).upper()
            # Normalize BUY/SELL to Spanish
            signal_text = re.sub(
                r'\bSELL\b', 'VENDER', signal_text
            )
            signal_text = re.sub(
                r'\bBUY\b', 'COMPRAR', signal_text
            )
            new_lines.append(f"🚨 {signal_text} 🚨")
            if not analyst_added:
                new_lines.append(
                    "Analisis hecho por Manuel Jimenez"
                )
                new_lines.append('')
                analyst_added = True
            continue

        # --- Entry line ---
        entry_match = re.match(
            r'^[📍├└|🔄\-\s]*(?:Entrada|Entry|ENTRADA|ENTRAR)\s*[:\-]?\s*(.+)$',
            stripped, re.IGNORECASE
        )
        if entry_match and '🔄' not in stripped and 'Re' not in stripped:
            value = entry_match.group(1).strip()
            new_lines.append(f"📍 ENTRAR : {value}")
            continue

        # --- Re-entry / Second entry line ---
        reentry_match = re.match(
            r'^[🔄\-\s]*(?:Reentrada|Re.?entrada|Segunda\s*Entrada|2da\s*Entrada|Second\s*Entry)\s*[:\-]?\s*(.+)$',
            stripped, re.IGNORECASE
        )
        if reentry_match:
            value = reentry_match.group(1).strip()
            new_lines.append(f"🔄 2da ENTRADA: {value}")
            continue

        # --- SL line ---
        sl_match = re.match(
            r'^[├└❌⛔🔴\-\s|]*(?:SL|Stop\s*Loss|STOP\s*LOSS)\s*[:\-]?\s*(.+)$',
            stripped, re.IGNORECASE
        )
        if sl_match:
            value = sl_match.group(1).strip()
            new_lines.append(f"STOP LOSS : {value}")
            continue

        # --- BE / Break Even line ---
        be_match = re.match(
            r'^[└🔒✅\-\s|]*(?:BE|Break\s*Even|Breakeven|BREAK\s*EN|Colocar\s*Break)\s*[:\-]?\s*(.+)$',
            stripped, re.IGNORECASE
        )
        if be_match:
            value = be_match.group(1).strip()
            new_lines.append(f"COLOCAR BREAK EN : {value}")
            continue

        # --- TP line ---
        tp_match = re.match(
            r'^[🎯✅\-\s]*(?:TP\d*|Take\s*Profit|TAKE\s*PROFIT)\s*[:\-]?\s*(.+)$',
            stripped, re.IGNORECASE
        )
        if tp_match:
            value = tp_match.group(1).strip()
            # Keep TP line as-is but with standard emoji
            new_lines.append(f"🎯 TP: {value}")
            continue

        # --- Keep other lines as-is (comments, updates etc) ---
        # Remove branch chars that look messy
        cleaned = re.sub(r'^[├└│\s]+', '', stripped)
        if cleaned:
            new_lines.append(cleaned)

    # Clean up multiple consecutive blank lines
    result_lines = []
    prev_blank = False
    for line in new_lines:
        if line == '':
            if not prev_blank:
                result_lines.append(line)
            prev_blank = True
        else:
            result_lines.append(line)
            prev_blank = False

    return '\n'.join(result_lines).strip()


# -------------------------------------------------------------------
# HELPER FUNCTIONS
# -------------------------------------------------------------------
def is_authorized(sender_id):
    return sender_id in [OWNER_ID, ADMIN_ID]


def is_audio_message(message):
    if not message.media:
        return False
    if isinstance(message.media, MessageMediaDocument):
        doc = message.media.document
        if hasattr(doc, 'mime_type') and doc.mime_type:
            if doc.mime_type.startswith('audio/'):
                return True
        if hasattr(doc, 'attributes'):
            for attr in doc.attributes:
                if type(attr).__name__ in [
                    'DocumentAttributeAudio',
                    'DocumentAttributeVoice'
                ]:
                    return True
    return False


def is_video_message(message):
    if not message.media:
        return False
    if isinstance(message.media, MessageMediaDocument):
        doc = message.media.document
        if hasattr(doc, 'mime_type') and doc.mime_type:
            if doc.mime_type.startswith('video/'):
                return True
        if hasattr(doc, 'attributes'):
            for attr in doc.attributes:
                if type(attr).__name__ == 'DocumentAttributeVideo':
                    return True
    return False


def is_photo_message(message):
    return isinstance(message.media, MessageMediaPhoto)


def is_blocked_image(text):
    if not text:
        return False
    for phrase in BLOCKED_IMAGE_PHRASES:
        if re.search(phrase, text, re.IGNORECASE):
            print(f"🚫 Blocked image: {phrase}")
            return True
    return False


def is_promo_content(text):
    """True for Zoom invites, community/indicator ads, giveaways,
    demo-account posts, social links, etc. Never copied."""
    if not text:
        return False
    for phrase in BLOCKED_PROMO_PHRASES:
        if re.search(phrase, text, re.IGNORECASE):
            print(f"🚫 Promo/event content blocked: {phrase}")
            return True
    return False


def is_allowed_message(text):
    if not text:
        return False
    for pattern in ALLOWED_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            return True
    return False


def is_strong_signal(text):
    """Much stricter than is_allowed_message. True only when the text
    clearly describes a real trade: direction + instrument/levels,
    SL + TP levels, entry + levels, or a TP update such as 'TP1'."""
    if not text:
        return False
    has_direction = re.search(rf"\b{_DIRECTION}\b", text, _RE_FLAGS)
    has_instrument = re.search(rf"\b{_INSTRUMENT}\b", text, _RE_FLAGS)
    has_sl = re.search(
        r"\b(?:sl|stop\s*loss)\b\s*:?\s*\d{3,}", text, _RE_FLAGS
    )
    has_tp = re.search(
        r"\b(?:tp\s*\d?|take\s*profit)\b\s*:?\s*\d{3,}",
        text, _RE_FLAGS
    )
    has_entry = re.search(
        r"\b(?:entrada|entrar|entry|reentrada)\b\s*:?\s*\d{3,}",
        text, _RE_FLAGS
    )
    tp_update = re.search(r"\btp\s*\d\b", text, _RE_FLAGS)

    if has_direction and (
        has_instrument or has_sl or has_tp or has_entry
    ):
        return True
    if has_sl and has_tp:
        return True
    if has_entry and (has_sl or has_tp):
        return True
    if tp_update:
        return True
    for pattern in _UPDATE_PATTERNS:
        if re.search(pattern, text, _RE_FLAGS):
            return True
    return False


def is_valid_signal_photo_caption(text):
    """An image is copied ONLY if its caption is a real trade signal
    (MT5 chart with its signal/update text) and is not promo."""
    if not text:
        return False
    if is_promo_content(text):
        return False
    if is_blocked_image(text):
        return False
    return is_strong_signal(text)


def is_blocked_word_found(text):
    if not text:
        return False
    for word in SETTINGS["blocked_words"]:
        if word.lower() in text.lower():
            return True
    return False


def has_links(text):
    if not text:
        return False
    return bool(re.search(
        r'https?://\S+|t\.me/\S+|www\.\S+',
        text, re.IGNORECASE
    ))


def clean_message(text):
    """Remove names/links then transform format."""
    if not text:
        return text

    # Step 1: Remove person names
    for pattern, replacement in NAMES_TO_REPLACE:
        text = re.sub(
            pattern, replacement, text, flags=re.IGNORECASE
        )

    # Step 2: Remove channel/brand names
    for pattern in NAMES_TO_REMOVE:
        text = re.sub(pattern, "", text, flags=re.IGNORECASE)

    # Step 3: Remove @usernames and links
    text = re.sub(r'@\w+', '', text)
    text = re.sub(
        r'https?://\S+|t\.me/\S+|www\.\S+', '', text
    )

    # Step 4: Apply custom replacements
    for old, new in SETTINGS["custom_replacements"].items():
        text = re.sub(
            re.escape(old), new, text, flags=re.IGNORECASE
        )

    # Step 5: Transform to Omar's desired format
    text = transform_signal_format(text)

    # Step 6: Translate if enabled
    if SETTINGS["ai_translate"] and text:
        try:
            translated = GoogleTranslator(
                source='auto',
                target=SETTINGS["target_language"]
            ).translate(text)
            if translated:
                text = translated
        except Exception as e:
            print(f"Translation error: {e}")

    # Step 7: Final cleanup
    text = re.sub(r'\n{3,}', '\n\n', text)
    text = text.strip()
    return text


# -------------------------------------------------------------------
# CONTROL PANEL (Pause / Resume / Status buttons)
# -------------------------------------------------------------------
def control_buttons():
    return [
        [
            Button.inline("⏸ Pause", b"pause"),
            Button.inline("▶️ Resume", b"resume"),
        ],
        [Button.inline("📊 Status", b"status")],
    ]


def panel_text(detailed=False):
    state = (
        "⏸ PAUSED — nothing is being copied"
        if SETTINGS["paused"] else "▶️ RUNNING — copying signals"
    )
    text = (
        f"🎛 **Control Panel**\n\n"
        f"• Bot State: `{state}`\n"
        f"• Instance: `{INSTANCE_ID}`"
    )
    if detailed:
        translate = (
            "✅ ON" if SETTINGS["ai_translate"] else "🛑 OFF"
        )
        photos = (
            "✅ Signal charts only"
            if SETTINGS["allow_photos"] else "🛑 OFF"
        )
        text += (
            f"\n• Translation: `{translate}`"
            f"\n• Images: `{photos}`"
            f"\n• Blocked Words: `{len(SETTINGS['blocked_words'])}`"
            f"\n\n📡 **Routing:**"
            f"\n• HardScalping Room → SCALPING JZ GOLD"
            f"\n• Daytrading Room → DAYTRADING JZ GOLD"
        )
    return text


async def safe_edit(event, text, buttons=None):
    try:
        await event.edit(text, buttons=buttons)
    except Exception as e:
        if "not modified" in str(e).lower():
            pass
        else:
            print(f"Edit error: {e}")


# -------------------------------------------------------------------
# COMMAND HANDLER
# -------------------------------------------------------------------
@bot_client.on(events.NewMessage(pattern=r'^/'))
async def command_menu(event):
    if not is_authorized(event.sender_id):
        print(f"⛔ Ignored command from unauthorized user "
              f"{event.sender_id}")
        return

    # "/pause@MirrorFlowBot" must behave exactly like "/pause".
    command = re.sub(
        r'^(/\w+)@\w+', r'\1', event.text.strip().lower()
    )
    full_text = event.text.strip()

    if command == "/start":
        await event.respond(
            "⚙️ **Channel Replicator Control Panel**\n\n"
            "Commands:\n"
            "➡️ `/help` - All commands\n"
            "➡️ `/status` - Current bot status\n"
            "➡️ `/pause` - Pause copying\n"
            "➡️ `/resume` - Resume copying\n"
            "➡️ `/ping` - Check bot is alive\n"
            "➡️ `/menu` - Pause / Resume buttons",
            buttons=control_buttons()
        )

    elif command == "/menu":
        await event.respond(
            panel_text(), buttons=control_buttons()
        )

    elif command == "/help":
        await event.respond(
            "📋 **Available Commands:**\n\n"
            "**🔧 System:**\n"
            "➡️ `/start` - Welcome message\n"
            "➡️ `/help` - Show all commands\n"
            "➡️ `/status` - Current bot status\n"
            "➡️ `/ping` - Check bot is alive\n\n"
            "**⏯ Control:**\n"
            "➡️ `/pause` - Pause all copying\n"
            "➡️ `/resume` - Resume copying\n\n"
            "**🖼 Images:**\n"
            "➡️ `/photos on` - Copy signal chart images\n"
            "➡️ `/photos off` - Never copy any image\n\n"
            "**🌐 Translation:**\n"
            "➡️ `/ai on` - Enable translation\n"
            "➡️ `/ai off` - Disable translation\n"
            "➡️ `/language es` - Spanish\n"
            "➡️ `/language en` - English\n\n"
            "**✏️ Word Management:**\n"
            "➡️ `/addword old:new` - Replace a word\n"
            "➡️ `/removeword word` - Remove replacement\n"
            "➡️ `/wordlist` - Show replacements\n"
            "➡️ `/blockword word` - Block a word\n"
            "➡️ `/unblockword word` - Unblock a word\n"
            "➡️ `/blocklist` - Show blocked words\n\n"
            "**📡 Channels:**\n"
            "➡️ `/channels` - Show channel routing\n"
        )

    elif command == "/ping":
        await event.respond(
            "🏓 **Pong!**\n"
            "✅ Bot is alive and running.\n"
            "📡 Monitoring both source channels.\n"
            f"🆔 Instance: `{INSTANCE_ID}`"
        )

    elif command == "/status":
        paused = (
            "⏸ PAUSED" if SETTINGS["paused"] else "▶️ RUNNING"
        )
        translate = (
            "✅ ON" if SETTINGS["ai_translate"] else "🛑 OFF"
        )
        photos = (
            "✅ Signal charts only"
            if SETTINGS["allow_photos"] else "🛑 OFF"
        )
        await event.respond(
            f"📊 **Current System Status:**\n\n"
            f"• Bot State: `{paused}`\n"
            f"• Instance: `{INSTANCE_ID}`\n"
            f"• Translation: `{translate}`\n"
            f"• Images: `{photos}`\n"
            f"• Language: "
            f"`{SETTINGS['target_language'].upper()}`\n"
            f"• Custom Replacements: "
            f"`{len(SETTINGS['custom_replacements'])}`\n"
            f"• Blocked Words: "
            f"`{len(SETTINGS['blocked_words'])}`\n\n"
            f"📡 **Routing:**\n"
            f"• HardScalping Room → SCALPING JZ GOLD\n"
            f"• Daytrading Room → DAYTRADING JZ GOLD",
            buttons=control_buttons()
        )

    elif command == "/pause":
        await set_paused(True)
        print("⏸ PAUSED by command — copying stopped")
        await event.respond(
            "⏸ **Bot Paused.**\n"
            "Nothing is being copied now.\n"
            "Send /resume to restart copying.\n"
            f"🆔 Instance: `{INSTANCE_ID}`",
            buttons=control_buttons()
        )

    elif command == "/resume":
        await set_paused(False)
        print("▶️ RESUMED by command — copying signals again")
        await event.respond(
            "▶️ **Bot Resumed.**\n"
            "Copying signals again.\n"
            f"🆔 Instance: `{INSTANCE_ID}`",
            buttons=control_buttons()
        )

    elif command == "/photos on":
        SETTINGS["allow_photos"] = True
        await event.respond(
            "✅ **Images ON** — only real signal charts "
            "are copied."
        )

    elif command == "/photos off":
        SETTINGS["allow_photos"] = False
        await event.respond(
            "🛑 **Images OFF** — no image will be copied."
        )

    elif command == "/ai on":
        SETTINGS["ai_translate"] = True
        await event.respond(
            f"✅ **Translation ON** → "
            f"`{SETTINGS['target_language'].upper()}`"
        )

    elif command == "/ai off":
        SETTINGS["ai_translate"] = False
        await event.respond("🛑 **Translation OFF.**")

    elif command.startswith("/language "):
        lang = command.split("/language ")[1].strip()
        supported = [
            "en", "es", "fr", "de",
            "pt", "ar", "zh", "ru", "it"
        ]
        if lang in supported:
            SETTINGS["target_language"] = lang
            await event.respond(
                f"🌐 **Language set to `{lang.upper()}`**"
            )
        else:
            await event.respond(
                f"❌ Unsupported: `{lang}`\n"
                f"Try: {', '.join(supported)}"
            )

    elif full_text.lower().startswith("/addword "):
        try:
            parts = full_text[9:].split(":")
            if len(parts) == 2:
                old_word = parts[0].strip()
                new_word = parts[1].strip()
                SETTINGS["custom_replacements"][old_word] = (
                    new_word
                )
                await event.respond(
                    f"✅ **Added:** `{old_word}` → `{new_word}`"
                )
            else:
                await event.respond(
                    "❌ Use: `/addword oldword:newword`"
                )
        except Exception:
            await event.respond(
                "❌ Use: `/addword oldword:newword`"
            )

    elif full_text.lower().startswith("/removeword "):
        word = full_text[12:].strip()
        if word in SETTINGS["custom_replacements"]:
            del SETTINGS["custom_replacements"][word]
            await event.respond(f"✅ **Removed:** `{word}`")
        else:
            await event.respond(f"❌ `{word}` not found.")

    elif command == "/wordlist":
        if SETTINGS["custom_replacements"]:
            replacements = "\n".join(
                [f"• `{k}` → `{v}`"
                 for k, v in SETTINGS[
                     "custom_replacements"
                 ].items()]
            )
            await event.respond(
                f"📝 **Replacements:**\n\n{replacements}"
            )
        else:
            await event.respond(
                "📝 None yet. Use `/addword old:new`"
            )

    elif full_text.lower().startswith("/blockword "):
        word = full_text[11:].strip()
        if word not in SETTINGS["blocked_words"]:
            SETTINGS["blocked_words"].append(word)
            await event.respond(f"🚫 **Blocked:** `{word}`")
        else:
            await event.respond(f"⚠️ Already blocked.")

    elif full_text.lower().startswith("/unblockword "):
        word = full_text[13:].strip()
        if word in SETTINGS["blocked_words"]:
            SETTINGS["blocked_words"].remove(word)
            await event.respond(f"✅ **Unblocked:** `{word}`")
        else:
            await event.respond(f"❌ Not in blocked list.")

    elif command == "/blocklist":
        if SETTINGS["blocked_words"]:
            words = "\n".join(
                [f"• `{w}`" for w in SETTINGS["blocked_words"]]
            )
            await event.respond(
                f"🚫 **Blocked Words:**\n\n{words}"
            )
        else:
            await event.respond(
                "✅ None. Use `/blockword word`"
            )

    elif command == "/channels":
        await event.respond(
            "📡 **Channel Routing:**\n\n"
            "**Source 1:** Golden\"HardScalping\"Room\n"
            "**Destination 1:** SCALPING JZ GOLD\n\n"
            "**Source 2:** Golden\"Daytrading\"Room\n"
            "**Destination 2:** DAYTRADING JZ GOLD"
        )


# -------------------------------------------------------------------
# BUTTON HANDLER (Pause / Resume / Status)
# -------------------------------------------------------------------
@bot_client.on(events.CallbackQuery())
async def button_handler(event):
    if not is_authorized(event.sender_id):
        await event.answer("❌ Not authorized", alert=True)
        return

    data = event.data.decode("utf-8")

    if data == "pause":
        await set_paused(True)
        print("⏸ PAUSED by button — copying stopped")
        await event.answer("⏸ Bot paused")
    elif data == "resume":
        await set_paused(False)
        print("▶️ RESUMED by button — copying signals again")
        await event.answer("▶️ Bot resumed")
    elif data == "status":
        await event.answer("📊 Status")
    else:
        await event.answer()
        return

    await safe_edit(
        event,
        panel_text(detailed=(data == "status")),
        buttons=control_buttons(),
    )


# -------------------------------------------------------------------
# ALBUM HANDLER
# -------------------------------------------------------------------
@user_client.on(events.Album(chats=list(CHANNEL_MAP.keys())))
async def album_handler(event):
    if SETTINGS["paused"]:
        print("⏸ Skipped album: bot is paused")
        return

    source_id = event.chat_id
    destination_id = CHANNEL_MAP.get(source_id)
    if not destination_id:
        return

    if not SETTINGS["allow_photos"]:
        print("⏭️ Skipped album: images are OFF")
        return

    for msg in event.messages:
        if is_audio_message(msg) or is_video_message(msg):
            print("⏭️ Skipped album: audio/video")
            return

    # ANY caption in the album that is promo/event/blocked kills the
    # whole album. At least one caption must be a real signal.
    caption = None
    for msg in event.messages:
        if not msg.message:
            continue
        raw = msg.message
        if is_promo_content(raw):
            print("⏭️ Skipped album: promo/event content")
            return
        if is_blocked_image(raw):
            print("⏭️ Skipped album: blocked image")
            return
        if is_blocked_word_found(raw):
            print("⏭️ Skipped album: blocked word")
            return
        if caption is None and is_valid_signal_photo_caption(raw):
            caption = clean_message(raw)

    if caption is None:
        print("⏭️ Skipped album: no real signal caption")
        return

    media_files = [
        msg.media for msg in event.messages
        if is_photo_message(msg)
    ]

    if media_files:
        try:
            await user_client.send_file(
                destination_id,
                media_files,
                caption=caption
            )
            print(f"✅ Album sent → {destination_id}")
        except Exception as e:
            print(f"❌ Album failed: {e}")


# -------------------------------------------------------------------
# SINGLE MESSAGE HANDLER
# -------------------------------------------------------------------
@user_client.on(events.NewMessage(chats=list(CHANNEL_MAP.keys())))
async def replication_engine(event):
    if SETTINGS["paused"]:
        print("⏸ Skipped message: bot is paused")
        return

    source_id = event.chat_id
    destination_id = CHANNEL_MAP.get(source_id)
    if not destination_id:
        return

    if event.message.grouped_id:
        return

    if is_audio_message(event.message):
        print("⏭️ Skipped: audio")
        return

    if is_video_message(event.message):
        print("⏭️ Skipped: video")
        return

    raw_text = event.message.message
    media = event.message.media
    # A link preview (web page card) is NOT real media — treat it as
    # plain text so it goes through the normal text filters.
    has_real_media = (
        media is not None
        and not isinstance(media, MessageMediaWebPage)
    )
    is_photo = is_photo_message(event.message)

    if not raw_text and not has_real_media:
        return

    # Promo / event / non-signal content is never copied.
    if raw_text and is_promo_content(raw_text):
        print("⏭️ Skipped: promo/event content")
        return

    if is_photo:
        # Images: only real signal charts with a real signal caption.
        if not SETTINGS["allow_photos"]:
            print("⏭️ Skipped: images are OFF")
            return
        if not raw_text:
            print("⏭️ Skipped: photo with no caption")
            return
        if not is_valid_signal_photo_caption(raw_text):
            print("⏭️ Skipped: photo is not a real signal")
            return
        if is_blocked_word_found(raw_text):
            print("⏭️ Skipped: blocked word")
            return
    else:
        # Plain text, link previews, and captions of other media.
        if not raw_text:
            return
        if not (
            is_allowed_message(raw_text)
            or is_strong_signal(raw_text)
        ):
            print("⏭️ Skipped: not allowed message")
            return
        if has_links(raw_text):
            print("⏭️ Skipped: has links")
            return
        if is_blocked_word_found(raw_text):
            print("⏭️ Skipped: blocked word")
            return

    # Process
    final_text = clean_message(raw_text) if raw_text else None

    try:
        if is_photo:
            await user_client.send_file(
                destination_id,
                event.message.media,
                caption=final_text
            )
        else:
            if not final_text:
                return
            await user_client.send_message(
                destination_id,
                final_text
            )
        print(f"✅ Mirrored: {source_id} → {destination_id}")
    except Exception as e:
        print(f"❌ Delivery failed: {e}")


# -------------------------------------------------------------------
# RESILIENT CLIENT RUNNER
# -------------------------------------------------------------------
async def run_client_forever(client, name, start_kwargs=None):
    backoff = 5
    while True:
        try:
            if not client.is_connected():
                await client.connect()

            if start_kwargs is not None:
                await client.start(**start_kwargs)
            else:
                if not await client.is_user_authorized():
                    print(
                        f"❌ {name} session invalid/expired!\n"
                        "Please generate a new session string."
                    )
                    return

            print(f"✅ {name} connected.")
            backoff = 5
            await client.run_until_disconnected()
            print(f"⚠️ {name} disconnected. Reconnecting...")

        except (
            SessionExpiredError,
            SessionRevokedError,
            AuthKeyUnregisteredError,
        ) as e:
            print(f"❌ Fatal session error on {name}: {e}")
            return
        except Exception as e:
            print(f"⚠️ {name} error: {e}")
            print(f"🔄 Retrying {name} in {backoff}s...")
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 30)


# -------------------------------------------------------------------
# MAIN
# -------------------------------------------------------------------
async def main():
    print("Connecting userbot...")
    await user_client.connect()

    try:
        if not await user_client.is_user_authorized():
            print("❌ Session string invalid or expired!")
            return
    except (
        SessionExpiredError,
        SessionRevokedError,
        AuthKeyUnregisteredError,
    ) as e:
        print(f"❌ Session error: {e}")
        return

    print("✅ Userbot connected and authorized.")
    await load_pause_state()
    print("📡 Source 1: Golden\"HardScalping\"Room")
    print("📡 Source 2: Golden\"Daytrading\"Room")

    await bot_client.start(bot_token=BOT_TOKEN)
    print("✅ Bot control panel connected.")

    print("\n🚀 Omar Channel Replicator Bot RUNNING!")
    print("📡 HardScalping Room → SCALPING JZ GOLD")
    print("📡 Daytrading Room → DAYTRADING JZ GOLD")
    print("✏️ Signal format: Omar's custom format")
    print("🖼 Images: real signal charts only\n")

    sync_task = asyncio.create_task(pause_sync_loop())
    try:
        await asyncio.gather(
            run_client_forever(user_client, "Userbot"),
            run_client_forever(
                bot_client, "Bot",
                start_kwargs={"bot_token": BOT_TOKEN}
            ),
        )
    finally:
        sync_task.cancel()


if __name__ == "__main__":
    asyncio.run(main())
