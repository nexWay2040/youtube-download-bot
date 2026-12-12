"""Localized admin and owner management commands & cache panel."""

import asyncio
import math
import re
from typing import Tuple

from telethon import TelegramClient, events

from .. import config
from ..database import db
from ..i18n import t
from ..keyboards import get_reply_keyboard
from ..logger import Colors, term_log
from ..premium_emoji import pbtn_inline as _btn_inline
from ..utils import (
    cleanup_files_by_prefix,
    get_effective_lang,
    is_admin,
    is_owner,
    is_premium_user,
    resolve_user,
    user_link,
)
from .state import runtime


def _format_cache_item(vid: str, q_key: str, title: str, ui_lang: str = "ru") -> Tuple[str, str]:
    t_clean = (title or "").strip()
    if not t_clean or t_clean.lower() in ("none", "без названия", "unknown"):
        t_clean = f"YouTube ({vid})"
    if "_" in str(q_key):
        res_part, lang_part = q_key.split("_", 1)
        flag = "🇷🇺" if lang_part == "ru" else ("🤖" if lang_part == "ya" else "🇬🇧")
        label = f"{res_part}p [{flag} {lang_part.upper()}]"
    else:
        orig_lbl = "Ориг" if ui_lang == "ru" else "Orig"
        label = f"{q_key}p [{orig_lbl}]"
    return t_clean, label


async def render_cache_page(event, page: int = 1) -> None:
    ui_lang = get_effective_lang(event.sender_id)
    items, total = db.get_cache_page(page, page_size=5)
    max_page = max(1, math.ceil(total / 5))

    if page > max_page or page < 1:
        err_text = t("adm_cache_page_err", ui_lang, page=page, max_page=max_page)
        if isinstance(event, events.CallbackQuery.Event):
            await event.answer(f"1-{max_page}", alert=True)
            return
        await event.respond(err_text)
        return

    if not items:
        text = t("adm_cache_empty", ui_lang)
        kb = [[_btn_inline(t("adm_btn_back_adm", ui_lang), b"adm:panel")]]
        if isinstance(event, events.CallbackQuery.Event):
            await event.edit(text, buttons=kb)
        else:
            await event.respond(text, buttons=kb)
        return

    lines = [t("adm_cache_header", ui_lang, page=page, max_page=max_page, total=total)]
    buttons = []
    start_num = (page - 1) * 5 + 1
    for idx, (vid, q_key, title, _dt, _file_id) in enumerate(items, start=start_num):
        t_clean, label = _format_cache_item(vid, q_key, title, ui_lang)
        lines.append(f"<b>#{idx}</b> 🎬 <b>{t_clean[:38]}</b>\n   └ ID: <code>{vid}</code> | {label}")
        row = [_btn_inline(t("adm_cache_send", ui_lang), f"cview:{vid}:{q_key}".encode(), style="success")]
        if is_owner(event.sender_id):
            row.append(_btn_inline(t("adm_cache_del", ui_lang), f"cdel:{vid}:{q_key}:{page}".encode(), style="danger"))
        buttons.append(row)

    nav_row = []
    if page > 1:
        nav_row.append(_btn_inline(t("adm_cache_prev", ui_lang), f"adm:cache:{page - 1}".encode()))
    nav_row.append(_btn_inline(f"• {page}/{max_page} •", f"adm:cache:{page}".encode()))
    if page < max_page:
        nav_row.append(_btn_inline(t("adm_cache_next", ui_lang), f"adm:cache:{page + 1}".encode()))
    buttons.append(nav_row)

    bottom_row = []
    if is_owner(event.sender_id):
        bottom_row.append(_btn_inline(t("adm_cache_clear_all", ui_lang), b"cdel:all:confirm", style="danger"))
    bottom_row.append(_btn_inline(t("adm_btn_back_adm", ui_lang), b"adm:panel"))
    buttons.append(bottom_row)

    msg_text = "\n".join(lines) + t("adm_cache_jump", ui_lang)
    if isinstance(event, events.CallbackQuery.Event):
        await event.edit(msg_text, buttons=buttons, parse_mode="html")
    else:
        await event.respond(msg_text, buttons=buttons, parse_mode="html")


