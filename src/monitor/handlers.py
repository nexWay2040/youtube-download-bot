"""Telegram management UI (/menu, /channels, /check, /forget, /sync) & real-time channel post dedup."""

from telethon import TelegramClient, events

from .. import config
from ..database import db
from ..logger import Colors, term_log
from ..premium_emoji import pbtn_inline
from ..utils import hashtag
from .service import (
    MONITOR_VIDEO_QUALITY,
    TARGET_CHANNEL,
    check_channel,
    check_lock,
    extract_youtube_ids_from_message,
    normalize_channel_url,
    run_all_channels,
    slugify,
    sync_all_target_channels,
)

pending: dict = {}

_MON_STRINGS = {
    "en": {
        "btn_add": "➕ Add channel",
        "btn_list": "📺 Channels",
        "btn_checkall": "🔍 Check all now",
        "btn_back": "🔙 Menu",
        "btn_tag": "✏️ Hashtag",
        "btn_target": "📤 Target",
        "btn_del": "🗑 Delete",
        "btn_list_back": "🔙 List",
        "btn_yes": "✅ Yes",
        "btn_no": "❌ No",
        "menu": "🤖 **Monitor Bot**\nChannels: {n}\nTarget: `{target}`\nQuality: `{q}p`",
        "no_channels": "No channels configured.",
        "channels_title": "📺 **Channels:**",
        "send_url": "Send a YouTube channel URL (e.g. `https://www.youtube.com/@handle`):",
        "already_running": "⏳ A check is already running.",
        "ch_not_found": "⚠️ Channel `{key}` not found.",
        "checking_one": "🔍 Checking «{name}»...",
        "checking_all": "🔍 Checking all channels...",
        "done": "✅ Done.",
        "forget_usage": "Usage: `/forget VIDEO_ID`",
        "forgot_ok": "✅ Forgot `{vid}`.",
        "forgot_missing": "⚠️ `{vid}` not found.",
        "syncing": "🔄 Scanning target channels...",
        "synced_n": "✅ Synced {n} video(s).",
        "bad_url": "⚠️ Not a valid YouTube channel URL.",
        "ask_name": "Channel display name?",
        "ask_tag": "Author hashtag or `-` for `{tag}`:",
        "ask_target": "Target Telegram channel(s) or `-` for `{target}`:",
        "added": "✅ Added **{name}** (`{key}`).",
        "tag_updated": "✅ Hashtag for `{key}` updated to {tag}.",
        "target_updated": "✅ Target channel updated for `{key}`.",
        "owner_only": "⛔ Owner only",
        "checking_toast": "🔍 Checking...",
        "not_found": "Not found",
        "ch_info": "📺 **{name}**\nKey: `{key}`\nTag: {tag}\nTarget: `{target}`\nURL: {url}",
        "send_new_tag": "Send new hashtag for `{key}`:",
        "send_new_target": "Send target channel for `{key}` (or `-` for default):",
        "confirm_del": "Remove channel `{key}`?",
        "removed": "Removed",
    },
    "ru": {
        "btn_add": "➕ Добавить канал",
        "btn_list": "📺 Каналы",
        "btn_checkall": "🔍 Проверить всё сейчас",
        "btn_back": "🔙 В меню",
        "btn_tag": "✏️ Хэштег",
        "btn_target": "📤 Куда постить",
        "btn_del": "🗑 Удалить",
        "btn_list_back": "🔙 К списку",
        "btn_yes": "✅ Да",
        "btn_no": "❌ Нет",
        "menu": "🤖 **Бот-монитор**\nКаналов: {n}\nЦель: `{target}`\nКачество: `{q}p`",
        "no_channels": "Каналы пока не добавлены.",
        "channels_title": "📺 **Отслеживаемые каналы:**",
        "send_url": "Пришлите ссылку на YouTube-канал (например, `https://www.youtube.com/@handle`):",
        "already_running": "⏳ Проверка уже выполняется.",
        "ch_not_found": "⚠️ Канал `{key}` не найден.",
        "checking_one": "🔍 Проверяю «{name}»...",
        "checking_all": "🔍 Проверяю все каналы...",
        "done": "✅ Готово.",
        "forget_usage": "Использование: `/forget VIDEO_ID`",
        "forgot_ok": "✅ Видео `{vid}` удалено из истории.",
        "forgot_missing": "⚠️ Видео `{vid}` не найдено.",
        "syncing": "🔄 Сканирую целевые каналы...",
        "synced_n": "✅ Синхронизировано видео: {n}.",
        "bad_url": "⚠️ Некорректная ссылка на YouTube-канал.",
        "ask_name": "Как назвать канал в списке?",
        "ask_tag": "Хэштег автора или `-` для `{tag}`:",
        "ask_target": "Целевой Telegram-канал(ы) или `-` для `{target}`:",
        "added": "✅ Канал **{name}** (`{key}`) добавлен.",
        "tag_updated": "✅ Хэштег для `{key}` обновлён: {tag}.",
        "target_updated": "✅ Целевой канал для `{key}` обновлён.",
        "owner_only": "⛔ Только для владельца",
        "checking_toast": "🔍 Проверяю...",
        "not_found": "Не найдено",
        "ch_info": "📺 **{name}**\nКлюч: `{key}`\nТег: {tag}\nЦель: `{target}`\nURL: {url}",
        "send_new_tag": "Пришлите новый хэштег для `{key}`:",
        "send_new_target": "Пришлите новый целевой канал для `{key}` (или `-` для канала по умолчанию):",
        "confirm_del": "Удалить канал `{key}`?",
        "removed": "Удалено",
    },
}


