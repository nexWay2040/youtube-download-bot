"""User commands, reply-menu actions, language switcher, and YouTube URL analysis."""

from datetime import timedelta
import random
import re

from telethon import TelegramClient, events
from telethon.tl.custom import Button

from ..database import db
from ..downloader import detect_audio_tracks, extract_info_async, get_available_tiers, is_shorts_url
from ..i18n import STRINGS, t
from ..keyboards import get_reply_keyboard, make_video_keyboard
from ..logger import Colors, term_log
from ..monitor.tagging import detect_video_tags
from ..premium_emoji import _split_leading_emoji, pbtn_inline
from ..utils import (
    extract_url,
    format_seconds,
    get_effective_lang,
    hashtag,
    is_admin,
    is_premium_user,
    parse_time_range,
    translate_title_to_ru,
)
from .admin import render_cache_page, send_admin_panel, send_users_list, send_whitelist
from .state import runtime


def _all_button_texts(key: str) -> set:
    variants = set()
    for lang in STRINGS:
        val = STRINGS[lang].get(key)
        if not val:
            continue
        variants.add(val)
        # Also match label without leading emoji when icon_custom_emoji_id is active
        _, stripped = _split_leading_emoji(val)
        variants.add(stripped)
        parts = val.split(" ", 1)
        if len(parts) == 2:
            variants.add(parts[1].strip())
    return variants