async def send_admin_panel(event, edit: bool = False) -> None:
    ui_lang = get_effective_lang(event.sender_id)
    s = db.stats()
    role = t("adm_role_owner", ui_lang) if is_owner(event.sender_id) else t("adm_role_admin", ui_lang)
    prem = t("adm_prem_on", ui_lang) if runtime.is_premium else t("adm_prem_off", ui_lang)
    kb = [
        [_btn_inline(t("adm_btn_users", ui_lang), b"adm:users"), _btn_inline(t("adm_btn_whitelist", ui_lang), b"adm:whitelist")],
        [_btn_inline(t("adm_btn_cache", ui_lang), b"adm:cache:1"), _btn_inline(t("adm_btn_admins", ui_lang), b"adm:admins")],
        [_btn_inline(t("adm_btn_lang", ui_lang), b"adm:lang"), _btn_inline(t("adm_btn_commands", ui_lang), b"adm:cmdlist")],
        [_btn_inline(t("adm_btn_refresh", ui_lang), b"adm:refresh", style="primary")],
    ]
    text = t(
        "adm_panel_text",
        ui_lang,
        role=role,
        users=s["users"],
        videos=s["videos"],
        gb=s["gb"],
        cache=s["cache"],
        prem=prem,
        owner=runtime.owner_id,
        admins=len(config.ADMIN_IDS),
    )
    if edit:
        await event.edit(text, buttons=kb)
    else:
        await event.respond(text, buttons=kb)


async def send_whitelist(event, edit: bool = False) -> None:
    ui_lang = get_effective_lang(event.sender_id)
    lines = [t("adm_whitelist_title", ui_lang)]
    for uid in sorted(config.PREMIUM_USERS):
        lines.append(f"• {user_link(uid)} — <code>{uid}</code>")
    for uname in sorted(config.PREMIUM_USERNAMES):
        lines.append(f"• @{uname}")
    lines.append(t("adm_whitelist_hint", ui_lang))
    if edit:
        await event.edit("\n".join(lines), parse_mode="html", buttons=[[_btn_inline(t("adm_btn_back", ui_lang), b"adm:panel")]])
    else:
        await event.respond("\n".join(lines), parse_mode="html")


async def send_users_list(event, limit: int = 50, edit: bool = False) -> None:
    ui_lang = get_effective_lang(event.sender_id)
    users = db.get_users_list(limit)
    lines = [t("adm_users_title", ui_lang, limit=limit)]
    for i, (uid, uname, banned, vids) in enumerate(users, 1):
        status = "⛔" if banned else "✅"
        star = " 💎" if is_premium_user(uid, uname or "") else ""
        admin_mark = " 🔧" if uid in config.ADMIN_IDS else (" 👑" if uid == runtime.owner_id else "")
        lines.append(f"{status} {i}. {user_link(uid, uname)} — 🎬 {vids}{star}{admin_mark}")
    if edit:
        await event.edit("\n".join(lines), parse_mode="html", buttons=[[_btn_inline(t("adm_btn_back", ui_lang), b"adm:panel")]])
    else:
        await event.respond("\n".join(lines), parse_mode="html")


