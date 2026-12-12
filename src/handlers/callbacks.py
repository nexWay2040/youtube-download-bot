"""Inline callback handlers: language switch, download, clipping, playlists, AI summary, cancel."""

import asyncio
from datetime import timedelta
import os
import time

from telethon import TelegramClient, events
from telethon.tl.custom import Button
from telethon.tl.types import DocumentAttributeAudio, DocumentAttributeVideo

from .. import config
from ..ai_summary import summarize_youtube_video
from ..database import db
from ..downloader import download_mp3, download_video, extract_info_async
from ..dubbing import fetch_yandex_voiceover
from ..ffmpeg_engine import (
    cut_audio_segment,
    cut_video_segment,
    make_thumb,
    merge_yandex_audio,
    probe,
    process_video_direct,
)
from ..i18n import t
from ..keyboards import get_reply_keyboard, make_video_keyboard
from ..logger import Colors, term_log
from ..monitor.tagging import build_video_caption, detect_video_tags
from ..premium_emoji import pbtn_inline
from ..uploader import deliver_file
from ..utils import (
    CancelToken,
    cleanup_files_by_prefix,
    format_seconds,
    get_effective_lang,
    hashtag,
    is_admin,
    is_premium_user,
    progress_bar,
    rm,
    translate_title_to_ru,
)
from .state import get_or_restore_meta, runtime


def _lang_display(lang_code: str, ui_lang: str) -> str:
    if lang_code == "ru":
        return t("lang_ru", ui_lang)
    if lang_code == "ya":
        return t("lang_ya", ui_lang)
    if lang_code == "en":
        return t("lang_en", ui_lang)
    return t("lang_orig", ui_lang)


