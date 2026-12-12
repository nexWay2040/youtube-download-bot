# -*- coding: utf-8 -*-
"""YouTube Download Bot v2 — Thin entrypoint."""

import asyncio
import os
import subprocess
import sys

from telethon import TelegramClient, functions, types

from src import config
from src.database import db
from src.handlers import setup_handlers
from src.handlers.state import runtime
from src.i18n import ct
from src.logger import Colors, cprint, log_banner, term_log
from src.maintenance import maintenance_loop
from src.premium_emoji import install_premium_emoji_hook, sync_premium_emojis
from src.tui import run_menu, should_skip_menu, wait_key
from src.utils import cleanup_dir_on_boot


async def start_bot() -> None:
    lang = config.BOT_DEFAULT_LANG
    runtime.owner_id = config.OWNER_ID
    proxy = config.get_telethon_proxy()

    removed, freed_mb = cleanup_dir_on_boot(config.BOT_DOWNLOAD_DIR)
    if removed:
        term_log("🧹 CLEANUP", ct("cleanup_log", lang, n=removed, mb=freed_mb), Colors.CYAN)

    if not config.BOT_TOKEN:
        term_log("⛔ CRITICAL", "BOT_TOKEN is missing in .env", Colors.RED)
        sys.exit(1)
    if not config.API_ID or not config.API_HASH:
        term_log("⛔ CRITICAL", "API_ID / API_HASH are missing in .env", Colors.RED)
        sys.exit(1)

    term_log("🚀 INIT", ct("init_bot", lang), Colors.CYAN)
    bot_session = os.path.join(config.DATA_DIR, "bot_session")
    runtime.bot = TelegramClient(bot_session, config.API_ID, config.API_HASH, proxy=proxy)
    await runtime.bot.start(bot_token=config.BOT_TOKEN)
    me = await runtime.bot.get_me()
    runtime.bot_username = me.username or ""
    term_log("🤖 BOT", ct("bot_auth", lang, uname=runtime.bot_username, uid=me.id), Colors.GREEN)

    if config.USE_USERBOT:
        term_log("💎 USERBOT", ct("ub_connect", lang), Colors.CYAN)
        user_session = os.path.join(config.DATA_DIR, "user_session")
        runtime.user_client = TelegramClient(user_session, config.API_ID, config.API_HASH, proxy=proxy)
        await runtime.user_client.start()
        ume = await runtime.user_client.get_me()
        if runtime.owner_id == 0:
            runtime.owner_id = ume.id
            config.OWNER_ID = ume.id
            config.update_env("OWNER_ID", str(config.OWNER_ID))
        runtime.is_premium = bool(getattr(ume, "premium", False))
        config.PREMIUM_USERS.add(runtime.owner_id)
        prem_str = ct("prem_yes", lang) if runtime.is_premium else ct("prem_no", lang)
        term_log(
            "💎 USERBOT",
            ct("ub_info", lang, name=ume.first_name, prem=prem_str),
            Colors.GREEN if runtime.is_premium else Colors.YELLOW,
        )
    else:
        term_log("📦 STANDALONE", ct("standalone", lang), Colors.YELLOW)

    try:
        ver = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True, check=True)
        first_line = ver.stdout.splitlines()[0] if ver.stdout else "FFmpeg OK"
        term_log("🎥 FFMPEG", f"{first_line} | Direct Copy", Colors.GREEN)
    except Exception:
        term_log("⛔ CRITICAL", ct("ffmpeg_missing", lang), Colors.RED)
        sys.exit(1)

    await sync_premium_emojis(runtime.user_client, runtime.is_premium)
    install_premium_emoji_hook(runtime.bot)
    setup_handlers(runtime.bot)
    await _register_bot_commands(runtime.bot, runtime.owner_id)
    asyncio.create_task(maintenance_loop(runtime.bot, runtime.owner_id))
    term_log("🟢 READY", ct("ready", lang), Colors.GREEN)
    await runtime.bot.run_until_disconnected()


async def _register_bot_commands(client: TelegramClient, owner_id: int) -> None:
    """Register native Telegram Menu commands for both Desktop and Mobile clients."""
    user_cmds_ru = [
        types.BotCommand("start", "Главное меню и кнопки"),
        types.BotCommand("menu", "Показать нижнюю клавиатуру"),
        types.BotCommand("help", "Инструкция по использованию"),
        types.BotCommand("lang", "Сменить язык (RU / EN)"),
        types.BotCommand("sponsorblock", "Вырезать рекламу SponsorBlock"),
    ]
    user_cmds_en = [
        types.BotCommand("start", "Main menu & buttons"),
        types.BotCommand("menu", "Show bottom reply keyboard"),
        types.BotCommand("help", "How to use the bot"),
        types.BotCommand("lang", "Switch language (EN / RU)"),
        types.BotCommand("sponsorblock", "Toggle SponsorBlock ad removal"),
    ]
    admin_cmds = user_cmds_ru + [
        types.BotCommand("admin", "Панель администратора"),
        types.BotCommand("cache", "Управление кэшем роликов"),
        types.BotCommand("users", "Список пользователей"),
        types.BotCommand("whitelist", "Белый список 4 ГБ"),
    ]
    try:
        await client(functions.bots.SetBotCommandsRequest(
            scope=types.BotCommandScopeDefault(), lang_code="", commands=user_cmds_ru
        ))
        await client(functions.bots.SetBotCommandsRequest(
            scope=types.BotCommandScopeDefault(), lang_code="en", commands=user_cmds_en
        ))
        for admin_uid in ({owner_id} | set(config.ADMIN_IDS)):
            if not admin_uid:
                continue
            try:
                peer = await client.get_input_entity(admin_uid)
                await client(functions.bots.SetBotCommandsRequest(
                    scope=types.BotCommandScopePeer(peer=peer), lang_code="", commands=admin_cmds
                ))
            except Exception:
                pass
    except Exception:
        pass


if __name__ == "__main__":
    force_menu = any(a in ("menu", "--menu", "-m", "config", "--config") for a in sys.argv[1:])
    if not force_menu and should_skip_menu(sys.argv[1:]):
        log_banner(config.BOT_DEFAULT_LANG)
        term_log("⚡ HEADLESS", ct("headless", config.BOT_DEFAULT_LANG), Colors.CYAN)
    elif config.QUICK_START and not force_menu:
        log_banner(config.BOT_DEFAULT_LANG)
        cprint(f"  ⚡ {ct('quickstart_wait', config.BOT_DEFAULT_LANG)}", Colors.YELLOW, bold=True)
        if wait_key(5) and not run_menu():
            sys.exit(0)
    elif not run_menu():
        sys.exit(0)

    try:
        asyncio.run(start_bot())
    except KeyboardInterrupt:
        db.close()
        cprint(f"\n  🛑 {ct('stopped', config.BOT_DEFAULT_LANG)}", Colors.YELLOW)
