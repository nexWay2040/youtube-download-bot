"""Telegram Premium animated custom emoji resolver, message entity enhancer, and styled buttons."""

import asyncio
from typing import Dict, List, Optional, Tuple

from telethon import TelegramClient, functions, helpers, types
from telethon.tl.custom import Button

from . import config
from .database import db
from .logger import Colors, term_log

# All UI & monitor icons used across bot messages, captions, and buttons (country flags stay native)
UI_EMOJIS = [
    "🎬", "⚡", "💎", "👑", "👥", "🗑", "🎵", "🤖", "🌐", "❌", "✅",
    "📊", "🔍", "✂️", "🔄", "❓", "ℹ️", "📥", "🚀", "⏳", "👋", "📚",
    "📜", "🔧", "🛡", "💬", "👤", "⏱", "📐", "🧬", "🔊", "🔔", "⛔",
    "🎥", "📱", "💥", "🚫", "📝", "◀️", "▶️", "🔙", "⚠️", "🧹", "📭", "➖",
    "🎮", "🧠", "👀", "🏆", "⛺", "👻", "🔗", "➕", "📺", "✏️", "📤",
    "📦", "💾", "🎞", "👇", "📁", "⚙️", "🔥", "⭐", "✨", "🛑",
]

# Country flags and digit keycaps stay native so pack badge/calendar numbers never collide
_NATIVE_KEEP_EMOJIS = {
    "🇬🇧", "🇷🇺",
    *{f"{d}\u20e3" for d in "0123456789"},
    *{f"{d}\ufe0f\u20e3" for d in "0123456789"},
}

THEME_MARKER_KEY = "__theme_adaptive_v2__"
THEME_MARKER_VAL = 2

# Cohesive single-style Telegram Adaptive Animated Vector UI packs (text_color=True, tgs vector icons)
UNIFORM_ADAPTIVE_PACKS = (
    "tgandroidicons",
    "tgiosicons",
    "UnigramIcons",
    "DMJTGWebAicons",
    "vector_icons_by_fStikBot",
    "AdaptiveIcons",
)
PRIMARY_INSTALL_PACKS = ("tgandroidicons", "tgiosicons")

# Semantic aliases resolved STRICTLY within the same adaptive vector icon family
_EMOJI_FALLBACK_ALIASES: Dict[str, str] = {
    "🎬": "🎥",
    "🚀": "⚡",
    "📚": "📁",
    "📜": "📝",
    "🔧": "⚙️",
    "📐": "📊",
    "🧬": "ℹ️",
    "⛔": "🚫",
    "💥": "⚠️",
    "🧹": "🗑",
    "🔙": "◀️",
    "⏳": "⏱",
    "🧠": "💡",
    "🏆": "⭐",
    "⛺": "📍",
    "👇": "⬇️",
    "🛑": "❌",
    "🎞": "🎥",
    "📺": "🎥",
    "💾": "📁",
    "📦": "📁",
    "🎮": "⭐",
    "👻": "👀",
    "🔥": "⚡",
    "✏️": "📝",
    "🔍": "🔎",
    "📭": "📁",
}

_emoji_map: Dict[str, int] = {}
_premium_active: bool = False


def _expand_emoji_variants(raw: Dict[str, int], apply_fallbacks: bool = True) -> Dict[str, int]:
    """Normalize custom emoji map with stripped & FE0F variants plus cohesive semantic fallbacks."""
    clean: Dict[str, int] = {}
    for k, v in raw.items():
        if not k or k.startswith("__") or k in _NATIVE_KEEP_EMOJIS:
            continue
        doc_id = int(v)
        clean.setdefault(k, doc_id)
        stripped = k.replace("\ufe0f", "")
        if stripped and stripped not in _NATIVE_KEEP_EMOJIS:
            clean.setdefault(stripped, doc_id)
        if k.endswith("\u20e3") and "\ufe0f" not in k and len(k) >= 2:
            fe_keycap = f"{k[0]}\ufe0f\u20e3"
            clean.setdefault(fe_keycap, doc_id)
        elif "\ufe0f" not in k and len(k) == 1:
            clean.setdefault(k + "\ufe0f", doc_id)

    if apply_fallbacks:
        for emo, fallback in _EMOJI_FALLBACK_ALIASES.items():
            if emo in _NATIVE_KEEP_EMOJIS or emo in clean:
                continue
            stripped = emo.replace("\ufe0f", "")
            if stripped in clean:
                clean.setdefault(emo, clean[stripped])
                continue
            fb_id = clean.get(fallback) or clean.get(fallback.replace("\ufe0f", ""))
            if fb_id is not None:
                clean[emo] = fb_id
                if stripped:
                    clean.setdefault(stripped, fb_id)
    return clean


