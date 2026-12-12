"""Bilingual localization (English & Russian) for the Telegram bot UI."""

from typing import Dict

SUPPORTED_LANGS = ("en", "ru")

STRINGS: Dict[str, Dict[str, str]] = {
    "en": {
        "welcome": (
            "👋 **Hi! I'm YouTube Download Bot v2.**\n\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "💬 **How it works:**\n"
            "➖ Send a YouTube / Shorts / Playlist link (optionally add `01:20-02:45` to clip)\n"
            "➖ Pick quality with buttons (estimated size shown)\n"
            "➖ Switch audio track (Original / Official Dub / Yandex AI RU)\n"
            "➖ Instant delivery straight to chat!\n\n"
            "⚡ **Direct Copy** — remuxed in 1–2s with 0% CPU re-encoding\n"
            "🛡 **File size limit:** {limit}\n"
            "━━━━━━━━━━━━━━━━━━━━"
        ),
        "limit_4gb": "4 GB 💎",
        "limit_2gb": "2 GB",
        "btn_admin_panel": "👑 Admin Panel",
        "btn_cache": "⚡ Video Cache",
        "btn_whitelist": "💎 Whitelist (4 GB)",
        "btn_users": "👥 Users",
        "btn_commands": "📜 Commands",
        "btn_stats": "📊 Stats",
        "btn_about": "ℹ️ About & Limits",
        "btn_help": "❓ How to Use",
        "btn_my_stats": "📊 My Stats",
        "btn_lang": "🌐 Language",
        "lang_prompt": "🌐 **Choose interface language:**",
        "lang_updated": "✅ Interface language set to **English**.",
        "banned": "❌ Your account is banned from using this bot.",
        "too_many_tasks": "⏳ You already have {count} active downloads. Please wait for one to finish or cancel it.",
        "analyzing_playlist": "🔄 **Playlist detected! Scanning...**",
        "playlist_empty": "❌ Playlist is empty or private.",
        "playlist_err": "❌ Playlist error:\n`{err}`",
        "analyzing_video": "🔄 **Analyzing video and formats...**",
        "live_unsupported": "❌ Live streams are not supported.",
        "analyze_err": "❌ Failed to analyze video:\n`{err}`",
        "session_expired": "⚠️ Session expired. Please send the link again.",
        "author": "Author",
        "duration": "Duration",
        "max_quality": "Max quality",
        "format": "Type",
        "clip_range": "✂️ Clip segment: `{start}` → `{end}`",
        "choose_quality": "👇 *Choose quality to download:*",
        "choose_pl_quality": "👇 *Choose quality for playlist videos:*",
        "videos_count": "Videos",
        "audio_selected": "Audio",
        "official_dub_note": "🔊 Audio: **🇷🇺 Official Dub available**\n",
        "yandex_ai_note": "🤖 Available: **Yandex AI Russian Dub**\n",
        "lang_ru": "🇷🇺 Dub",
        "lang_en": "🇬🇧 Original",
        "lang_ya": "🤖 Yandex AI",
        "lang_orig": "Original audio",
        "btn_ya": "🤖 Yandex AI (RU)",
        "btn_orig": "🇬🇧 Original",
        "btn_ru_dub": "🇷🇺 RU Dub",
        "btn_pl_mp3": "🎵 Full Playlist (MP3)",
        "btn_dl_mp3": "🎵 Download MP3 (~{mb} MB)",
        "btn_ai_summary": "📝 AI Summary (Gemini)",
        "btn_cancel": "❌ Cancel download",
        "btn_cancel_pl": "❌ Cancel playlist",
        "starting_toast": "🚀 Starting download...",
        "preparing": "⏳ **Preparing download...**\nQuality: `{q}` | Audio: `{lang}`",
        "downloading_progress": (
            "📥 **Downloading from YouTube**\n"
            "🎬 Quality: **{q}** | Audio: **{lang}**\n\n"
            "📊 {bar} **{pct:.1f}%** ({dl_mb:.1f}/{tot_mb:.1f} MB)\n"
            "⚡ Speed: **{speed:.2f} MB/s**\n"
            "⏳ ETA: **{eta}s**"
        ),
        "downloading_progress_unknown": (
            "📥 **Downloading from YouTube**\n"
            "🎬 Quality: **{q}** | Audio: **{lang}**\n\n"
            "📦 Downloaded: **{dl_mb:.1f} MB**\n"
            "⚡ Speed: **{speed:.2f} MB/s**"
        ),
        "cache_hit": "⚡ **Found in cache! Sending immediately...**",
        "cache_tag": "Sent from cache",
        "dub_generating": "🤖 **Generating Yandex AI Russian voiceover...**",
        "dub_merging": "⚡ **Mixing audio tracks (Direct Copy)...**",
        "dub_fallback": "⚠️ **Yandex AI voiceover unavailable — saving original audio...**",
        "clip_cutting": "✂️ **Cutting clip (`{start}`–`{end}`, Direct Copy)...**",
        "size_exceeded": "❌ **File exceeds your size limit**\n📦 Size: `{size:.1f} MB`\n🛡 Your limit: `{limit} MB`",
        "uploading_start": "⚙️ **File ready!**\n📤 Uploading to Telegram [{contour}]...",
        "uploading_progress": (
            "🚀 **Uploading to Telegram** [{contour}]\n"
            "🔊 Audio: **{lang}**\n\n"
            "📊 {bar} **{pct:.1f}%**\n"
            "⚡ Speed: **{speed:.1f} MB/s**\n"
            "⏳ ETA: **{eta}**"
        ),
        "finalizing": "⚡ **Finalizing and sending...**",
        "cancelled": "❌ **Download cancelled.**",
        "cancel_requested": "🛑 Cancelling download...",
        "cancel_forbidden": "⛔ You can only cancel your own downloads.",
        "task_finished": "⚠️ Task already finished or cancelled.",
        "dl_error": "❌ **Download error:**\n`{err}`",
        "ai_thinking": "🤖 **Gemini is analyzing the video...**",
        "ai_disabled": "⚠️ AI Summary is disabled (GEMINI_API_KEY is not configured).",
        "ai_failed": "❌ Failed to generate summary: `{err}`",
        "about_text": (
            "ℹ️ **ABOUT & LIMITS**\n\n"
            "🛡 Your file size limit: **{limit}**\n"
            "🚀 Engine: Direct Copy (no video re-encoding)\n"
            "⚡ Cache: previously downloaded files arrive in 0.1s\n"
            "✂️ Tip: append `01:20-02:45` to any YouTube link to download just that clip!"
        ),
        "help_text": (
            "💬 **HOW TO USE:**\n\n"
            "1. Copy a YouTube Video, Shorts, Live VOD, or Playlist URL.\n"
            "2. Send it to this chat (optionally add `MM:SS-MM:SS` to trim a clip).\n"
            "3. Pick quality or MP3 using the inline buttons.\n"
            "4. Use `@botname query` in any chat to search cached videos inline!"
        ),
        "my_stats": "📊 **YOUR ACTIVITY:**\n\n🎬 Videos downloaded: `{vids}`\n💾 Total traffic: `{gb:.2f} GB` ({mb:.0f} MB)",
        "no_perms": "❌ Insufficient permissions.",
        "kind_video": "🎥 Video",
        "kind_shorts": "📱 Shorts",
        "already_downloading": "⏳ Already downloading...",
        "pl_status": (
            "📚 **{title}**\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "🎞 Videos: `{total}` | Batch: `{batch}`\n"
            "📐 Mode: `{mode}`\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "⏳ *Processing...*"
        ),
        "pl_done": "✅ **Playlist complete!**\n🎞 Delivered `{total}` items.",
        "pl_item_proc": "📥 **Processing:**\n`{title}`",
        "pl_item_limit": "❌ `{title}`: {mb:.0f} MB > limit",
        "pl_item_cancel": "❌ `{title}`: Cancelled.",
        "pl_item_err": "❌ `{title}`: `{err}`",
        "bot_stats_text": (
            "📊 **BOT STATS**\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "👥 Users: `{users}`\n"
            "🎬 Downloaded: `{videos}`\n"
            "💾 Traffic: `{gb:.2f} GB`\n"
            "⚡ Cached: `{cache}`"
        ),
        "inline_desc": "ID: {vid} • {q_key} • Instant from cache",
        "inline_btn_download": "📥 Download in Bot",
        "inline_cached_badge": "⚡ Cached",
        "inline_hint_title": "🔍 Type a YouTube search query or link",
        "inline_hint_desc": "Example: @bot GTA 6 trailer",
        "inline_no_results": "❌ Nothing found on YouTube",
        "adm_commands_text": (
            "📜 <b>BOT COMMANDS</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "👑 <b>Owner:</b>\n"
            "• <code>/addadmin &lt;ID|@username&gt;</code> — Grant admin role\n"
            "• <code>/deladmin &lt;ID|@username&gt;</code> — Revoke admin role\n"
            "• <code>/delcache &lt;video_id&gt; [quality]</code> — Delete entry from DB &amp; disk\n"
            "• <code>/clearcache</code> — Clear entire cache\n\n"
            "🔧 <b>Admin:</b>\n"
            "• <code>/admin</code> — Interactive admin panel\n"
            "• <code>/commands</code> or <code>/help</code> — Command list\n"
            "• <code>/cache [page|query]</code> — Cache manager\n"
            "• <code>/users</code> — Last 50 users\n"
            "• <code>/admins</code> — List admins\n"
            "• <code>/whitelist</code> — 4 GB whitelist\n"
            "• <code>/addpremium &lt;ID|@username&gt;</code> — Grant 4 GB limit\n"
            "• <code>/delpremium &lt;ID|@username&gt;</code> — Revoke 4 GB limit\n"
            "• <code>/ban &lt;ID|@username&gt;</code> / <code>/unban</code> — Ban / unban\n"
            "• <code>/broadcast &lt;text&gt;</code> — Broadcast message\n\n"
            "👤 <b>All users:</b>\n"
            "• <code>/start</code>, <code>/menu</code> — Menu &amp; keyboard\n"
            "• <code>/lang</code> — Switch language (EN / RU)\n"
            "• <code>/sponsorblock</code> — Toggle SponsorBlock"
        ),
        "adm_role_owner": "👑 OWNER",
        "adm_role_admin": "🔧 ADMIN",
        "adm_prem_on": "Enabled (4 GB)",
        "adm_prem_off": "Standard (2 GB)",
        "adm_panel_text": (
            "{role} **CONTROL PANEL**\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "👥 Users: `{users}`\n"
            "🎬 Downloaded: `{videos}`\n"
            "💾 Traffic: `{gb:.2f} GB`\n"
            "⚡ Cached files: `{cache}`\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "🚀 Engine: `Direct Copy` (0% CPU)\n"
            "💎 Premium contour: `{prem}`\n"
            "👑 Owner: `{owner}`\n"
            "🔧 Extra admins: `{admins}`"
        ),
        "adm_btn_users": "👥 Users",
        "adm_btn_whitelist": "💎 Whitelist",
        "adm_btn_cache": "⚡ Video Cache",
        "adm_btn_admins": "🔧 Admins",
        "adm_btn_lang": "🌐 Language / Язык",
        "adm_btn_commands": "📜 Commands",
        "adm_btn_refresh": "🔄 Refresh",
        "adm_btn_back": "🔙 Back",
        "adm_btn_back_adm": "🔙 Admin Panel",
        "adm_access_denied": "❌ Access denied.",
        "adm_owner_only": "⛔ Owner only!",
        "adm_refreshed": "🔄 Refreshed",
        "adm_cache_empty": "⚡ **Video cache is empty.**",
        "adm_cache_header": "⚡ <b>VIDEO CACHE</b> (Page <code>{page}/{max_page}</code> | Total: <code>{total}</code>)\n━━━━━━━━━━━━━━━━━━━━",
        "adm_cache_jump": "\n━━━━━━━━━━━━━━━━━━━━\n💡 <i>Jump:</i> <code>/cache &lt;page&gt;</code>",
        "adm_cache_page_err": "❌ Page `{page}` not found (1–{max_page}).",
        "adm_cache_send": "🎬 Send",
        "adm_cache_del": "🗑 Delete",
        "adm_cache_prev": "◀️ Prev",
        "adm_cache_next": "Next ▶️",
        "adm_cache_clear_all": "💥 Clear all",
        "adm_cache_clear_confirm": "⚠️ **Clear the entire video cache in SQLite?**",
        "adm_cache_clear_yes": "💥 YES, CLEAR ALL",
        "adm_cache_clear_no": "❌ Cancel",
        "adm_cache_cleared": "✅ Cache cleared!",
        "adm_cache_search_empty": "🔍 Nothing found in cache for `{q}`.",
        "adm_cache_search_title": "🔍 <b>Cache search results for '{q}':</b>\n",
        "adm_cache_missing": "⚠️ Entry missing from cache.",
        "adm_cache_sending": "🚀 Sending from cache...",
        "adm_cache_sent_caption": "🎬 <b>{title}</b> [{flag} {q}p]\n⚡ <i>Sent from cache</i>",
        "adm_cache_send_err": "❌ Failed to send from cache:\n`{err}`",
        "adm_cache_deleted": "✅ Deleted: {vid} [{q_key}]",
        "adm_cache_already_del": "⚠️ Entry already deleted.",
        "adm_cache_del_ok": "✅ Removed `{vid}` ({deleted} DB rows, {cleaned} files).",
        "adm_cache_not_found": "⚠️ `{vid}` not found in cache.",
        "adm_cache_manual_cleared": "✅ Cleared {count} cache entries.",
        "adm_whitelist_title": "💎 <b>4 GB Whitelist:</b>\n",
        "adm_whitelist_hint": "\n💡 <i>/addpremium &lt;ID|@username&gt; | /delpremium</i>",
        "adm_users_title": "👥 <b>Last {limit} users:</b>\n",
        "adm_admins_title": "🔧 <b>Bot Admins:</b>\n\n👑 <b>Owner:</b> <code>{owner}</code>\n",
        "adm_admins_none": "📭 No extra admins.",
        "adm_admins_hint": "\n💡 <i>/addadmin &lt;ID|@username&gt; | /deladmin</i>",
        "adm_addadmin_already_owner": "⚠️ User is already the owner.",
        "adm_addadmin_already": "⚠️ {link} is already an admin.",
        "adm_addadmin_ok": "✅ {link} promoted to **admin**.",
        "adm_deladmin_not_found": "⚠️ User is not in the admin list.",
        "adm_deladmin_ok": "🗑 {link} removed from admins.",
        "adm_addprem_ok": "✅ {link} added to 4 GB whitelist.",
        "adm_delprem_ok": "🗑 {link} removed from whitelist.",
        "adm_ban_owner": "❌ Cannot ban the bot owner.",
        "adm_ban_admin": "❌ Only the owner can ban admins.",
        "adm_ban_ok": "⛔ {link} banned.",
        "adm_unban_ok": "✅ {link} unbanned.",
        "adm_bc_start": "📣 Broadcasting to {total} users...",
        "adm_bc_msg": "🔔 **Announcement:**\n\n{text}",
        "adm_bc_done": "✅ Broadcast finished: delivered to `{ok}/{total}` users.",
    },
    "ru": {
        "welcome": (
            "👋 **Привет! Я YouTube Download Bot v2.**\n\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "💬 **Как пользоваться:**\n"
            "➖ Отправь ссылку на YouTube / Shorts / плейлист (можно с таймкодом `01:20-02:45`)\n"
            "➖ Выбери качество кнопками (примерный размер указан рядом)\n"
            "➖ При необходимости переключи озвучку (Оригинал / Дубляж / Яндекс AI)\n"
            "➖ Мгновенная доставка прямо в чат!\n\n"
            "⚡ **Direct Copy** — скачивание без перекодирования (0% CPU)\n"
            "🛡 **Максимальный размер:** {limit}\n"
            "━━━━━━━━━━━━━━━━━━━━"
        ),
        "limit_4gb": "4 ГБ 💎",
        "limit_2gb": "2 ГБ",
        "btn_admin_panel": "👑 Админ-панель",
        "btn_cache": "⚡ Кэш роликов",
        "btn_whitelist": "💎 Белый список (4 ГБ)",
        "btn_users": "👥 Пользователи",
        "btn_commands": "📜 Список команд",
        "btn_stats": "📊 Статистика",
        "btn_about": "ℹ️ О боте и лимитах",
        "btn_help": "❓ Как пользоваться",
        "btn_my_stats": "📊 Моя статистика",
        "btn_lang": "🌐 Язык / Language",
        "lang_prompt": "🌐 **Выберите язык интерфейса:**",
        "lang_updated": "✅ Язык интерфейса: **Русский**.",
        "banned": "❌ Ваш аккаунт заблокирован в боте.",
        "too_many_tasks": "⏳ У вас уже запущено {count} активных загрузок. Дождитесь завершения или отмените одну из них.",
        "analyzing_playlist": "🔄 **Обнаружен плейлист! Сканирую...**",
        "playlist_empty": "❌ Плейлист пуст или скрыт настройками приватности.",
        "playlist_err": "❌ Ошибка загрузки плейлиста:\n`{err}`",
        "analyzing_video": "🔄 **Проверяю ссылку и форматы...**",
        "live_unsupported": "❌ Прямые эфиры не поддерживаются.",
        "analyze_err": "❌ Ошибка анализа видео:\n`{err}`",
        "session_expired": "⚠️ Сессия устарела. Отправьте ссылку повторно.",
        "author": "Автор",
        "duration": "Длительность",
        "max_quality": "Макс. качество",
        "format": "Формат",
        "clip_range": "✂️ Фрагмент: `{start}` → `{end}`",
        "choose_quality": "👇 *Выберите качество для загрузки:*",
        "choose_pl_quality": "👇 *Выберите качество для плейлиста:*",
        "videos_count": "Роликов",
        "audio_selected": "Выбрано",
        "official_dub_note": "🔊 Озвучка: **🇷🇺 Официальный дубляж** *(доступен выбор)*\n",
        "yandex_ai_note": "🤖 Доступен: **Нейроперевод Яндекс AI**\n",
        "lang_ru": "🇷🇺 Дубляж",
        "lang_en": "🇬🇧 Оригинал",
        "lang_ya": "🤖 Яндекс AI",
        "lang_orig": "Оригинальный звук",
        "btn_ya": "🤖 Перевод Яндекс",
        "btn_orig": "🇬🇧 Оригинал",
        "btn_ru_dub": "🇷🇺 Дубляж",
        "btn_pl_mp3": "🎵 Весь плейлист в MP3",
        "btn_dl_mp3": "🎵 Скачать MP3 (~{mb} МБ)",
        "btn_ai_summary": "📝 Пересказ AI (Gemini)",
        "btn_cancel": "❌ Отменить загрузку",
        "btn_cancel_pl": "❌ Отменить весь плейлист",
        "starting_toast": "🚀 Запускаю загрузку...",
        "preparing": "⏳ **Подготовка к загрузке...**\nКачество: `{q}` | Звук: `{lang}`",
        "downloading_progress": (
            "📥 **Скачивание с YouTube**\n"
            "🎬 Качество: **{q}** | Звук: **{lang}**\n\n"
            "📊 {bar} **{pct:.1f}%** ({dl_mb:.1f}/{tot_mb:.1f} МБ)\n"
            "⚡ Скорость: **{speed:.2f} МБ/с**\n"
            "⏳ Осталось: **{eta}с**"
        ),
        "downloading_progress_unknown": (
            "📥 **Скачивание с YouTube**\n"
            "🎬 Качество: **{q}** | Звук: **{lang}**\n\n"
            "📦 Скачано: **{dl_mb:.1f} МБ**\n"
            "⚡ Скорость: **{speed:.2f} МБ/с**"
        ),
        "cache_hit": "⚡ **Найдено в кэше! Отправка без задержки...**",
        "cache_tag": "Отправлено из кэша",
        "dub_generating": "🤖 **Нейросеть Яндекса генерирует русскую озвучку...**",
        "dub_merging": "⚡ **Сведение дорожек (Direct Copy)...**",
        "dub_fallback": "⚠️ **Озвучка Яндекса недоступна — сохраняю оригинал...**",
        "clip_cutting": "✂️ **Обрезка фрагмента (`{start}`–`{end}`, Direct Copy)...**",
        "size_exceeded": "❌ **Файл превышает допустимый лимит**\n📦 Размер: `{size:.1f} МБ`\n🛡 Ваш лимит: `{limit} МБ`",
        "uploading_start": "⚙️ **Файл готов!**\n📤 Загрузка в Telegram [{contour}]...",
        "uploading_progress": (
            "🚀 **Выгрузка в Telegram** [{contour}]\n"
            "🔊 Звук: **{lang}**\n\n"
            "📊 {bar} **{pct:.1f}%**\n"
            "⚡ Скорость: **{speed:.1f} МБ/с**\n"
            "⏳ Осталось: **{eta}**"
        ),
        "finalizing": "⚡ **Финализация и отправка...**",
        "cancelled": "❌ **Операция отменена пользователем.**",
        "cancel_requested": "🛑 Загрузка прерывается...",
        "cancel_forbidden": "⛔ Вы можете отменить только свою загрузку.",
        "task_finished": "⚠️ Задача уже завершена или отменена.",
        "dl_error": "❌ **Ошибка при загрузке:**\n`{err}`",
        "ai_thinking": "🤖 **Gemini анализирует видео...**",
        "ai_disabled": "⚠️ AI-пересказ отключён (не задан GEMINI_API_KEY).",
        "ai_failed": "❌ Не удалось сделать пересказ: `{err}`",
        "about_text": (
            "ℹ️ **О СЕРВИСЕ И ЛИМИТАХ**\n\n"
            "🛡 Ваш текущий лимит на файл: **{limit}**\n"
            "🚀 Движок: Direct Copy (без пережатия видео)\n"
            "⚡ Кэш: ранее скачанные ролики отдаются за 0.1 сек\n"
            "✂️ Совет: добавьте `01:20-02:45` к ссылке, чтобы скачать только нужный фрагмент!"
        ),
        "help_text": (
            "💬 **ИНСТРУКЦИЯ:**\n\n"
            "1. Скопируйте ссылку на видео, Shorts, запись стрима или плейлист YouTube.\n"
            "2. Отправьте её боту (при желании допишите `ММ:СС-ММ:СС` для обрезки).\n"
            "3. Выберите качество или MP3 кнопками.\n"
            "4. В любом чате можно написать `@имя_бота запрос` для поиска по кэшу!"
        ),
        "my_stats": "📊 **ВАША АКТИВНОСТЬ:**\n\n🎬 Скачано роликов: `{vids}`\n💾 Загружено трафика: `{gb:.2f} ГБ` ({mb:.0f} МБ)",
        "no_perms": "❌ Недостаточно прав.",
        "kind_video": "🎥 Видео",
        "kind_shorts": "📱 Shorts",
        "already_downloading": "⏳ Уже скачивается...",
        "pl_status": (
            "📚 **{title}**\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "🎞 Роликов: `{total}` | Пачки по `{batch}`\n"
            "📐 Режим: `{mode}`\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "⏳ *Обработка запущена...*"
        ),
        "pl_done": "✅ **Плейлист полностью обработан!**\n🎞 Доставлено `{total}` файлов.",
        "pl_item_proc": "📥 **Обрабатывается:**\n`{title}`",
        "pl_item_limit": "❌ `{title}`: {mb:.0f} МБ > лимита",
        "pl_item_cancel": "❌ `{title}`: Отменено.",
        "pl_item_err": "❌ Ошибка `{title}`: `{err}`",
        "bot_stats_text": (
            "📊 **СТАТИСТИКА БОТА**\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "👥 Всего пользователей: `{users}`\n"
            "🎬 Скачано роликов: `{videos}`\n"
            "💾 Всего трафика: `{gb:.2f} ГБ`\n"
            "⚡ Файлов в кэше: `{cache}`"
        ),
        "inline_desc": "ID: {vid} • {q_key} • Мгновенно из кэша",
        "inline_btn_download": "📥 Скачать в боте",
        "inline_cached_badge": "⚡ В кэше",
        "inline_hint_title": "🔍 Введите запрос для поиска на YouTube или ссылку",
        "inline_hint_desc": "Например: название видео или ссылка YouTube",
        "inline_no_results": "❌ Ничего не найдено на YouTube",
        "adm_commands_text": (
            "📜 <b>СПИСОК КОМАНД БОТА</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "👑 <b>Владелец:</b>\n"
            "• <code>/addadmin &lt;ID|@username&gt;</code> — Назначить админа\n"
            "• <code>/deladmin &lt;ID|@username&gt;</code> — Снять админа\n"
            "• <code>/delcache &lt;video_id&gt; [качество]</code> — Удалить из БД и диска\n"
            "• <code>/clearcache</code> — Полная очистка кэша\n\n"
            "🔧 <b>Администратор:</b>\n"
            "• <code>/admin</code> — Админ-панель\n"
            "• <code>/commands</code> или <code>/help</code> — Список команд\n"
            "• <code>/cache [номер|поиск]</code> — Менеджер кэша\n"
            "• <code>/users</code> — Последние 50 пользователей\n"
            "• <code>/admins</code> — Список администраторов\n"
            "• <code>/whitelist</code> — Белый список 4 ГБ\n"
            "• <code>/addpremium &lt;ID|@username&gt;</code> — Выдать лимит 4 ГБ\n"
            "• <code>/delpremium &lt;ID|@username&gt;</code> — Забрать лимит 4 ГБ\n"
            "• <code>/ban &lt;ID|@username&gt;</code> / <code>/unban</code> — Бан / разбан\n"
            "• <code>/broadcast &lt;текст&gt;</code> — Рассылка всем\n\n"
            "👤 <b>Пользователи:</b>\n"
            "• <code>/start</code>, <code>/menu</code> — Меню и кнопки\n"
            "• <code>/lang</code> — Сменить язык (RU / EN)\n"
            "• <code>/sponsorblock</code> — Вырезать рекламу (SponsorBlock)"
        ),
        "adm_role_owner": "👑 ВЛАДЕЛЕЦ",
        "adm_role_admin": "🔧 АДМИНИСТРАТОР",
        "adm_prem_on": "Включен (4 ГБ)",
        "adm_prem_off": "Стандарт (2 ГБ)",
        "adm_panel_text": (
            "{role} **ПАНЕЛЬ УПРАВЛЕНИЯ**\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "👥 Пользователей: `{users}`\n"
            "🎬 Скачано видео: `{videos}`\n"
            "💾 Всего трафика: `{gb:.2f} ГБ`\n"
            "⚡ Роликов в кэше: `{cache}`\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "🚀 Движок: `Direct Copy` (0% CPU)\n"
            "💎 Premium контур: `{prem}`\n"
            "👑 Владелец: `{owner}`\n"
            "🔧 Доп. админов: `{admins}`"
        ),
        "adm_btn_users": "👥 Юзеры",
        "adm_btn_whitelist": "💎 Белый список",
        "adm_btn_cache": "⚡ Кэш роликов",
        "adm_btn_admins": "🔧 Админы",
        "adm_btn_lang": "🌐 Язык / Language",
        "adm_btn_commands": "📜 Все команды",
        "adm_btn_refresh": "🔄 Обновить",
        "adm_btn_back": "🔙 Назад",
        "adm_btn_back_adm": "🔙 В админку",
        "adm_access_denied": "❌ Доступ запрещен.",
        "adm_owner_only": "⛔ Только для владельца!",
        "adm_refreshed": "🔄 Данные обновлены",
        "adm_cache_empty": "⚡ **Кэш видео пуст.**",
        "adm_cache_header": "⚡ <b>КЭШ РОЛИКОВ</b> (Стр. <code>{page}/{max_page}</code> | Всего: <code>{total}</code>)\n━━━━━━━━━━━━━━━━━━━━",
        "adm_cache_jump": "\n━━━━━━━━━━━━━━━━━━━━\n💡 <i>Переход:</i> <code>/cache &lt;номер&gt;</code>",
        "adm_cache_page_err": "❌ Страница `{page}` не найдена (1–{max_page}).",
        "adm_cache_send": "🎬 Отправить",
        "adm_cache_del": "🗑 Удалить",
        "adm_cache_prev": "◀️ Назад",
        "adm_cache_next": "Вперёд ▶️",
        "adm_cache_clear_all": "💥 Очистить всё",
        "adm_cache_clear_confirm": "⚠️ **ВЫ УВЕРЕНЫ, ЧТО ХОТИТЕ ПОЛНОСТЬЮ ОЧИСТИТЬ КЭШ?**",
        "adm_cache_clear_yes": "💥 ДА, УДАЛИТЬ ВСЁ",
        "adm_cache_clear_no": "❌ Отмена",
        "adm_cache_cleared": "✅ Весь кэш успешно удалён!",
        "adm_cache_search_empty": "🔍 В кэше ничего не найдено по запросу `{q}`.",
        "adm_cache_search_title": "🔍 <b>Поиск в кэше по '{q}':</b>\n",
        "adm_cache_missing": "⚠️ Запись не найдена в кэше.",
        "adm_cache_sending": "🚀 Отправляю из кэша...",
        "adm_cache_sent_caption": "🎬 <b>{title}</b> [{flag} {q}p]\n⚡ <i>Отправлено из базы кэша</i>",
        "adm_cache_send_err": "❌ Ошибка отправки из кэша:\n`{err}`",
        "adm_cache_deleted": "✅ Удалено: {vid} [{q_key}]",
        "adm_cache_already_del": "⚠️ Запись уже удалена.",
        "adm_cache_del_ok": "✅ Удалено `{vid}` (БД: {deleted}, Диск: {cleaned}).",
        "adm_cache_not_found": "⚠️ `{vid}` не найдено в кэше.",
        "adm_cache_manual_cleared": "✅ Кэш очищен (удалено записей: {count}).",
        "adm_whitelist_title": "💎 <b>Белый список (лимит 4 ГБ):</b>\n",
        "adm_whitelist_hint": "\n💡 <i>/addpremium &lt;ID|@username&gt; | /delpremium</i>",
        "adm_users_title": "👥 <b>Последние {limit} пользователей:</b>\n",
        "adm_admins_title": "🔧 <b>Администраторы бота:</b>\n\n👑 <b>Владелец:</b> <code>{owner}</code>\n",
        "adm_admins_none": "📭 Дополнительных админов нет.",
        "adm_admins_hint": "\n💡 <i>/addadmin &lt;ID|@username&gt; | /deladmin</i>",
        "adm_addadmin_already_owner": "⚠️ Этот пользователь уже владелец.",
        "adm_addadmin_already": "⚠️ {link} уже является администратором.",
        "adm_addadmin_ok": "✅ {link} назначен **администратором**.",
        "adm_deladmin_not_found": "⚠️ Пользователь не найден среди админов.",
        "adm_deladmin_ok": "🗑 {link} снят с должности администратора.",
        "adm_addprem_ok": "✅ {link} добавлен в белый список (4 ГБ).",
        "adm_delprem_ok": "🗑 {link} удалён из белого списка.",
        "adm_ban_owner": "❌ Нельзя заблокировать владельца.",
        "adm_ban_admin": "❌ Только владелец может банить админов.",
        "adm_ban_ok": "⛔ {link} заблокирован.",
        "adm_unban_ok": "✅ {link} разблокирован.",
        "adm_bc_start": "📣 Начинаю рассылку для {total} пользователей...",
        "adm_bc_msg": "🔔 **Оповещение:**\n\n{text}",
        "adm_bc_done": "✅ Рассылка завершена! Доставлено: `{ok}/{total}`.",
    },
}


