"""Inline mode (@botname query) with live YouTube search, cache lookup, and deep-link download."""

import asyncio
from typing import Dict, List, Optional

from telethon import Button, TelegramClient, events, types
from telethon.errors import QueryIdInvalidError

from ..database import db
from ..downloader import search_youtube_inline_async
from ..i18n import t
from ..logger import Colors, term_log
from ..utils import format_seconds, get_effective_lang
from .state import runtime


def _dedup_cache_rows(rows: list) -> List[dict]:
    by_vid: Dict[str, dict] = {}
    for vid, q_key, title, _created, _packed_fid in rows:
        if not vid:
            continue
        item = by_vid.get(vid)
        if item is None:
            by_vid[vid] = {
                "id": vid,
                "title": title or vid,
                "channel": q_key,
                "duration": 0,
                "thumb": f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
                "cached_q": q_key,
            }
        elif q_key not in item["cached_q"]:
            item["cached_q"] += f", {q_key}"
    return list(by_vid.values())


async def build_inline_results(
    builder,
    items: List[dict],
    ui_lang: str,
    bot_username: str = "",
) -> list:
    """Convert normalized video items into safe Telethon InputBotInlineResult cards."""
    results = []
    uname = (bot_username or "").strip().lstrip("@")
    btn_label = t("inline_btn_download", ui_lang)
    cached_badge = t("inline_cached_badge", ui_lang)

    for idx, item in enumerate(items):
        vid = item["id"]
        title = (item.get("title") or vid).strip()
        channel = (item.get("channel") or "YouTube").strip()
        duration = int(item.get("duration") or 0)
        cached_q = item.get("cached_q")
        thumb_url = item.get("thumb") or f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
        yt_url = f"https://youtu.be/{vid}"

        desc_parts = []
        if cached_q:
            desc_parts.append(f"{cached_badge} ({cached_q})")
        if duration > 0:
            desc_parts.append(format_seconds(duration))
        if channel and not (cached_q and channel == cached_q):
            desc_parts.append(channel)
        description = " • ".join(desc_parts) if desc_parts else yt_url

        text_lines = [f"🎬 **{title}**"]
        if duration > 0:
            text_lines.append(f"⏱ `{format_seconds(duration)}` • 👤 {channel}")
        elif channel and not (cached_q and channel == cached_q):
            text_lines.append(f"👤 {channel}")
        text_lines.append(f"🔗 {yt_url}")
        msg_text = "\n".join(text_lines)

        buttons = [[Button.url(btn_label, f"https://t.me/{uname}?start=dl_{vid}")]] if uname else None
        thumb_doc = types.InputWebDocument(url=thumb_url, size=0, mime_type="image/jpeg", attributes=[])

        results.append(
            await builder.article(
                title=title[:128],
                description=description[:128],
                url=yt_url,
                thumb=thumb_doc,
                id=f"yt_{idx}_{vid}"[:64],
                text=msg_text,
                buttons=buttons,
            )
        )
    return results


def register_inline_handlers(client: TelegramClient) -> None:
    @client.on(events.InlineQuery())
    async def on_inline_query(event):
        uid = event.sender_id
        ui_lang = get_effective_lang(uid)
        query = (event.text or "").strip()
        builder = event.builder
        bot_uname = runtime.bot_username
        if not bot_uname:
            try:
                bot_uname = (await client.get_me()).username or ""
                runtime.bot_username = bot_uname
            except Exception:
                bot_uname = ""

        results = []
        has_real_results = False

        try:
            if not query:
                cached_items = _dedup_cache_rows(db.search_cache("", limit=15))[:10]
                if cached_items:
                    results = await build_inline_results(builder, cached_items, ui_lang, bot_uname)
                    has_real_results = True
                else:
                    results = [
                        await builder.article(
                            title=t("inline_hint_title", ui_lang),
                            description=t("inline_hint_desc", ui_lang),
                            id="inline_hint_empty",
                            text=t("inline_hint_title", ui_lang) + "\n" + t("inline_hint_desc", ui_lang),
                        )
                    ]
            elif len(query) < 2:
                cached_items = _dedup_cache_rows(db.search_cache(query, limit=8))
                if cached_items:
                    results = await build_inline_results(builder, cached_items, ui_lang, bot_uname)
                    has_real_results = True
                else:
                    results = [
                        await builder.article(
                            title=t("inline_hint_title", ui_lang),
                            description=t("inline_hint_desc", ui_lang),
                            id="inline_hint_short",
                            text=t("inline_hint_title", ui_lang) + "\n" + t("inline_hint_desc", ui_lang),
                        )
                    ]
            else:
                term_log("🔎 INLINE", f"[{uid}] {query[:60]}", Colors.BLUE)
                cached_items = _dedup_cache_rows(db.search_cache(query, limit=5))
                yt_items: List[dict] = []
                try:
                    yt_items = await asyncio.wait_for(search_youtube_inline_async(query, limit=8), timeout=7.5)
                except Exception as exc:
                    term_log("⚠️ INLINE", f"YouTube search timeout/error for {query[:40]!r}: {exc}", Colors.YELLOW)

                merged: List[dict] = []
                seen_vids = set()
                for item in cached_items + yt_items:
                    vid = item["id"]
                    if vid in seen_vids:
                        continue
                    seen_vids.add(vid)
                    merged.append(item)

                if merged:
                    results = await build_inline_results(builder, merged[:12], ui_lang, bot_uname)
                    has_real_results = True
                else:
                    results = [
                        await builder.article(
                            title=t("inline_no_results", ui_lang),
                            description=query[:64],
                            id="inline_no_results",
                            text=f"{t('inline_no_results', ui_lang)}: `{query[:64]}`",
                        )
                    ]

            await event.answer(
                results,
                cache_time=15 if has_real_results else 0,
                private=False,
                switch_pm=t("inline_btn_download", ui_lang) if bot_uname else None,
                switch_pm_param="start",
            )
        except QueryIdInvalidError:
            pass
        except Exception as exc:
            term_log("⚠️ INLINE", f"Inline query error ({query[:40]!r}): {exc}", Colors.YELLOW)
            try:
                await event.answer([], cache_time=0)
            except Exception:
                pass
