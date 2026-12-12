# -*- coding: utf-8 -*-
"""Channel Monitor v2 — Thin entrypoint."""

import asyncio
import os
import subprocess
import sys

from telethon import TelegramClient

from src import config
from src.database import db
from src.logger import Colors, term_log
from src.monitor import service
from src.monitor.handlers import register_monitor_handlers
from src.premium_emoji import install_premium_emoji_hook, set_premium_emoji_state, sync_premium_emojis
from src.utils import cleanup_dir_on_boot


async def main() -> None:
    if not service.MONITOR_BOT_TOKEN:
        term_log("⛔ CRITICAL", "MONITOR_BOT_TOKEN is missing in .env", Colors.RED)
        sys.exit(1)

    try:
        subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True, check=True)
    except Exception:
        term_log("⛔ CRITICAL", "FFmpeg not found on PATH!", Colors.RED)
        sys.exit(1)

    cleanup_dir_on_boot(config.MONITOR_DOWNLOAD_DIR)
    mon_session = os.path.join(config.DATA_DIR, "monitor_session")
    client = TelegramClient(mon_session, config.API_ID, config.API_HASH, proxy=config.get_telethon_proxy())
    await client.start(bot_token=service.MONITOR_BOT_TOKEN)

    is_prem = False
    if service.MONITOR_USE_USERBOT:
        try:
            u_session = os.path.join(config.DATA_DIR, service.MONITOR_USER_SESSION)
            service.user_client = TelegramClient(u_session, config.API_ID, config.API_HASH, proxy=config.get_telethon_proxy())
            await service.user_client.start()
            me_u = await service.user_client.get_me()
            is_prem = bool(getattr(me_u, "premium", False))
            term_log("💎 MONITOR", f"Userbot connected: {me_u.first_name}", core_color := Colors.GREEN)
        except Exception as exc:
            term_log("⚠️ MONITOR", f"Userbot disabled: {exc}", Colors.YELLOW)
            service.user_client = None

    await sync_premium_emojis(service.user_client, is_prem)
    if not is_prem and db.get_emoji_map():
        set_premium_emoji_state(True)
    install_premium_emoji_hook(client)
    if service.user_client:
        install_premium_emoji_hook(service.user_client)

    service.migrate_legacy_channels_json()
    synced = await service.sync_all_target_channels()
    if synced:
        term_log("🔄 MONITOR", f"Synced {synced} already posted video(s)", Colors.CYAN)

    me = await client.get_me()
    n = len(db.monitor_list_channels())
    term_log("🟢 MONITOR READY", f"@{me.username} watching {n} channel(s) -> {service.TARGET_CHANNEL}", Colors.GREEN)

    register_monitor_handlers(client)
    asyncio.create_task(service.poll_loop(client))
    await client.run_until_disconnected()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        db.close()
        term_log("🛑 MONITOR", "Stopped gracefully.", Colors.YELLOW)