def _filter_emoji_map(raw: Dict[str, int]) -> Dict[str, int]:
    return _expand_emoji_variants(raw, apply_fallbacks=True)


def set_premium_emoji_state(active: bool, mapping: Optional[Dict[str, int]] = None) -> None:
    global _premium_active, _emoji_map
    _premium_active = bool(active and config.USE_PREMIUM_EMOJI)
    if mapping is not None:
        _emoji_map = _filter_emoji_map(mapping)


def is_premium_emoji_active() -> bool:
    return _premium_active and config.USE_PREMIUM_EMOJI and bool(_emoji_map)


def get_emoji_id(emoji: str) -> Optional[int]:
    if not emoji or emoji.startswith("__") or emoji in _NATIVE_KEEP_EMOJIS:
        return None
    if emoji in _emoji_map:
        return _emoji_map[emoji]
    stripped = emoji.replace("\ufe0f", "")
    return _emoji_map.get(stripped)


async def sync_premium_emojis(user_client: Optional[TelegramClient], is_premium: bool) -> Dict[str, int]:
    """Load unified adaptive UI custom emoji IDs or install/sync them via Premium userbot."""
    global _emoji_map, _premium_active
    cached = db.get_emoji_map()
    _emoji_map = _filter_emoji_map(cached)
    _premium_active = bool(is_premium and config.USE_PREMIUM_EMOJI)

    if not _premium_active or user_client is None:
        return _emoji_map

    theme_ok = int(cached.get(THEME_MARKER_KEY, 0) or 0) == THEME_MARKER_VAL
    missing = [e for e in UI_EMOJIS if e not in _emoji_map and e.replace("\ufe0f", "") not in _emoji_map]
    if theme_ok and not missing:
        return _emoji_map

    # Clear legacy mixed packs before installing & caching the unified adaptive icon theme
    if not theme_ok:
        db.clear_emoji_map()
        _emoji_map.clear()

    # Ensure primary adaptive icon packs are installed on the user's Telegram account
    for pack_name in PRIMARY_INSTALL_PACKS:
        try:
            await user_client(
                functions.messages.InstallStickerSetRequest(
                    stickerset=types.InputStickerSetShortName(short_name=pack_name),
                    archived=False,
                )
            )
        except Exception:
            pass

    discovered: Dict[str, int] = {}

    # 1. Fetch every pack in UNIFORM_ADAPTIVE_PACKS in priority order (first-pack-wins)
    for pack_name in UNIFORM_ADAPTIVE_PACKS:
        try:
            ss = await user_client(
                functions.messages.GetStickerSetRequest(
                    stickerset=types.InputStickerSetShortName(short_name=pack_name),
                    hash=0,
                )
            )
            for pack in getattr(ss, "packs", []) or []:
                emo = getattr(pack, "emoticon", "") or ""
                docs = getattr(pack, "documents", []) or []
                if emo and emo not in _NATIVE_KEEP_EMOJIS and docs:
                    doc_id = int(docs[0])
                    discovered.setdefault(emo, doc_id)
                    stripped = emo.replace("\ufe0f", "")
                    if stripped and stripped not in _NATIVE_KEEP_EMOJIS:
                        discovered.setdefault(stripped, doc_id)
            await asyncio.sleep(0.05)
        except Exception:
            continue

    # 2. Apply semantic fallback aliases strictly within the same adaptive vector family
    merged_preview = {**_emoji_map, **discovered}
    for emo, fallback in _EMOJI_FALLBACK_ALIASES.items():
        if emo in _NATIVE_KEEP_EMOJIS:
            continue
        if emo not in merged_preview and emo.replace("\ufe0f", "") not in merged_preview:
            fb_id = merged_preview.get(fallback) or merged_preview.get(fallback.replace("\ufe0f", ""))
            if fb_id:
                discovered[emo] = int(fb_id)
                stripped = emo.replace("\ufe0f", "")
                if stripped and stripped != emo:
                    discovered[stripped] = int(fb_id)

    clean_discovered = _filter_emoji_map(discovered)
    if clean_discovered:
        _emoji_map.update(clean_discovered)
        to_persist = dict(clean_discovered)
        to_persist[THEME_MARKER_KEY] = THEME_MARKER_VAL
        db.save_emoji_map(to_persist)
        term_log(
            "✨ EMOJI",
            f"Synced {len(clean_discovered)} unified Telegram Premium adaptive icon IDs",
            Colors.MAGENTA,
        )

    return _emoji_map