def register_user_handlers(client: TelegramClient) -> None:
    async def _analyze_and_send_video(event, url: str, uid: int, uname: str, ui_lang: str, clip_range=None) -> None:
        msg = await event.respond(t("analyzing_video", ui_lang))
        try:
            info = await extract_info_async(url)
            if info.get("is_live"):
                return await msg.edit(t("live_unsupported", ui_lang))

            vid = info.get("id") or f"vid_{random.getrandbits(32)}"
            orig_title = info.get("title") or info.get("alt_title") or f"Video {vid}"
            uploader = info.get("uploader") or info.get("channel") or "Unknown"
            duration = int(info.get("duration") or 0)
            is_short = is_shorts_url(url, info)
            is_other = "youtube.com" not in url and "youtu.be" not in url

            ru_title = await translate_title_to_ru(orig_title) if ui_lang == "ru" else None
            db.update_title_if_needed(vid, orig_title)

            tiers = get_available_tiers(info)
            max_tier = tiers[0] if tiers else 720
            audio_info = detect_audio_tracks(info) if not is_other else {
                "is_russian": False, "has_official_dub": False, "needs_yandex_ai": False, "has_ru": False, "has_en": False
            }
            selected_lang = "ru" if audio_info["has_official_dub"] else "orig"
            video_tags = detect_video_tags(info, orig_title)

            meta = {
                "url": url,
                "title": orig_title,
                "translated_title": ru_title,
                "uploader": uploader,
                "duration": duration,
                "is_short": is_short,
                "other_platform": is_other,
                "max_quality": max_tier,
                "tiers": tiers,
                "audio_info": audio_info,
                "selected_lang": selected_lang,
                "video_tags": video_tags,
                "clip_range": list(clip_range) if clip_range else None,
            }
            db.set_video_meta(vid, meta)

            kb = make_video_keyboard(vid, meta, current_lang=selected_lang, is_playlist=False, ui_lang=ui_lang)
            kind = t("kind_shorts", ui_lang) if is_short else t("kind_video", ui_lang)

            msg_text = f"🎥 **{orig_title}**\n"
            if ru_title:
                msg_text += f"🇷🇺 *{ru_title}*\n"
            msg_text += (
                f"━━━━━━━━━━━━━━━━━━━━\n"
                f"👤 {t('author', ui_lang)}: {hashtag(uploader)}\n"
                f"⏱ {t('duration', ui_lang)}: `{timedelta(seconds=duration)}`\n"
                f"📐 {t('max_quality', ui_lang)}: `{max_tier}p`\n"
                f"🧬 {t('format', ui_lang)}: `{kind}`\n"
            )
            if video_tags:
                msg_text += " ".join(video_tags) + "\n"
            if clip_range:
                msg_text += t("clip_range", ui_lang, start=format_seconds(clip_range[0]), end=format_seconds(clip_range[1])) + "\n"
            if audio_info["has_official_dub"]:
                msg_text += t("official_dub_note", ui_lang)
            elif audio_info["needs_yandex_ai"]:
                msg_text += t("yandex_ai_note", ui_lang)

            msg_text += f"━━━━━━━━━━━━━━━━━━━━\n{t('choose_quality', ui_lang)}"
            await msg.edit(msg_text, buttons=kb)
        except Exception as exc:
            term_log("❌ ANALYZE", f"[{uid}] Analysis error: {exc}", Colors.RED)
            await msg.edit(t("analyze_err", ui_lang, err=exc))

    @client.on(events.NewMessage(pattern=re.compile(r"^/(?:start|menu)(?:@\w+)?(?:\s+.*)?$", re.IGNORECASE)))
    async def cmd_start(event):
        uid = event.sender_id
        sender = await event.get_sender()
        uname = getattr(sender, "username", "") or ""
        tg_lang = getattr(sender, "lang_code", "") or ""
        db.register_user(uid, uname)
        ui_lang = get_effective_lang(uid, tg_lang)

        parts = (event.raw_text or "").strip().split(maxsplit=1)
        if len(parts) > 1:
            m_dl = re.fullmatch(r"dl_([A-Za-z0-9_-]{11})", parts[1].strip())
            if m_dl:
                if db.is_banned(uid):
                    return await event.respond(t("banned", ui_lang))
                vid = m_dl.group(1)
                term_log("🔎 DEEPLINK", f"[{uid}] /start dl_{vid}", Colors.BLUE)
                await _analyze_and_send_video(event, f"https://youtu.be/{vid}", uid, uname, ui_lang)
                return

        limit = t("limit_4gb", ui_lang) if (is_premium_user(uid, uname) and runtime.is_premium) else t("limit_2gb", ui_lang)
        term_log("👋 USER", f"User {uid} ({ui_lang}) opened menu", Colors.BLUE)
        await event.respond(t("welcome", ui_lang, limit=limit), buttons=get_reply_keyboard(uid, ui_lang))

    @client.on(events.NewMessage(pattern=re.compile(r"^/lang(?:@\w+)?(?:\s+(en|ru))?$", re.IGNORECASE)))
    async def cmd_lang(event):
        uid = event.sender_id
        arg = event.pattern_match.group(1)
        if arg:
            chosen = arg.lower()
            db.set_user_lang(uid, chosen)
            await event.respond(t("lang_updated", chosen), buttons=get_reply_keyboard(uid, chosen))
            return
        ui_lang = get_effective_lang(uid)
        kb = [[
            pbtn_inline("🇬🇧 English", b"setlang:en"),
            pbtn_inline("🇷🇺 Русский", b"setlang:ru"),
        ]]
        await event.respond(t("lang_prompt", ui_lang), buttons=kb)

    @client.on(events.NewMessage(pattern=re.compile(r"^/sponsorblock(?:@\w+)?(?:\s+(on|off))?$", re.IGNORECASE)))
    async def cmd_sponsorblock(event):
        uid = event.sender_id
        ui_lang = get_effective_lang(uid)
        arg = event.pattern_match.group(1)
        cur = db.get_user_sponsorblock(uid)
        if arg:
            new_val = arg.lower() == "on"
        else:
            new_val = not (False if cur is None else cur)
        db.set_user_sponsorblock(uid, new_val)
        if ui_lang == "ru":
            msg = "✅ **SponsorBlock ВКЛЮЧЕН** — рекламные интеграции будут вырезаться." if new_val else "❌ **SponsorBlock ВЫКЛЮЧЕН**."
        else:
            msg = "✅ **SponsorBlock ENABLED** — sponsored segments will be removed." if new_val else "❌ **SponsorBlock DISABLED**."
        await event.respond(msg)

    @client.on(events.NewMessage(func=lambda e: bool(e.text) and not e.text.startswith("/") and not extract_url(e.text)))
    async def on_reply_menu_click(event):
        txt = event.text.strip()
        uid = event.sender_id
        ui_lang = get_effective_lang(uid)

        if txt in _all_button_texts("btn_lang"):
            kb = [[
                pbtn_inline("🇬🇧 English", b"setlang:en"),
                pbtn_inline("🇷🇺 Русский", b"setlang:ru"),
            ]]
            await event.respond(t("lang_prompt", ui_lang), buttons=kb)
            return

        if txt in _all_button_texts("btn_admin_panel"):
            if is_admin(uid):
                await send_admin_panel(event, edit=False)
            return
        if txt in _all_button_texts("btn_cache"):
            if is_admin(uid):
                await render_cache_page(event, page=1)
            return
        if txt in _all_button_texts("btn_whitelist"):
            if is_admin(uid):
                await send_whitelist(event, edit=False)
            return
        if txt in _all_button_texts("btn_users"):
            if is_admin(uid):
                await send_users_list(event, limit=50, edit=False)
            return
        if txt in _all_button_texts("btn_commands"):
            if is_admin(uid):
                await event.respond(t("adm_commands_text", ui_lang), parse_mode="html")
            return
        if txt in _all_button_texts("btn_stats"):
            if is_admin(uid):
                s = db.stats()
                await event.respond(
                    t("bot_stats_text", ui_lang, users=s["users"], videos=s["videos"], gb=s["gb"], cache=s["cache"])
                )
            return

        if txt in _all_button_texts("btn_about"):
            limit = t("limit_4gb", ui_lang) if (is_premium_user(uid) and runtime.is_premium) else t("limit_2gb", ui_lang)
            await event.respond(t("about_text", ui_lang, limit=limit))
        elif txt in _all_button_texts("btn_help"):
            await event.respond(t("help_text", ui_lang))
        elif txt in _all_button_texts("btn_my_stats"):
            vids, mb = db.get_user_stats(uid)
            await event.respond(t("my_stats", ui_lang, vids=vids, gb=mb / 1024, mb=mb))

    @client.on(events.NewMessage(func=lambda e: bool(e.text) and not e.text.startswith("/") and bool(extract_url(e.text))))
    async def on_link(event):
        uid = event.sender_id
        sender = await event.get_sender()
        uname = getattr(sender, "username", "") or ""
        tg_lang = getattr(sender, "lang_code", "") or ""
        ui_lang = get_effective_lang(uid, tg_lang)

        if db.is_banned(uid):
            return await event.respond(t("banned", ui_lang))

        db.register_user(uid, uname)
        url = extract_url(event.text)
        clip_range = parse_time_range(event.text)
        term_log("🔗 URL", f"[{uid}] {url}" + (f" clip={clip_range}" if clip_range else ""), Colors.BLUE)

        if "list=" in url and ("youtube.com" in url or "youtu.be" in url):
            msg = await event.respond(t("analyzing_playlist", ui_lang))
            try:
                info = await extract_info_async(url, {"extract_flat": True})
                entries = info.get("entries", [])
                ids = [e["id"] for e in entries if e and e.get("id")]
                if not ids:
                    return await msg.edit(t("playlist_empty", ui_lang))

                pl_id = info.get("id") or f"pl_{random.getrandbits(32)}"
                pl_title = info.get("title") or "YouTube Playlist"
                audio_info = detect_audio_tracks(info)
                meta = {
                    "title": pl_title,
                    "uploader": info.get("uploader", "Unknown"),
                    "is_playlist": True,
                    "ids": ids,
                    "audio_info": audio_info,
                    "selected_lang": "orig",
                }
                db.set_video_meta(pl_id, meta)
                kb = make_video_keyboard(pl_id, meta, current_lang="orig", is_playlist=True, ui_lang=ui_lang)
                await msg.edit(
                    f"📚 **{pl_title}**\n"
                    f"━━━━━━━━━━━━━━━━━━━━\n"
                    f"👤 {t('author', ui_lang)}: {hashtag(meta['uploader'])}\n"
                    f"🎞 {t('videos_count', ui_lang)}: `{len(ids)}`\n"
                    f"━━━━━━━━━━━━━━━━━━━━\n"
                    f"{t('choose_pl_quality', ui_lang)}",
                    buttons=kb,
                )
            except Exception as exc:
                term_log("❌ PLAYLIST", f"Playlist error: {exc}", Colors.RED)
                await msg.edit(t("playlist_err", ui_lang, err=exc))
            return

        await _analyze_and_send_video(event, url, uid, uname, ui_lang, clip_range=clip_range)