def detect_lang(tg_lang_code: str = "", default: str = "en") -> str:
    code = (tg_lang_code or "").lower()
    if code.startswith(("ru", "uk", "be", "kk")):
        return "ru"
    if code.startswith("en"):
        return "en"
    return default if default in SUPPORTED_LANGS else "en"


def t(key: str, _lang: str = "ru", /, **kwargs) -> str:
    """Resolve a localized message template safely without kwarg collisions."""
    lang_map = STRINGS.get(_lang) or STRINGS["en"]
    template = lang_map.get(key) or STRINGS["en"].get(key) or key
    return template.format(**kwargs) if kwargs else template


CONSOLE_STRINGS: Dict[str, Dict[str, str]] = {
    "en": {
        "menu_title": "  🎛️  CONTROL MENU\n",
        "m_start": "START BOT",
        "m_userbot": "Premium Userbot (4 GB):",
        "m_engine": "Video Engine:",
        "m_tg_proxy": "Telegram Proxy (SOCKS5):",
        "m_yt_proxy": "YouTube Proxy (yt-dlp):",
        "m_batch": "Playlist Batch Size:",
        "m_cookies": "YouTube Cookies:",
        "m_quickstart": "Quick Start (skip menu):",
        "m_reset_ub": "Reset userbot session",
        "m_owner": "Owner ID:",
        "m_admins": "Additional admins:",
        "m_lang": "Console & Bot Language:",
        "m_exit": "Exit",
        "prompt_choice": "Select action (0-9, A-C):",
        "enabled": "ENABLED",
        "disabled": "DISABLED",
        "session_ok": "(session found ✅)",
        "session_prompt": "(will prompt on start)",
        "not_set": "NOT SET ⚠️",
        "not_set_simple": "not set",
        "videos_unit": "{n} videos",
        "press_enter": "Press Enter to return to menu...",
        "engine_note": "Pure Direct Copy is active (0% GPU/CPU video re-encoding).",
        "batch_prompt": "Concurrent playlist items per batch:",
        "browser_list": "1 - Chrome | 2 - Firefox | 3 - Edge | 4 - Brave | 0 - Disable",
        "browser_prompt": "Choose browser:",
        "ub_removed": "Userbot session removed.",
        "owner_prompt": "Enter owner Telegram ID (digits):",
        "admins_list": "Configured admins:",
        "admins_hint": "Manage admins in Telegram with /addadmin and /deladmin",
        "lang_switched": "Console & default bot language set to: English (en)",
        "yt_proxy_note": "YouTube proxy (yt-dlp): {state} (disable if YouTube works faster directly!)",
        "cleanup_log": "Removed {n} stale temp files ({mb:.1f} MB)",
        "init_bot": "Starting Telegram Bot client...",
        "bot_auth": "Authorized: @{uname} (ID: {uid})",
        "ub_connect": "Connecting userbot session (4 GB contour)...",
        "ub_info": "Userbot: {name} | Premium: {prem}",
        "prem_yes": "Yes (4 GB) 💎",
        "prem_no": "No (2 GB)",
        "standalone": "Userbot disabled. Max file size: 2 GB.",
        "ffmpeg_missing": "FFmpeg not found on PATH!",
        "ready": "Bot is online and waiting for links...",
        "headless": "Starting directly without interactive TUI menu",
        "quickstart_wait": "QUICK START — launching in 5s (press any key for menu)...",
        "stopped": "Bot stopped gracefully.",
    },
    "ru": {
        "menu_title": "  🎛️  ГЛАВНОЕ МЕНЮ УПРАВЛЕНИЯ\n",
        "m_start": "ЗАПУСТИТЬ БОТА",
        "m_userbot": "Premium-юзербот (4 ГБ):",
        "m_engine": "Видеодвижок:",
        "m_tg_proxy": "Прокси Telegram (SOCKS5):",
        "m_yt_proxy": "Прокси YouTube (yt-dlp):",
        "m_batch": "Пачка в плейлисте:",
        "m_cookies": "YouTube Cookies:",
        "m_quickstart": "Быстрый старт (без меню):",
        "m_reset_ub": "Сбросить сессию юзербота",
        "m_owner": "ID Владельца:",
        "m_admins": "Дополнительные админы:",
        "m_lang": "Язык консоли и бота:",
        "m_exit": "Выход из программы",
        "prompt_choice": "Выберите действие (0-9, A-C):",
        "enabled": "ВКЛЮЧЕН",
        "disabled": "ВЫКЛЮЧЕН",
        "session_ok": "(сессия есть ✅)",
        "session_prompt": "(запросит при старте)",
        "not_set": "НЕ ЗАДАН ⚠️",
        "not_set_simple": "не заданы",
        "videos_unit": "по {n} видео",
        "press_enter": "Нажмите Enter для возврата в меню...",
        "engine_note": "Используется чистый Direct Copy (0% нагрузки на CPU/GPU).",
        "batch_prompt": "Количество одновременных загрузок в пачке:",
        "browser_list": "1 - Chrome | 2 - Firefox | 3 - Edge | 4 - Brave | 0 - Выключить",
        "browser_prompt": "Выберите браузер:",
        "ub_removed": "Сессия юзербота удалена.",
        "owner_prompt": "Введите Telegram ID владельца (число):",
        "admins_list": "Список назначенных админов:",
        "admins_hint": "Управлять админами можно в Telegram: /addadmin и /deladmin",
        "lang_switched": "Язык консоли и бота по умолчанию: Русский (ru)",
        "yt_proxy_note": "Прокси для YouTube (yt-dlp): {state} (выключите, если без него качает быстрее!)",
        "cleanup_log": "Удалено {n} старых временных файлов ({mb:.1f} МБ)",
        "init_bot": "Инициализация клиента Telegram Bot...",
        "bot_auth": "Бот авторизован: @{uname} (ID: {uid})",
        "ub_connect": "Подключение сессии юзербота (4 ГБ)...",
        "ub_info": "Юзербот: {name} | Telegram Premium: {prem}",
        "prem_yes": "Да (Лимит 4 ГБ) 💎",
        "prem_no": "Нет (2 ГБ)",
        "standalone": "Режим без юзербота. Лимит файлов: 2 ГБ.",
        "ffmpeg_missing": "FFmpeg не обнаружен в PATH!",
        "ready": "Система готова к приёму ссылок и команд...",
        "headless": "Запуск без интерактивного TUI-меню",
        "quickstart_wait": "БЫСТРЫЙ СТАРТ — запуск через 5 сек (нажмите любую клавишу для меню)...",
        "stopped": "Бот корректно остановлен пользователем.",
    },
}


def ct(key: str, _lang: str = "ru", /, **kwargs) -> str:
    """Resolve a localized console/TUI string."""
    lang_map = CONSOLE_STRINGS.get(_lang) or CONSOLE_STRINGS["ru"]
    template = lang_map.get(key) or CONSOLE_STRINGS["en"].get(key) or key
    return template.format(**kwargs) if kwargs else template