def _mt(key: str, **kwargs) -> str:
    lang = config.BOT_DEFAULT_LANG if config.BOT_DEFAULT_LANG in _MON_STRINGS else "ru"
    tpl = _MON_STRINGS[lang].get(key) or _MON_STRINGS["en"].get(key) or key
    return tpl.format(**kwargs) if kwargs else tpl


def _is_owner(event) -> bool:
    return event.sender_id == config.OWNER_ID


def _configured_targets():
    usernames, ids = set(), set()
    raw_targets = [TARGET_CHANNEL]
    for ch in db.monitor_list_channels():
        if ch.get("target_channel"):
            raw_targets.append(ch["target_channel"])
    for raw in raw_targets:
        for item in str(raw or "").split(","):
            t = item.strip()
            if not t:
                continue
            if t.lstrip("-").isdigit():
                ids.add(int(t))
            else:
                uname = t.replace("https://t.me/", "").replace("http://t.me/", "").lstrip("@").lower()
                if uname:
                    usernames.add(uname)
    return usernames, ids


def main_menu_buttons():
    return [
        [pbtn_inline(_mt("btn_add"), b"menu:add", style="primary"), pbtn_inline(_mt("btn_list"), b"menu:list")],
        [pbtn_inline(_mt("btn_checkall"), b"menu:checkall", style="success")],
    ]


def channel_list_buttons(channels: list):
    rows = [
        [pbtn_inline(f"📺 {ch['name']}", f"ch:info:{ch['key']}".encode()), pbtn_inline("🗑", f"ch:del:{ch['key']}".encode(), style="danger")]
        for ch in channels
    ]
    rows.append([pbtn_inline(_mt("btn_add"), b"menu:add", style="primary"), pbtn_inline(_mt("btn_back"), b"menu:back")])
    return rows