def register_callback_handlers(client: TelegramClient) -> None:
    @client.on(events.CallbackQuery(pattern=b"^setlang:(en|ru)$"))
    async def on_set_lang(event):
        uid = event.sender_id
        chosen = event.data.decode("utf-8").split(":")[1]
        db.set_user_lang(uid, chosen)
        await event.answer("✅")
        await event.edit(t("lang_updated", chosen))
        await client.send_message(uid, "⌨️", buttons=get_reply_keyboard(uid, chosen))

    @client.on(events.CallbackQuery(pattern=b"^lang:"))
    async def on_switch_lang(event):
        uid = event.sender_id
        ui_lang = get_effective_lang(uid)
        _, new_lang, vid = event.data.decode("utf-8").split(":")
        meta = await get_or_restore_meta(vid)
        if not meta:
            return await event.answer(t("session_expired", ui_lang), alert=True)

        meta["selected_lang"] = new_lang
        db.set_video_meta(vid, meta)
        kb = make_video_keyboard(vid, meta, current_lang=new_lang, is_playlist=False, ui_lang=ui_lang)
        lang_name = _lang_display(new_lang, ui_lang)
        kind = t("kind_shorts", ui_lang) if meta.get("is_short") else t("kind_video", ui_lang)

        msg_text = f"🎥 **{meta['title']}**\n"
        if meta.get("translated_title"):
            msg_text += f"🇷🇺 *{meta['translated_title']}*\n"
        msg_text += (
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"👤 {t('author', ui_lang)}: {hashtag(meta['uploader'])}\n"
            f"⏱ {t('duration', ui_lang)}: `{timedelta(seconds=meta['duration'])}`\n"
            f"📐 {t('max_quality', ui_lang)}: `{meta['max_quality']}p`\n"
            f"🧬 {t('format', ui_lang)}: `{kind}`\n"
            f"🔊 {t('audio_selected', ui_lang)}: **{lang_name}**\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"{t('choose_quality', ui_lang)}"
        )
        await event.edit(msg_text, buttons=kb)
        await event.answer(lang_name)

    @client.on(events.CallbackQuery(pattern=b"^pllang:"))
    async def on_switch_pl_lang(event):
        uid = event.sender_id
        ui_lang = get_effective_lang(uid)
        _, new_lang, pl_id = event.data.decode("utf-8").split(":")
        meta = db.get_video_meta(pl_id)
        if not meta:
            return await event.answer(t("session_expired", ui_lang), alert=True)

        meta["selected_lang"] = new_lang
        db.set_video_meta(pl_id, meta)
        kb = make_video_keyboard(pl_id, meta, current_lang=new_lang, is_playlist=True, ui_lang=ui_lang)
        lang_name = _lang_display(new_lang, ui_lang)

        await event.edit(
            f"📚 **{meta['title']}**\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"👤 {t('author', ui_lang)}: {hashtag(meta.get('uploader', ''))}\n"
            f"🎞 {t('videos_count', ui_lang)}: `{len(meta['ids'])}`\n"
            f"🔊 {t('audio_selected', ui_lang)}: **{lang_name}**\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"{t('choose_pl_quality', ui_lang)}",
            buttons=kb,
        )
        await event.answer(lang_name)

    @client.on(events.CallbackQuery(pattern=b"^aisum:"))
    async def on_ai_summary(event):
        uid = event.sender_id
        ui_lang = get_effective_lang(uid)
        vid = event.data.decode("utf-8").split(":", 1)[1]
        meta = await get_or_restore_meta(vid)
        if not meta:
            return await event.answer(t("session_expired", ui_lang), alert=True)
        await event.answer()
        status = await event.reply(t("ai_thinking", ui_lang))
        try:
            summary = await summarize_youtube_video(meta["url"], lang=ui_lang)
            await status.edit(f"📝 **AI Summary — {meta['title'][:80]}**\n\n{summary[:3800]}")
        except Exception as exc:
            await status.edit(t("ai_failed", ui_lang, err=str(exc)[:200]))

    @client.on(events.CallbackQuery(pattern=b"^cancel:"))
    async def on_cancel(event):
        uid = event.sender_id
        ui_lang = get_effective_lang(uid)
        task_id = event.data.decode("utf-8").split(":", 1)[1]
        token = runtime.cancel_tokens.get(task_id)
        if not token:
            return await event.answer(t("task_finished", ui_lang), alert=True)
        if token.owner_uid and token.owner_uid != uid and not is_admin(uid):
            return await event.answer(t("cancel_forbidden", ui_lang), alert=True)
        token.cancel()
        term_log("🛑 CANCEL", f"User {uid} cancelled task {task_id}", Colors.YELLOW)
        await event.answer(t("cancel_requested", ui_lang), alert=True)

    @client.on(events.CallbackQuery(pattern=b"^dl:"))
    async def on_download(event):
        uid = event.sender_id
        sender_entity = await event.get_sender()
        uname = getattr(sender_entity, "username", "") or ""
        ui_lang = get_effective_lang(uid, getattr(sender_entity, "lang_code", "") or "")

        parts = event.data.decode("utf-8").split(":")
        quality, vid = parts[1], parts[2]
        lang = parts[3] if len(parts) > 3 else "orig"

        meta = await get_or_restore_meta(vid)
        if not meta:
            return await event.answer(t("session_expired", ui_lang), alert=True)

        task_id = f"{uid}_{vid}_{quality}_{lang}"
        if task_id in runtime.active_task_keys:
            return await event.answer(t("already_downloading", ui_lang), alert=True)

        if runtime.active_user_tasks[uid] >= config.MAX_CONCURRENT_USER_TASKS:
            return await event.answer(
                t("too_many_tasks", ui_lang, count=runtime.active_user_tasks[uid]), alert=True
            )

        await event.answer(t("starting_toast", ui_lang))
        runtime.active_user_tasks[uid] += 1
        runtime.active_task_keys.add(task_id)

        token = CancelToken(owner_uid=uid)
        runtime.cancel_tokens[task_id] = token
        cancel_kb = [[pbtn_inline(t("btn_cancel", ui_lang), f"cancel:{task_id}".encode(), style="danger")]]
        lang_label = _lang_display(lang, ui_lang)
        q_label = "MP3 🎵" if quality == "mp3" else f"{quality}p 🎬"
        clip_range = meta.get("clip_range")

        msg = None
        final = None
        thumb = None
        loop = asyncio.get_running_loop()
        last_dl_text = [""]

        async def on_dl_progress(downloaded: int, total: int, speed_mb: float, eta):
            if token.cancelled or msg is None:
                return
            dl_mb = downloaded / (1024 * 1024)
            if total > 0:
                tot_mb = total / (1024 * 1024)
                pct = downloaded / total * 100
                text = t(
                    "downloading_progress",
                    ui_lang,
                    q=q_label,
                    lang=lang_label,
                    bar=progress_bar(pct),
                    pct=pct,
                    dl_mb=dl_mb,
                    tot_mb=tot_mb,
                    speed=speed_mb,
                    eta=eta,
                )
            else:
                text = t(
                    "downloading_progress_unknown",
                    ui_lang,
                    q=q_label,
                    lang=lang_label,
                    dl_mb=dl_mb,
                    speed=speed_mb,
                )
            if text == last_dl_text[0]:
                return
            last_dl_text[0] = text
            try:
                await msg.edit(text, buttons=cancel_kb)
            except Exception:
                pass

        try:
            msg = await event.reply(t("preparing", ui_lang, q=q_label, lang=lang_label), buttons=cancel_kb)

            # Cache hit only for unclipped videos
            if not clip_range:
                cache_data = db.get_cache(vid, quality, lang=lang)
                if cache_data:
                    cached_file_id, cached_title = cache_data
                    term_log("⚡ CACHE HIT", f"[{uid}] {vid} [{quality}_{lang}]", Colors.GREEN)
                    await msg.edit(t("cache_hit", ui_lang))
                    caption_suffix = f" [{lang_label}]" if lang in ("ru", "en", "ya") else ""
                    caption = build_video_caption(
                        title=cached_title or meta["title"],
                        uploader=meta.get("uploader", "Unknown"),
                        video_id=vid,
                        tags_list=meta.get("video_tags"),
                        translated_title=meta.get("translated_title"),
                        caption_suffix=caption_suffix,
                        is_youtube=not meta.get("other_platform"),
                        source_url=meta.get("url"),
                    )
                    try:
                        await client.send_file(uid, cached_file_id, caption=caption)
                        await msg.delete()
                        db.add_stats(uid, 0)
                        return
                    except Exception:
                        db.del_cache(vid, f"{quality}_{lang}" if lang in ("ru", "en", "ya") else quality)

            download_lang = "orig" if lang == "ya" else lang
            sb_pref = db.get_user_sponsorblock(uid)

            if quality == "mp3":
                final = await asyncio.to_thread(
                    download_mp3, meta["url"], uid, vid, download_lang, token,
                    config.BOT_DOWNLOAD_DIR, loop, on_dl_progress, sb_pref,
                )
                if clip_range:
                    start_s, end_s = clip_range
                    await msg.edit(
                        t("clip_cutting", ui_lang, start=format_seconds(start_s), end=format_seconds(end_s)),
                        buttons=cancel_kb,
                    )
                    clipped_mp3 = os.path.join(config.BOT_DOWNLOAD_DIR, f"{uid}_{vid}_{lang}_clip.mp3")
                    ok_clip, err_clip = await asyncio.to_thread(
                        cut_audio_segment, final, clipped_mp3, start_s, end_s, token
                    )
                    await rm(final)
                    if not ok_clip:
                        raise RuntimeError(f"Audio clip trim failed: {err_clip[:120]}")
                    final = clipped_mp3
            else:
                raw_src = await asyncio.to_thread(
                    download_video, meta["url"], quality, uid, vid, download_lang, token,
                    config.BOT_DOWNLOAD_DIR, loop, on_dl_progress, sb_pref,
                )
                thumb_key = f"{uid}_{vid}_{download_lang}" if download_lang in ("ru", "en") else f"{uid}_{vid}"
                thumb = await asyncio.to_thread(make_thumb, config.BOT_DOWNLOAD_DIR, thumb_key)
                final = os.path.join(config.BOT_DOWNLOAD_DIR, f"{uid}_{vid}_{lang}_fast.mp4")

                if lang == "ya":
                    await msg.edit(t("dub_generating", ui_lang), buttons=cancel_kb)
                    ya_voice = await fetch_yandex_voiceover(meta["url"], meta["duration"], token)
                    if ya_voice:
                        await msg.edit(t("dub_merging", ui_lang), buttons=cancel_kb)
                        merge_ok = await asyncio.to_thread(merge_yandex_audio, raw_src, ya_voice, final, token)
                        await rm(ya_voice)
                        await rm(raw_src)
                        if not merge_ok:
                            raise RuntimeError("Failed to merge Yandex AI audio")
                    else:
                        await msg.edit(t("dub_fallback", ui_lang), buttons=cancel_kb)
                        ok_remux, err_remux = await asyncio.to_thread(process_video_direct, raw_src, final, token)
                        if ok_remux:
                            await rm(raw_src)
                        elif os.path.exists(raw_src) and os.path.getsize(raw_src) > 0:
                            term_log("⚠️ FFMPEG RETRY", f"[{uid}] Direct remux skipped, using source file: {err_remux[:80]}", Colors.YELLOW)
                            final = raw_src
                        else:
                            raise RuntimeError(f"FFmpeg remux failed: {err_remux[:140]}")
                else:
                    ok_remux, err_remux = await asyncio.to_thread(process_video_direct, raw_src, final, token)
                    if ok_remux:
                        await rm(raw_src)
                    elif os.path.exists(raw_src) and os.path.getsize(raw_src) > 0:
                        term_log("⚠️ FFMPEG RETRY", f"[{uid}] Direct remux skipped, using source file: {err_remux[:80]}", Colors.YELLOW)
                        final = raw_src
                    else:
                        raise RuntimeError(f"FFmpeg remux failed: {err_remux[:140]}")

                if clip_range:
                    start_s, end_s = clip_range
                    await msg.edit(
                        t("clip_cutting", ui_lang, start=format_seconds(start_s), end=format_seconds(end_s)),
                        buttons=cancel_kb,
                    )
                    clipped = os.path.join(config.BOT_DOWNLOAD_DIR, f"{uid}_{vid}_{lang}_clip.mp4")
                    ok_clip, err_clip = await asyncio.to_thread(cut_video_segment, final, clipped, start_s, end_s, token)
                    await rm(final)
                    if not ok_clip:
                        raise RuntimeError(f"Clip trim failed: {err_clip[:120]}")
                    final = clipped

            size_mb = os.path.getsize(final) / (1024 * 1024)
            is_user_prem = is_premium_user(uid, uname) and runtime.is_premium
            max_mb = 3950 if is_user_prem else 1950

            if size_mb > max_mb:
                await msg.edit(t("size_exceeded", ui_lang, size=size_mb, limit=max_mb))
                await rm(final)
                await rm(thumb)
                return

            async with runtime.upload_semaphore:
                if token.cancelled:
                    raise ValueError("CANCELLED")

                use_ub = bool(size_mb > 1950 and runtime.is_premium and runtime.user_client)
                contour = "💎 Premium 4GB" if use_ub else "📦 Standard 2GB"
                await msg.edit(t("uploading_start", ui_lang, contour=contour), buttons=cancel_kb)

                t0 = time.time()
                last_edit = [time.time()]
                last_up_text = [""]

                async def on_upload_progress(cur: int, total: int):
                    if token.cancelled:
                        raise ValueError("CANCELLED")
                    now = time.time()
                    if now - last_edit[0] < config.PROGRESS_UPDATE_INTERVAL:
                        return
                    pct = cur / total * 100
                    speed = cur / max(now - t0, 0.1)
                    eta = (total - cur) / speed if speed > 0 else 0
                    text = t(
                        "uploading_progress",
                        ui_lang,
                        contour=contour,
                        lang=lang_label,
                        bar=progress_bar(pct),
                        pct=pct,
                        speed=speed / 1024 / 1024,
                        eta=timedelta(seconds=int(eta)),
                    )
                    if text == last_up_text[0]:
                        return
                    last_up_text[0] = text
                    last_edit[0] = now
                    try:
                        await msg.edit(text, buttons=cancel_kb)
                    except Exception:
                        pass

                title_clean = meta.get("title") or f"YouTube Video {vid}"
                translated_title = meta.get("translated_title")
                caption_suffix = f" [{lang_label}]" if lang in ("ru", "en", "ya") else ""
                if clip_range:
                    caption_suffix += f" [{format_seconds(clip_range[0])}-{format_seconds(clip_range[1])}]"

                caption = build_video_caption(
                    title=title_clean,
                    uploader=meta.get("uploader", "Unknown"),
                    video_id=vid,
                    tags_list=meta.get("video_tags"),
                    translated_title=translated_title,
                    caption_suffix=caption_suffix,
                    is_youtube=not meta.get("other_platform"),
                    source_url=meta.get("url"),
                )

                attrs = []
                if quality == "mp3":
                    attrs.append(DocumentAttributeAudio(duration=meta["duration"], title=translated_title or title_clean))
                else:
                    info_p = await asyncio.to_thread(probe, final)
                    attrs.append(
                        DocumentAttributeVideo(
                            duration=info_p["duration"] or meta["duration"],
                            w=info_p["width"] or 1280,
                            h=info_p["height"] or 720,
                            supports_streaming=True,
                        )
                    )

                await deliver_file(
                    bot_client=client,
                    user_client=runtime.user_client if use_ub else None,
                    uid=uid,
                    owner_id=runtime.owner_id,
                    bot_username=runtime.bot_username,
                    file_path=final,
                    caption=caption,
                    thumb=thumb,
                    attributes=attrs,
                    vid=vid,
                    quality=quality,
                    lang_code=lang,
                    title_clean=title_clean,
                    cache_enabled=(not clip_range),
                    progress_cb=on_upload_progress,
                    cancel_token=token,
                )

            db.add_stats(uid, size_mb)
            await rm(final)
            await rm(thumb)
            if msg is not None:
                await msg.delete()
            term_log("✅ DONE", f"[{uid}] Delivered {vid} ({size_mb:.1f} MB)", Colors.GREEN)

        except ValueError as exc:
            if str(exc) == "CANCELLED":
                if msg is not None:
                    await msg.edit(t("cancelled", ui_lang))
                cleanup_files_by_prefix(config.BOT_DOWNLOAD_DIR, f"{uid}_{vid}")
            else:
                raise
        except Exception as exc:
            term_log("❌ ERROR", f"[{uid}] {vid}: {exc}", Colors.RED)
            if msg is not None:
                await msg.edit(t("dl_error", ui_lang, err=str(exc)[:220]))
            cleanup_files_by_prefix(config.BOT_DOWNLOAD_DIR, f"{uid}_{vid}")
        finally:
            runtime.cancel_tokens.pop(task_id, None)
            runtime.active_task_keys.discard(task_id)
            runtime.active_user_tasks[uid] = max(0, runtime.active_user_tasks[uid] - 1)

    @client.on(events.CallbackQuery(pattern=b"^pl:"))
    async def on_playlist(event):
        uid = event.sender_id
        ui_lang = get_effective_lang(uid)
        parts = event.data.decode("utf-8").split(":")
        batch, quality, pl_id = int(parts[1]), parts[2], parts[3]
        lang = parts[4] if len(parts) > 4 else "orig"

        meta = db.get_video_meta(pl_id)
        if not meta or not meta.get("is_playlist"):
            return await event.answer(t("session_expired", ui_lang), alert=True)

        ids = meta["ids"]
        total = len(ids)
        task_id = f"{uid}_{pl_id}_{lang}"
        token = CancelToken(owner_uid=uid)
        runtime.cancel_tokens[task_id] = token
        cancel_kb = [[pbtn_inline(t("btn_cancel_pl", ui_lang), f"cancel:{task_id}".encode(), style="danger")]]

        mode_name = "MP3" if quality == "mp3" else f"{quality}p"
        await event.edit(
            t("pl_status", ui_lang, title=meta["title"], total=total, batch=batch, mode=mode_name),
            buttons=cancel_kb,
        )

        for i in range(0, total, batch):
            if token.cancelled:
                break
            chunk = ids[i:i + batch]
            await asyncio.gather(*[
                _process_playlist_item(client, vid, quality, uid, task_id, token, lang=lang, delay=j * 1.5, ui_lang=ui_lang)
                for j, vid in enumerate(chunk)
            ])

        if token.cancelled:
            await client.send_message(uid, t("cancelled", ui_lang))
        else:
            await client.send_message(uid, t("pl_done", ui_lang, total=total))
        runtime.cancel_tokens.pop(task_id, None)