def emojify_text_and_entities(
    plain_text: str,
    entities: Optional[List[types.TypeMessageEntity]] = None,
    emoji_map: Optional[Dict[str, int]] = None,
    max_custom_emojis: int = 25,
) -> Tuple[str, List[types.TypeMessageEntity]]:
    """Attach MessageEntityCustomEmoji entities for known emojis using exact UTF-16 offsets."""
    emap = _emoji_map if emoji_map is None else _expand_emoji_variants(emoji_map, apply_fallbacks=False)
    out_entities = list(entities or [])
    if not plain_text or not emap:
        return plain_text, out_entities

    # Track occupied UTF-16 ranges (code blocks or existing custom emojis)
    blocked_ranges: List[Tuple[int, int]] = []
    for ent in out_entities:
        if isinstance(ent, (types.MessageEntityCode, types.MessageEntityPre, types.MessageEntityCustomEmoji)):
            blocked_ranges.append((ent.offset, ent.offset + ent.length))

    def _is_blocked(start: int, end: int) -> bool:
        return any(not (end <= b_s or start >= b_e) for b_s, b_e in blocked_ranges)

    # Sort keys longest-first so variation selectors (e.g. ✂️) match before base char (✂)
    keys = sorted(
        (k for k in emap.keys() if k and not k.startswith("__") and k not in _NATIVE_KEEP_EMOJIS),
        key=len,
        reverse=True,
    )
    added = 0
    utf16_offset = 0
    i = 0
    n = len(plain_text)

    while i < n and added < max_custom_emojis:
        matched_key = None
        for k in keys:
            if plain_text.startswith(k, i):
                matched_key = k
                break

        if matched_key:
            end_i = i + len(matched_key)
            if end_i < n and plain_text[end_i] == "\ufe0f":
                end_i += 1
            matched_slice = plain_text[i:end_i]
            u_len = len(helpers.add_surrogate(matched_slice))
            if not _is_blocked(utf16_offset, utf16_offset + u_len):
                out_entities.append(
                    types.MessageEntityCustomEmoji(
                        offset=utf16_offset,
                        length=u_len,
                        document_id=int(emap[matched_key]),
                    )
                )
                blocked_ranges.append((utf16_offset, utf16_offset + u_len))
                added += 1
            i = end_i
            utf16_offset += u_len
        else:
            ch = plain_text[i]
            utf16_offset += len(helpers.add_surrogate(ch))
            i += 1

    return plain_text, out_entities


def install_premium_emoji_hook(bot_client: TelegramClient) -> None:
    """Transparently enhance all outgoing bot text messages with Telegram Premium animated emojis."""
    if getattr(bot_client, "_premium_emoji_hooked", False):
        return

    orig_parse = bot_client._parse_message_text

    async def _wrapped_parse(message, parse_mode):
        text, entities = await orig_parse(message, parse_mode)
        if is_premium_emoji_active() and text:
            text, entities = emojify_text_and_entities(text, entities)
        return text, entities

    bot_client._parse_message_text = _wrapped_parse
    bot_client._premium_emoji_hooked = True


def _split_leading_emoji(text: str) -> Tuple[Optional[int], str]:
    """Extract leading UI emoji -> (custom_emoji_doc_id, label_without_leading_emoji)."""
    if not is_premium_emoji_active() or not text:
        return None, text
    keys = sorted(
        (k for k in _emoji_map.keys() if k and not k.startswith("__") and k not in _NATIVE_KEEP_EMOJIS),
        key=len,
        reverse=True,
    )
    for k in keys:
        if text.startswith(k):
            end_idx = len(k)
            if end_idx < len(text) and text[end_idx] == "\ufe0f":
                end_idx += 1
            rest = text[end_idx:].lstrip()
            if rest:
                return int(_emoji_map[k]), rest
    return None, text


def pbtn_inline(text: str, data=None, style: Optional[str] = None):
    """Create an inline button with optional Telegram Premium animated icon + color style."""
    icon_id, clean_text = _split_leading_emoji(text)
    return Button.inline(clean_text, data, style=style, icon=icon_id)


def pbtn_text(
    text: str,
    resize: Optional[bool] = None,
    single_use: Optional[bool] = None,
    selective: Optional[bool] = None,
    persistent: Optional[bool] = None,
    placeholder: Optional[str] = None,
    style: Optional[str] = None,
):
    """Create a reply keyboard button with optional Telegram Premium animated icon."""
    icon_id, clean_text = _split_leading_emoji(text)
    return Button.text(
        clean_text,
        resize=resize,
        single_use=single_use,
        selective=selective,
        persistent=persistent,
        placeholder=placeholder,
        style=style,
        icon=icon_id,
    )