def register_monitor_handlers(client: TelegramClient) -> None:
    @client.on(events.NewMessage(func=lambda e: bool(e.is_channel)))
    async def on_target_channel_post(event):
        """Real-time deduplication: mark YouTube IDs whenever any message arrives in a target channel."""
        target_usernames, target_ids = _configured_targets()
        chat_id = event.chat_id
        matched = chat_id in target_ids
        if not matched and target_usernames:
            try:
                chat = await event.get_chat()
                uname = (getattr(chat, "username", "") or "").lower()
                matched = bool(uname and uname in target_usernames)
            except Exception:
                matched = False
        if not matched:
            return
        for vid in extract_youtube_ids_from_message(event.message):
            if not db.monitor_is_posted(vid):
                db.monitor_mark_posted(vid, "channel_post", "")
                term_log("🔗 MONITOR DEDUP", f"Marked {vid} as posted from live channel post", Colors.CYAN)

    @client.on(events.NewMessage(pattern=r"^/(start|menu)(\s|$)"))
    async def cmd_menu(event):
        if not _is_owner(event):
            return
        pending.pop(event.sender_id, None)
        n = len(db.monitor_list_channels())
        await event.respond(
            _mt("menu", n=n, target=TARGET_CHANNEL, q=MONITOR_VIDEO_QUALITY),
            buttons=main_menu_buttons(),
        )

    @client.on(events.NewMessage(pattern=r"^/channels(\s|$)"))
    async def cmd_channels(event):
        if not _is_owner(event):
            return
        channels = db.monitor_list_channels()
        if not channels:
            await event.respond(_mt("no_channels"), buttons=[[pbtn_inline(_mt("btn_add"), b"menu:add", style="primary")]])
            return
        await event.respond(_mt("channels_title"), buttons=channel_list_buttons(channels))

    @client.on(events.NewMessage(pattern=r"^/addchannel(\s|$)"))
    async def cmd_addchannel(event):
        if not _is_owner(event):
            return
        pending[event.sender_id] = {"action": "add", "step": "url", "data": {}}
        await event.respond(_mt("send_url"))

    @client.on(events.NewMessage(pattern=r"^/check(@\w+)?(\s|$)"))
    async def cmd_check(event):
        if not _is_owner(event):
            return
        if check_lock.locked():
            await event.respond(_mt("already_running"))
            return
        args = event.raw_text.split(maxsplit=1)
        target_key = args[1].strip().lower() if len(args) > 1 else None
        if target_key:
            ch = db.monitor_get_channel(target_key)
            if not ch:
                await event.respond(_mt("ch_not_found", key=target_key))
                return
            await event.respond(_mt("checking_one", name=ch["name"]))
            async with check_lock:
                await check_channel(client, ch)
            await event.respond(_mt("done"))
        else:
            await event.respond(_mt("checking_all"))
            await run_all_channels(client)
            await event.respond(_mt("done"))

    @client.on(events.NewMessage(pattern=r"^/forget(\s|$)"))
    async def cmd_forget(event):
        if not _is_owner(event):
            return
        args = event.raw_text.split(maxsplit=1)
        if len(args) < 2:
            await event.respond(_mt("forget_usage"))
            return
        vid = args[1].strip()
        ok = db.monitor_forget(vid)
        await event.respond(_mt("forgot_ok", vid=vid) if ok else _mt("forgot_missing", vid=vid))

    @client.on(events.NewMessage(pattern=r"^/sync(\s|$)"))
    async def cmd_sync(event):
        if not _is_owner(event):
            return
        await event.respond(_mt("syncing"))
        n = await sync_all_target_channels()
        await event.respond(_mt("synced_n", n=n))

    @client.on(events.NewMessage())
    async def on_any_message(event):
        if event.is_channel or not _is_owner(event):
            return
        text = event.raw_text.strip()
        if text.startswith("/"):
            return
        state = pending.get(event.sender_id)
        if not state:
            return

        if state["action"] == "add":
            data = state["data"]
            if state["step"] == "url":
                url = normalize_channel_url(text)
                if not url:
                    await event.respond(_mt("bad_url"))
                    return
                data["url"] = url
                state["step"] = "name"
                await event.respond(_mt("ask_name"))
            elif state["step"] == "name":
                data["name"] = text
                data["suggested_tag"] = hashtag(text)
                state["step"] = "hashtag"
                await event.respond(_mt("ask_tag", tag=data["suggested_tag"]))
            elif state["step"] == "hashtag":
                tag = text if text != "-" else data["suggested_tag"]
                if not tag.startswith("#"):
                    tag = "#" + tag.lstrip("#")
                data["hashtag"] = tag
                state["step"] = "target"
                await event.respond(_mt("ask_target", target=TARGET_CHANNEL))
            elif state["step"] == "target":
                target = None if text == "-" else text
                key = slugify(data["name"])
                db.monitor_add_channel(key, data["name"], data["url"], data["hashtag"], target)
                pending.pop(event.sender_id, None)
                await event.respond(_mt("added", name=data["name"], key=key), buttons=main_menu_buttons())
        elif state["action"] == "edit_hashtag":
            key = state["data"]["key"]
            tag = text if text.startswith("#") else "#" + text.lstrip("#")
            db.monitor_set_hashtag(key, tag)
            pending.pop(event.sender_id, None)
            await event.respond(_mt("tag_updated", key=key, tag=tag), buttons=main_menu_buttons())
        elif state["action"] == "edit_target":
            key = state["data"]["key"]
            db.monitor_set_target(key, None if text == "-" else text)
            pending.pop(event.sender_id, None)
            await event.respond(_mt("target_updated", key=key), buttons=main_menu_buttons())

    @client.on(events.CallbackQuery())
    async def on_callback(event):
        if not _is_owner(event):
            await event.answer(_mt("owner_only"), alert=True)
            return
        data = event.data.decode()
        if data == "menu:back":
            n = len(db.monitor_list_channels())
            await event.edit(_mt("menu", n=n, target=TARGET_CHANNEL, q=MONITOR_VIDEO_QUALITY), buttons=main_menu_buttons())
        elif data == "menu:add":
            pending[event.sender_id] = {"action": "add", "step": "url", "data": {}}
            await event.respond(_mt("send_url"))
            await event.answer()
        elif data == "menu:list":
            channels = db.monitor_list_channels()
            if not channels:
                await event.edit(_mt("no_channels"), buttons=[[pbtn_inline(_mt("btn_add"), b"menu:add", style="primary")]])
            else:
                await event.edit(_mt("channels_title"), buttons=channel_list_buttons(channels))
        elif data == "menu:checkall":
            await event.answer(_mt("checking_toast"))
            await run_all_channels(client)
            await event.respond(_mt("done"), buttons=main_menu_buttons())
        elif data.startswith("ch:info:"):
            key = data.split(":", 2)[2]
            ch = db.monitor_get_channel(key)
            if not ch:
                return await event.answer(_mt("not_found"), alert=True)
            await event.respond(
                _mt(
                    "ch_info",
                    name=ch["name"],
                    key=ch["key"],
                    tag=ch["hashtag"],
                    target=ch.get("target_channel") or TARGET_CHANNEL,
                    url=ch["url"],
                ),
                buttons=[
                    [pbtn_inline(_mt("btn_tag"), f"ch:tag:{key}".encode()), pbtn_inline(_mt("btn_target"), f"ch:target:{key}".encode())],
                    [pbtn_inline(_mt("btn_del"), f"ch:del:{key}".encode(), style="danger"), pbtn_inline(_mt("btn_list_back"), b"menu:list")],
                ],
            )
            await event.answer()
        elif data.startswith("ch:tag:"):
            key = data.split(":", 2)[2]
            pending[event.sender_id] = {"action": "edit_hashtag", "step": "wait", "data": {"key": key}}
            await event.respond(_mt("send_new_tag", key=key))
            await event.answer()
        elif data.startswith("ch:target:"):
            key = data.split(":", 2)[2]
            pending[event.sender_id] = {"action": "edit_target", "step": "wait", "data": {"key": key}}
            await event.respond(_mt("send_new_target", key=key))
            await event.answer()
        elif data.startswith("ch:del:"):
            key = data.split(":", 2)[2]
            await event.edit(
                _mt("confirm_del", key=key),
                buttons=[[pbtn_inline(_mt("btn_yes"), f"ch:delyes:{key}".encode(), style="danger"), pbtn_inline(_mt("btn_no"), b"menu:list")]],
            )
        elif data.startswith("ch:delyes:"):
            key = data.split(":", 2)[2]
            db.monitor_remove_channel(key)
            await event.answer(_mt("removed"))
            channels = db.monitor_list_channels()
            await event.edit(_mt("channels_title"), buttons=channel_list_buttons(channels))
