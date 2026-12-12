"""Localized Telegram Reply and Inline keyboards with Premium animated emoji support."""

from typing import Dict, List

from .ai_summary import is_ai_summary_enabled
from .database import db
from .downloader import estimate_size_mb
from .i18n import t
from .premium_emoji import pbtn_inline, pbtn_text
from .utils import is_admin


def get_reply_keyboard(uid: int, ui_lang: str = "ru"):
    """Build bottom reply keyboard with persistent=False so Desktop shows the [::] toggle icon."""
    placeholder = "Отправьте ссылку YouTube..." if ui_lang == "ru" else "Send a YouTube link..."
    if is_admin(uid):
        return [
            [
                pbtn_text(t("btn_admin_panel", ui_lang), resize=True, persistent=False, placeholder=placeholder),
                pbtn_text(t("btn_cache", ui_lang)),
            ],
            [pbtn_text(t("btn_whitelist", ui_lang)), pbtn_text(t("btn_users", ui_lang))],
            [pbtn_text(t("btn_commands", ui_lang)), pbtn_text(t("btn_stats", ui_lang))],
            [pbtn_text(t("btn_lang", ui_lang))],
        ]
    return [
        [
            pbtn_text(t("btn_about", ui_lang), resize=True, persistent=False, placeholder=placeholder),
            pbtn_text(t("btn_help", ui_lang)),
        ],
        [pbtn_text(t("btn_my_stats", ui_lang)), pbtn_text(t("btn_lang", ui_lang))],
    ]


def make_video_keyboard(
    vid: str,
    meta: Dict,
    current_lang: str = "orig",
    is_playlist: bool = False,
    ui_lang: str = "ru",
) -> List[List]:
    tiers = meta.get("tiers", [1080, 720, 480, 360])
    duration = meta.get("duration", 0)
    audio_info = meta.get("audio_info", {})
    buttons = []

    if is_playlist:
        if audio_info.get("needs_yandex_ai"):
            ya_mark = "✅ " if current_lang == "ya" else ""
            orig_mark = "✅ " if current_lang == "orig" else ""
            buttons.append([
                pbtn_inline(f"{ya_mark}{t('btn_ya', ui_lang)}", f"pllang:ya:{vid}".encode(), style="success" if current_lang == "ya" else None),
                pbtn_inline(f"{orig_mark}{t('btn_orig', ui_lang)}", f"pllang:orig:{vid}".encode(), style="success" if current_lang == "orig" else None),
            ])
        elif audio_info.get("has_official_dub"):
            ru_mark = "✅ " if current_lang == "ru" else ""
            en_mark = "✅ " if current_lang == "en" else ""
            buttons.append([
                pbtn_inline(f"{ru_mark}{t('btn_ru_dub', ui_lang)}", f"pllang:ru:{vid}".encode(), style="success" if current_lang == "ru" else None),
                pbtn_inline(f"{en_mark}{t('btn_orig', ui_lang)}", f"pllang:en:{vid}".encode(), style="success" if current_lang == "en" else None),
            ])

        buttons.append([
            pbtn_inline("⚡ 1080p", f"pl:3:1080:{vid}:{current_lang}".encode()),
            pbtn_inline("⚡ 720p", f"pl:3:720:{vid}:{current_lang}".encode()),
        ])
        buttons.append([
            pbtn_inline("⚡ 480p", f"pl:3:480:{vid}:{current_lang}".encode()),
            pbtn_inline("⚡ 360p", f"pl:3:360:{vid}:{current_lang}".encode()),
        ])
        buttons.append([pbtn_inline(t("btn_pl_mp3", ui_lang), f"pl:3:mp3:{vid}:{current_lang}".encode())])
        return buttons

    if audio_info.get("has_official_dub"):
        ru_mark = "✅ " if current_lang == "ru" else ""
        en_mark = "✅ " if current_lang == "en" else ""
        buttons.append([
            pbtn_inline(f"{ru_mark}{t('btn_ru_dub', ui_lang)}", f"lang:ru:{vid}".encode(), style="success" if current_lang == "ru" else None),
            pbtn_inline(f"{en_mark}{t('btn_orig', ui_lang)}", f"lang:en:{vid}".encode(), style="success" if current_lang == "en" else None),
        ])
    elif audio_info.get("needs_yandex_ai"):
        ya_mark = "✅ " if current_lang == "ya" else ""
        orig_mark = "✅ " if current_lang == "orig" else ""
        buttons.append([
            pbtn_inline(f"{ya_mark}{t('btn_ya', ui_lang)}", f"lang:ya:{vid}".encode(), style="success" if current_lang == "ya" else None),
            pbtn_inline(f"{orig_mark}{t('btn_orig', ui_lang)}", f"lang:orig:{vid}".encode(), style="success" if current_lang == "orig" else None),
        ])

    is_clip = bool(meta.get("clip_range"))
    unit_label = "МБ" if ui_lang == "ru" else "MB"

    row = []
    for tier in tiers:
        has_cached = (not is_clip) and bool(db.get_cache(vid, str(tier), lang=current_lang))
        icon = "✂️" if is_clip else ("⚡" if has_cached else "🎬")
        est_mb = estimate_size_mb(duration, tier)
        row.append(
            pbtn_inline(
                f"{icon} {tier}p (~{est_mb} {unit_label})",
                f"dl:{tier}:{vid}:{current_lang}".encode(),
                style="success" if has_cached else None,
            )
        )
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)

    mp3_cached = (not is_clip) and bool(db.get_cache(vid, "mp3", lang=current_lang))
    mp3_icon = "✂️" if is_clip else ("⚡" if mp3_cached else "🎵")
    mp3_mb = max(1, int((192 * max(duration, 1)) / (8 * 1024)))
    buttons.append([
        pbtn_inline(
            t("btn_dl_mp3", ui_lang, mb=mp3_mb).replace("🎵", mp3_icon, 1),
            f"dl:mp3:{vid}:{current_lang}".encode(),
            style="success" if mp3_cached else None,
        )
    ])

    if is_ai_summary_enabled() and not meta.get("other_platform"):
        buttons.append([pbtn_inline(t("btn_ai_summary", ui_lang), f"aisum:{vid}".encode(), style="primary")])

    return buttons