async def _process_playlist_item(
    client: TelegramClient,
    vid: str,
    quality: str,
    uid: int,
    pl_task_id: str,
    token: CancelToken,
    lang: str = "orig",
    delay: float = 0.0,
    ui_lang: str = "en",
) -> None:
    if token.cancelled:
        return
    if delay:
        await asyncio.sleep(delay)
    if token.cancelled:
        return

    url = f"https://www.youtube.com/watch?v={vid}"
    try:
        info = await extract_info_async(url)
        title = info.get("title") or info.get("alt_title") or f"Video {vid}"
        uploader = info.get("uploader", "Unknown")
        duration = int(info.get("duration") or 0)
    except Exception as exc:
        term_log("❌ PL ITEM", f"[{uid}] Metadata error {vid}: {exc}", Colors.RED)
        return

    ru_title = await translate_title_to_ru(title) if ui_lang == "ru" else None
    item_tags = detect_video_tags(info, title)
    caption = build_video_caption(
        title=title,
        uploader=uploader,
        video_id=vid,
        tags_list=item_tags,
        translated_title=ru_title,
        is_youtube=True,
    )
    audio_title = ru_title or title

    cache_data = db.get_cache(vid, quality, lang=lang)
    if cache_data:
        cached_file_id, _ = cache_data
        try:
            await client.send_file(uid, cached_file_id, caption=caption)
            return
        except Exception:
            db.del_cache(vid, f"{quality}_{lang}" if lang in ("ru", "en", "ya") else quality)

    cancel_kb = [[pbtn_inline(t("btn_cancel_pl", ui_lang), f"cancel:{pl_task_id}".encode(), style="danger")]]
    status = await client.send_message(uid, t("pl_item_proc", ui_lang, title=title[:50]), buttons=cancel_kb)
    sb_pref = db.get_user_sponsorblock(uid)

    try:
        if quality == "mp3":
            final = await asyncio.to_thread(
                download_mp3, url, uid, vid, lang, token, config.BOT_DOWNLOAD_DIR, None, None, sb_pref
            )
            thumb = None
            attrs = [DocumentAttributeAudio(duration=duration, title=audio_title, performer=uploader)]
        else:
            raw_src = await asyncio.to_thread(
                download_video, url, quality, uid, vid, lang, token, config.BOT_DOWNLOAD_DIR, None, None, sb_pref
            )
            thumb_key = f"{uid}_{vid}_{lang}" if lang in ("ru", "en") else f"{uid}_{vid}"
            thumb = await asyncio.to_thread(make_thumb, config.BOT_DOWNLOAD_DIR, thumb_key)
            final = os.path.join(config.BOT_DOWNLOAD_DIR, f"{uid}_{vid}_{lang}_fast.mp4")
            ok_remux, err_remux = await asyncio.to_thread(process_video_direct, raw_src, final, token)
            if ok_remux:
                await rm(raw_src)
            elif os.path.exists(raw_src) and os.path.getsize(raw_src) > 0:
                term_log("⚠️ FFMPEG RETRY", f"[{uid}] Playlist remux skipped, using source file: {err_remux[:80]}", Colors.YELLOW)
                final = raw_src
            else:
                raise RuntimeError(f"FFmpeg remux failed: {err_remux[:140]}")
            info_p = await asyncio.to_thread(probe, final)
            attrs = [
                DocumentAttributeVideo(
                    duration=info_p["duration"] or duration,
                    w=info_p["width"] or 1280,
                    h=info_p["height"] or 720,
                    supports_streaming=True,
                )
            ]

        size_mb = os.path.getsize(final) / (1024 * 1024)
        async with runtime.upload_semaphore:
            if token.cancelled:
                raise ValueError("CANCELLED")
            max_mb = 3950 if (is_premium_user(uid) and runtime.is_premium) else 1950
            if size_mb > max_mb:
                await status.edit(t("pl_item_limit", ui_lang, title=title[:35], mb=size_mb))
                await rm(final)
                await rm(thumb)
                return

            use_ub = bool(size_mb > 1950 and runtime.is_premium and runtime.user_client)
            await deliver_file(
                bot_client=client,
                user_client=runtime.user_client if use_ub else None,
                uid=uid,
                owner_id=runtime.owner_id,
                bot_username=runtime.bot_username,
                file_path=final,
                caption=caption,
                thumb=thumb,
                attributes=attrs,
                vid=vid,
                quality=quality,
                lang_code=lang,
                title_clean=title,
                cache_enabled=True,
                cancel_token=token,
            )

        db.add_stats(uid, size_mb)
        await rm(final)
        await rm(thumb)
        await status.delete()
    except ValueError as exc:
        if str(exc) == "CANCELLED":
            await status.edit(t("pl_item_cancel", ui_lang, title=title[:35]))
            cleanup_files_by_prefix(config.BOT_DOWNLOAD_DIR, f"{uid}_{vid}")
            return
        raise
    except Exception as exc:
        await status.edit(t("pl_item_err", ui_lang, title=title[:30], err=str(exc)[:90]))
        cleanup_files_by_prefix(config.BOT_DOWNLOAD_DIR, f"{uid}_{vid}")