def register_admin_handlers(client: TelegramClient) -> None:
    @client.on(events.NewMessage(pattern=re.compile(r"^/(?:commands|help)(?:@\w+)?(?:\s+.*)?$", re.IGNORECASE)))
    async def cmd_commands(event):
        uid = event.sender_id
        ui_lang = get_effective_lang(uid)
        if not is_admin(uid):
            return await event.respond(t("help_text", ui_lang), buttons=get_reply_keyboard(uid, ui_lang))
        await event.respond(t("adm_commands_text", ui_lang), parse_mode="html", buttons=get_reply_keyboard(uid, ui_lang))

    @client.on(events.NewMessage(pattern=re.compile(r"^/admin(?:@\w+)?(?:\s+.*)?$", re.IGNORECASE)))
    async def cmd_admin(event):
        ui_lang = get_effective_lang(event.sender_id)
        if not is_admin(event.sender_id):
            return await event.respond(t("no_perms", ui_lang))
        await send_admin_panel(event, edit=False)

    @client.on(events.CallbackQuery(pattern=b"^adm:cmdlist$"))
    async def cb_admin_cmdlist(event):
        ui_lang = get_effective_lang(event.sender_id)
        if not is_admin(event.sender_id):
            return await event.answer(t("adm_access_denied", ui_lang), alert=True)
        await event.edit(t("adm_commands_text", ui_lang), parse_mode="html", buttons=[[_btn_inline(t("adm_btn_back", ui_lang), b"adm:panel")]])

    @client.on(events.NewMessage(pattern=re.compile(r"^/admins(?:@\w+)?(?:\s+.*)?$", re.IGNORECASE)))
    async def cmd_admins(event):
        ui_lang = get_effective_lang(event.sender_id)
        if not is_admin(event.sender_id):
            return await event.respond(t("no_perms", ui_lang))
        lines = [t("adm_admins_title", ui_lang, owner=runtime.owner_id)]
        if not config.ADMIN_IDS:
            lines.append(t("adm_admins_none", ui_lang))
        else:
            for uid in sorted(config.ADMIN_IDS):
                lines.append(f"• 🔧 {user_link(uid)} — <code>{uid}</code>")
        await event.respond("\n".join(lines), parse_mode="html")

    @client.on(events.NewMessage(pattern=re.compile(r"^/addadmin(?:@\w+)?\s+(.+)$", re.IGNORECASE)))
    async def cmd_addadmin(event):
        ui_lang = get_effective_lang(event.sender_id)
        if not is_owner(event.sender_id):
            return await event.respond(t("adm_owner_only", ui_lang))
        uid, uname, err = await resolve_user(client, event.pattern_match.group(1).strip())
        if err:
            return await event.respond(err)
        if uid == runtime.owner_id:
            return await event.respond(t("adm_addadmin_already_owner", ui_lang))
        if uid in config.ADMIN_IDS:
            return await event.respond(t("adm_addadmin_already", ui_lang, link=user_link(uid, uname)), parse_mode="html")
        db.add_admin(uid, uname)
        config.save_admin_list()
        term_log("👑 ADMIN ADD", f"Added admin: {uid} (@{uname})", Colors.MAGENTA)
        await event.respond(t("adm_addadmin_ok", ui_lang, link=user_link(uid, uname)), parse_mode="html")

    @client.on(events.NewMessage(pattern=re.compile(r"^/deladmin(?:@\w+)?\s+(.+)$", re.IGNORECASE)))
    async def cmd_deladmin(event):
        ui_lang = get_effective_lang(event.sender_id)
        if not is_owner(event.sender_id):
            return await event.respond(t("adm_owner_only", ui_lang))
        uid, uname, err = await resolve_user(client, event.pattern_match.group(1).strip())
        if err and not uid:
            return await event.respond(err)
        if uid not in config.ADMIN_IDS:
            return await event.respond(t("adm_deladmin_not_found", ui_lang))
        db.del_admin(uid)
        config.save_admin_list()
        term_log("🗑️ ADMIN DEL", f"Removed admin: {uid}", Colors.MAGENTA)
        await event.respond(t("adm_deladmin_ok", ui_lang, link=user_link(uid, uname)), parse_mode="html")

    @client.on(events.NewMessage(pattern=re.compile(r"^/cache(?:@\w+)?(?:\s+(.+))?$", re.IGNORECASE)))
    async def cmd_cache(event):
        ui_lang = get_effective_lang(event.sender_id)
        if not is_admin(event.sender_id):
            return await event.respond(t("no_perms", ui_lang))
        query = event.pattern_match.group(1) if getattr(event, "pattern_match", None) else None
        if query and query.strip().isdigit():
            return await render_cache_page(event, page=int(query.strip()))
        if query:
            q_clean = query.strip()
            results = db.search_cache(q_clean, limit=10)
            if not results:
                return await event.respond(t("adm_cache_search_empty", ui_lang, q=q_clean))
            lines = [t("adm_cache_search_title", ui_lang, q=q_clean)]
            buttons = []
            for vid, quality_key, title, _created, _file_id in results:
                t_clean, label = _format_cache_item(vid, quality_key, title, ui_lang)
                lines.append(f"• <b>{t_clean[:38]}</b> | {label}")
                row = [_btn_inline(t("adm_cache_send", ui_lang), f"cview:{vid}:{quality_key}".encode(), style="success")]
                if is_owner(event.sender_id):
                    row.append(_btn_inline(t("adm_cache_del", ui_lang), f"cdel:{vid}:{quality_key}:1".encode(), style="danger"))
                buttons.append(row)
            await event.respond("\n".join(lines), parse_mode="html", buttons=buttons)
        else:
            await render_cache_page(event, page=1)

    @client.on(events.CallbackQuery(pattern=b"^cview:"))
    async def cb_cache_view_video(event):
        ui_lang = get_effective_lang(event.sender_id)
        if not is_admin(event.sender_id):
            return await event.answer(t("adm_access_denied", ui_lang), alert=True)
        parts = event.data.decode("utf-8").split(":")
        vid, q_key = parts[1], parts[2]
        quality = q_key.split("_")[0] if "_" in q_key else q_key
        lang = q_key.split("_")[1] if "_" in q_key else "orig"
        cache_data = db.get_cache(vid, quality, lang=lang)
        if not cache_data:
            return await event.answer(t("adm_cache_missing", ui_lang), alert=True)
        file_id, title = cache_data
        await event.answer(t("adm_cache_sending", ui_lang))
        try:
            flag = "🇷🇺 RU" if lang == "ru" else ("🤖 YANDEX AI" if lang == "ya" else "🇬🇧 EN")
            caption = t("adm_cache_sent_caption", ui_lang, title=title or vid, flag=flag, q=quality)
            await client.send_file(event.sender_id, file_id, caption=caption, parse_mode="html")
        except Exception as exc:
            await event.respond(t("adm_cache_send_err", ui_lang, err=exc))

    @client.on(events.CallbackQuery(pattern=b"^adm:cache:"))
    async def cb_cache_page(event):
        ui_lang = get_effective_lang(event.sender_id)
        if not is_admin(event.sender_id):
            return await event.answer(t("adm_access_denied", ui_lang), alert=True)
        page = int(event.data.decode("utf-8").split(":")[2])
        await render_cache_page(event, page)

    @client.on(events.CallbackQuery(pattern=b"^cdel:all:confirm$"))
    async def cb_cache_clear_confirm(event):
        ui_lang = get_effective_lang(event.sender_id)
        if not is_owner(event.sender_id):
            return await event.answer(t("adm_owner_only", ui_lang), alert=True)
        kb = [
            [_btn_inline(t("adm_cache_clear_yes", ui_lang), b"cdel:all:do", style="danger")],
            [_btn_inline(t("adm_cache_clear_no", ui_lang), b"adm:cache:1")],
        ]
        await event.edit(t("adm_cache_clear_confirm", ui_lang), buttons=kb)

    @client.on(events.CallbackQuery(pattern=b"^cdel:all:do$"))
    async def cb_cache_clear_execute(event):
        ui_lang = get_effective_lang(event.sender_id)
        if not is_owner(event.sender_id):
            return await event.answer(t("adm_owner_only", ui_lang), alert=True)
        count = db.clear_all_cache()
        term_log("💥 CACHE PURGE", f"Owner cleared cache ({count} entries)", Colors.RED)
        await event.answer(t("adm_cache_cleared", ui_lang), alert=True)
        await render_cache_page(event, page=1)

    @client.on(events.CallbackQuery(pattern=re.compile(rb"^cdel:(?!all:)")))
    async def cb_del_cache_item(event):
        ui_lang = get_effective_lang(event.sender_id)
        if not is_owner(event.sender_id):
            return await event.answer(t("adm_owner_only", ui_lang), alert=True)
        parts = event.data.decode("utf-8").split(":")
        vid, q_key = parts[1], parts[2]
        page = int(parts[3]) if len(parts) > 3 else 1
        deleted_rows = db.del_cache(vid, q_key)
        cleaned_files = cleanup_files_by_prefix(config.BOT_DOWNLOAD_DIR, f"{event.sender_id}_{vid}")
        if deleted_rows > 0 or cleaned_files > 0:
            await event.answer(t("adm_cache_deleted", ui_lang, vid=vid, q_key=q_key), alert=False)
        else:
            await event.answer(t("adm_cache_already_del", ui_lang), alert=True)
        await render_cache_page(event, page)

    @client.on(events.NewMessage(pattern=re.compile(r"^/delcache(?:@\w+)?\s+(\S+)(?:\s+(\S+))?$", re.IGNORECASE)))
    async def cmd_delcache_manual(event):
        ui_lang = get_effective_lang(event.sender_id)
        if not is_owner(event.sender_id):
            return await event.respond(t("adm_owner_only", ui_lang))
        vid = event.pattern_match.group(1).strip()
        q = event.pattern_match.group(2)
        deleted = db.del_cache(vid, f"{q}" if q else "")
        cleaned = cleanup_files_by_prefix(config.BOT_DOWNLOAD_DIR, f"{event.sender_id}_{vid}")
        if deleted or cleaned:
            await event.respond(t("adm_cache_del_ok", ui_lang, vid=vid, deleted=deleted, cleaned=cleaned))
        else:
            await event.respond(t("adm_cache_not_found", ui_lang, vid=vid))

    @client.on(events.NewMessage(pattern=re.compile(r"^/clearcache(?:@\w+)?$", re.IGNORECASE)))
    async def cmd_clearcache_manual(event):
        ui_lang = get_effective_lang(event.sender_id)
        if not is_owner(event.sender_id):
            return await event.respond(t("adm_owner_only", ui_lang))
        count = db.clear_all_cache()
        await event.respond(t("adm_cache_manual_cleared", ui_lang, count=count))

    @client.on(events.CallbackQuery(pattern=b"^adm:panel$"))
    async def cb_admin_panel(event):
        ui_lang = get_effective_lang(event.sender_id)
        if not is_admin(event.sender_id):
            return await event.answer(t("adm_access_denied", ui_lang), alert=True)
        await send_admin_panel(event, edit=True)

    @client.on(events.CallbackQuery(pattern=b"^adm:refresh$"))
    async def cb_admin_refresh(event):
        ui_lang = get_effective_lang(event.sender_id)
        await event.answer(t("adm_refreshed", ui_lang))
        await cb_admin_panel(event)

    @client.on(events.CallbackQuery(pattern=b"^adm:lang$"))
    async def cb_admin_lang(event):
        ui_lang = get_effective_lang(event.sender_id)
        kb = [
            [_btn_inline("🇬🇧 English", b"setlang:en"), _btn_inline("🇷🇺 Русский", b"setlang:ru")],
            [_btn_inline(t("adm_btn_back", ui_lang), b"adm:panel")],
        ]
        await event.edit(t("lang_prompt", ui_lang), buttons=kb)

    @client.on(events.CallbackQuery(pattern=b"^adm:users$"))
    async def cb_admin_users(event):
        ui_lang = get_effective_lang(event.sender_id)
        if not is_admin(event.sender_id):
            return await event.answer(t("adm_access_denied", ui_lang), alert=True)
        await send_users_list(event, limit=25, edit=True)

    @client.on(events.NewMessage(pattern=re.compile(r"^/users(?:@\w+)?(?:\s+.*)?$", re.IGNORECASE)))
    async def cmd_users(event):
        ui_lang = get_effective_lang(event.sender_id)
        if not is_admin(event.sender_id):
            return await event.respond(t("no_perms", ui_lang))
        await send_users_list(event, limit=50, edit=False)

    @client.on(events.CallbackQuery(pattern=b"^adm:whitelist$"))
    async def cb_admin_whitelist(event):
        ui_lang = get_effective_lang(event.sender_id)
        if not is_admin(event.sender_id):
            return await event.answer(t("adm_access_denied", ui_lang), alert=True)
        await send_whitelist(event, edit=True)

    @client.on(events.CallbackQuery(pattern=b"^adm:admins$"))
    async def cb_admin_admins(event):
        ui_lang = get_effective_lang(event.sender_id)
        if not is_admin(event.sender_id):
            return await event.answer(t("adm_access_denied", ui_lang), alert=True)
        lines = [t("adm_admins_title", ui_lang, owner=runtime.owner_id)]
        if not config.ADMIN_IDS:
            lines.append(t("adm_admins_none", ui_lang))
        else:
            for uid in sorted(config.ADMIN_IDS):
                lines.append(f"• 🔧 {user_link(uid)} (<code>{uid}</code>)")
        lines.append(t("adm_admins_hint", ui_lang))
        await event.edit("\n".join(lines), parse_mode="html", buttons=[[_btn_inline(t("adm_btn_back", ui_lang), b"adm:panel")]])

    @client.on(events.NewMessage(pattern=re.compile(r"^/whitelist(?:@\w+)?(?:\s+.*)?$", re.IGNORECASE)))
    async def cmd_whitelist(event):
        ui_lang = get_effective_lang(event.sender_id)
        if not is_admin(event.sender_id):
            return await event.respond(t("no_perms", ui_lang))
        await send_whitelist(event, edit=False)

    @client.on(events.NewMessage(pattern=re.compile(r"^/addpremium(?:@\w+)?\s+(.+)$", re.IGNORECASE)))
    async def cmd_addpremium(event):
        ui_lang = get_effective_lang(event.sender_id)
        if not is_admin(event.sender_id):
            return await event.respond(t("no_perms", ui_lang))
        uid, uname, err = await resolve_user(client, event.pattern_match.group(1).strip())
        if err:
            return await event.respond(err)
        config.PREMIUM_USERS.add(uid)
        if uname:
            config.PREMIUM_USERNAMES.add(uname.lower())
        config.save_premium_list()
        await event.respond(t("adm_addprem_ok", ui_lang, link=user_link(uid, uname)), parse_mode="html")

    @client.on(events.NewMessage(pattern=re.compile(r"^/delpremium(?:@\w+)?\s+(.+)$", re.IGNORECASE)))
    async def cmd_delpremium(event):
        ui_lang = get_effective_lang(event.sender_id)
        if not is_admin(event.sender_id):
            return await event.respond(t("no_perms", ui_lang))
        uid, uname, err = await resolve_user(client, event.pattern_match.group(1).strip())
        if err and not uid:
            return await event.respond(err)
        config.PREMIUM_USERS.discard(uid)
        if uname:
            config.PREMIUM_USERNAMES.discard(uname.lower())
        config.save_premium_list()
        await event.respond(t("adm_delprem_ok", ui_lang, link=user_link(uid, uname)), parse_mode="html")

    @client.on(events.NewMessage(pattern=re.compile(r"^/ban(?:@\w+)?\s+(.+)$", re.IGNORECASE)))
    async def cmd_ban(event):
        ui_lang = get_effective_lang(event.sender_id)
        if not is_admin(event.sender_id):
            return await event.respond(t("no_perms", ui_lang))
        uid, uname, err = await resolve_user(client, event.pattern_match.group(1).strip())
        if err:
            return await event.respond(err)
        if uid == runtime.owner_id:
            return await event.respond(t("adm_ban_owner", ui_lang))
        if uid in config.ADMIN_IDS and not is_owner(event.sender_id):
            return await event.respond(t("adm_ban_admin", ui_lang))
        db.set_ban(uid, True)
        await event.respond(t("adm_ban_ok", ui_lang, link=user_link(uid, uname)), parse_mode="html")

    @client.on(events.NewMessage(pattern=re.compile(r"^/unban(?:@\w+)?\s+(.+)$", re.IGNORECASE)))
    async def cmd_unban(event):
        ui_lang = get_effective_lang(event.sender_id)
        if not is_admin(event.sender_id):
            return await event.respond(t("no_perms", ui_lang))
        uid, uname, err = await resolve_user(client, event.pattern_match.group(1).strip())
        if err and not uid:
            return await event.respond(err)
        db.set_ban(uid, False)
        await event.respond(t("adm_unban_ok", ui_lang, link=user_link(uid, uname)), parse_mode="html")

    @client.on(events.NewMessage(pattern=re.compile(r"^/broadcast(?:@\w+)?\s+(.+)", re.IGNORECASE)))
    async def cmd_broadcast(event):
        ui_lang = get_effective_lang(event.sender_id)
        if not is_admin(event.sender_id):
            return await event.respond(t("no_perms", ui_lang))
        text = event.pattern_match.group(1)
        users = db.all_users()
        ok = 0
        status_msg = await event.respond(t("adm_bc_start", ui_lang, total=len(users)))
        for uid in users:
            try:
                await client.send_message(uid, t("adm_bc_msg", ui_lang, text=text))
                ok += 1
                await asyncio.sleep(0.3)
            except Exception:
                pass
        await status_msg.edit(t("adm_bc_done", ui_lang, ok=ok, total=len(users)))
