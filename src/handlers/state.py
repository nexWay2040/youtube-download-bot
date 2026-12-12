"""Shared runtime state for Telegram handlers."""

import asyncio
from collections import defaultdict
from typing import Dict, Optional

from telethon import TelegramClient

from .. import config
from ..database import db
from ..downloader import detect_audio_tracks, extract_info_async, get_available_tiers, is_shorts_url
from ..utils import CancelToken, translate_title_to_ru


class BotRuntime:
    def __init__(self) -> None:
        self.bot: Optional[TelegramClient] = None
        self.user_client: Optional[TelegramClient] = None
        self.is_premium: bool = False
        self.bot_username: str = ""
        self.owner_id: int = config.OWNER_ID
        self.upload_semaphore = asyncio.Semaphore(1)
        self.cancel_tokens: Dict[str, CancelToken] = {}
        self.active_user_tasks: Dict[int, int] = defaultdict(int)
        self.active_task_keys: set = set()


runtime = BotRuntime()


async def get_or_restore_meta(vid: str) -> Optional[dict]:
    """Fetch video metadata from persistent DB/LRU cache, or transparently re-fetch by video ID."""
    meta = db.get_video_meta(vid)
    if meta:
        return meta

    if not vid or vid.startswith("pl_") or len(vid) != 11:
        return None

    url = f"https://www.youtube.com/watch?v={vid}"
    try:
        info = await extract_info_async(url)
        if not info or info.get("is_live"):
            return None
        orig_title = info.get("title") or info.get("alt_title") or f"Video {vid}"
        ru_title = await translate_title_to_ru(orig_title)
        tiers = get_available_tiers(info)
        audio_info = detect_audio_tracks(info)
        selected_lang = "ru" if audio_info["has_official_dub"] else "orig"
        meta = {
            "url": url,
            "title": orig_title,
            "translated_title": ru_title,
            "uploader": info.get("uploader", "Unknown"),
            "duration": int(info.get("duration") or 0),
            "is_short": is_shorts_url(url, info),
            "max_quality": tiers[0] if tiers else 720,
            "tiers": tiers,
            "audio_info": audio_info,
            "selected_lang": selected_lang,
        }
        db.set_video_meta(vid, meta)
        return meta
    except Exception:
        return None
