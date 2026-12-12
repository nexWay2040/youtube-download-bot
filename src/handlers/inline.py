"""Inline mode (@botname query) for instant cached video search across chats."""

from telethon import TelegramClient, events, utils

from ..database import db
from ..i18n import t
from ..utils import get_effective_lang


def register_inline_handlers(client: TelegramClient) -> None:
    @client.on(events.InlineQuery())
    async def on_inline_query(event):
        ui_lang = get_effective_lang(event.sender_id)
        query = (event.text or "").strip()
        rows = db.search_cache(query, limit=15)
        results = []
        builder = event.builder

        for vid, q_key, title, _created, packed_file_id in rows:
            if not packed_file_id:
                continue
            try:
                doc = utils.resolve_bot_file_id(packed_file_id)
                if not doc:
                    continue
                display_title = f"{title or vid} [{q_key}]"
                results.append(
                    builder.document(
                        doc,
                        title=display_title[:64],
                        description=t("inline_desc", ui_lang, vid=vid, q_key=q_key),
                        text=f"🎬 **{title or vid}**\n🔗 https://youtu.be/{vid}",
                    )
                )
            except Exception:
                continue

        await event.answer(results, cache_time=10)
