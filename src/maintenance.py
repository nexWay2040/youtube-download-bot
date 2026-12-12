"""Background maintenance loop: cookie checks, PyPI yt-dlp updates, and DB meta cleanup."""

import asyncio
import json
import time
from typing import Optional

import yt_dlp

from . import config
from .cookies import check_cookies_broken
from .database import db
from .downloader import ytdlp_opts
from .logger import Colors, term_log
from .utils import http_get_bytes


def check_ytdlp_outdated() -> Optional[str]:
    """Compare installed yt-dlp version against latest PyPI release (proxy-aware)."""
    try:
        current = getattr(yt_dlp.version, "__version__", None) or "unknown"
        raw = http_get_bytes(
            "https://pypi.org/pypi/yt-dlp/json",
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=10,
            use_ytdlp_proxy=True,
        )
        data = json.loads(raw.decode("utf-8"))
        latest = data.get("info", {}).get("version")
        if latest and current != "unknown" and latest != current:
            return (
                f"⚠️ Installed `yt-dlp` is `{current}`, latest on PyPI is `{latest}`.\n"
                f"Update with: `pip install -U yt-dlp` and restart the bot."
            )
    except Exception as exc:
        term_log("⚠️ YT-DLP CHECK", f"PyPI version check failed: {exc}", Colors.YELLOW)
    return None


async def maintenance_loop(bot_client, owner_id: int) -> None:
    """Periodically check cookies, yt-dlp version, and purge expired video_meta entries."""
    last_ytdlp_check = 0.0
    cookie_sec = config.COOKIE_CHECK_INTERVAL_HOURS * 3600
    ytdlp_sec = config.YTDLP_CHECK_INTERVAL_HOURS * 3600

    while True:
        try:
            purged = db.purge_expired_video_meta()
            if purged:
                term_log("🧹 META PURGE", f"Removed {purged} expired video metadata entries", Colors.DIM)

            cookie_issue = await asyncio.to_thread(check_cookies_broken, ytdlp_opts)
            if cookie_issue and owner_id:
                term_log("⚠️ COOKIES", "Cookie check failed, notifying owner", Colors.YELLOW)
                try:
                    await bot_client.send_message(owner_id, cookie_issue, parse_mode="markdown")
                except Exception:
                    pass

            now = time.time()
            if now - last_ytdlp_check >= ytdlp_sec:
                last_ytdlp_check = now
                update_issue = await asyncio.to_thread(check_ytdlp_outdated)
                if update_issue and owner_id:
                    try:
                        await bot_client.send_message(owner_id, update_issue, parse_mode="markdown")
                    except Exception:
                        pass
        except Exception as exc:
            term_log("⚠️ MAINTENANCE", f"Background check error: {exc}", Colors.YELLOW)

        await asyncio.sleep(cookie_sec)
