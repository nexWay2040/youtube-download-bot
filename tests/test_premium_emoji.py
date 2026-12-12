"""Tests for Telegram Premium custom emoji UTF-16 entity mapping, styled buttons, and toggleable keyboard."""

import unittest

from telethon import types
from telethon.client.buttons import ButtonMethods

from src.keyboards import get_reply_keyboard
from src.premium_emoji import (
    THEME_MARKER_KEY,
    emojify_text_and_entities,
    get_emoji_id,
    pbtn_inline,
    pbtn_text,
    set_premium_emoji_state,
)


class TestPremiumEmoji(unittest.TestCase):
    def tearDown(self):
        set_premium_emoji_state(False, {})

    def test_utf16_offsets_and_code_block_skip(self):
        text = "🎬 Video ⚡ fast `🎬`"
        code_start = len("🎬 Video ⚡ fast ".encode("utf-16-le")) // 2
        existing = [types.MessageEntityCode(offset=code_start, length=4)]
        emap = {"🎬": 111111, "⚡": 222222}

        out_text, ents = emojify_text_and_entities(text, existing, emoji_map=emap)
        self.assertEqual(out_text, text)
        custom = [e for e in ents if isinstance(e, types.MessageEntityCustomEmoji)]
        self.assertEqual(len(custom), 2)
        self.assertEqual((custom[0].offset, custom[0].length, custom[0].document_id), (0, 2, 111111))
        # "🎬 Video " = 2 + 7 = 9 UTF-16 units; ⚡ is BMP (length 1)
        self.assertEqual((custom[1].offset, custom[1].length, custom[1].document_id), (9, 1, 222222))

    def test_theme_marker_and_flags_filtered(self):
        set_premium_emoji_state(True, {THEME_MARKER_KEY: 2, "🇬🇧": 12345, "🇷🇺": 67890, "🎬": 55555})
        self.assertIsNone(get_emoji_id(THEME_MARKER_KEY))
        self.assertIsNone(get_emoji_id("🇬🇧"))
        self.assertIsNone(get_emoji_id("🇷🇺"))
        self.assertEqual(get_emoji_id("🎬"), 55555)

        text = "🇬🇧 Original 🎬"
        _, ents = emojify_text_and_entities(text, emoji_map={THEME_MARKER_KEY: 2, "🇬🇧": 12345, "🎬": 55555})
        custom = [e for e in ents if isinstance(e, types.MessageEntityCustomEmoji)]
        self.assertEqual(len(custom), 1)
        self.assertEqual(custom[0].document_id, 55555)

    def test_keycap_and_variation_selector_matching(self):
        # Digit keycaps stay native (excluded from custom emojis) while dash & FE0F icons match
        raw = {
            "1\u20e3": 1001, "2\u20e3": 1002, "3\u20e3": 1003, "4\u20e3": 1004,
            "➖": 3001, "✂": 2001, "⚙": 2002, "⚠": 2003, "ℹ": 2004, "🗑": 2005,
        }
        set_premium_emoji_state(True, raw)
        self.assertIsNone(get_emoji_id("1️⃣"))
        self.assertIsNone(get_emoji_id("2️⃣"))
        self.assertIsNone(get_emoji_id("3️⃣"))
        self.assertIsNone(get_emoji_id("4️⃣"))
        self.assertIsNone(get_emoji_id("1\u20e3"))
        self.assertEqual(get_emoji_id("➖"), 3001)
        self.assertEqual(get_emoji_id("✂️"), 2001)
        self.assertEqual(get_emoji_id("⚙️"), 2002)

        text = "1️⃣ First ➖ Step ✂️ Cut ⚙️ Set"
        _, ents = emojify_text_and_entities(text, emoji_map=raw)
        custom = sorted(
            [e for e in ents if isinstance(e, types.MessageEntityCustomEmoji)],
            key=lambda x: x.offset,
        )
        self.assertEqual(len(custom), 3)
        # Ensure UTF-16 length includes the trailing FE0F variation selector, and 1️⃣ stays native!
        self.assertEqual((custom[0].offset, custom[0].length, custom[0].document_id), (10, 1, 3001))
        self.assertEqual((custom[1].offset, custom[1].length, custom[1].document_id), (17, 2, 2001))
        self.assertEqual((custom[2].offset, custom[2].length, custom[2].document_id), (24, 2, 2002))

        b_cut = pbtn_inline("✂️ Cut", b"cut")
        b_set = pbtn_inline("⚙️ Settings", b"set")
        self.assertEqual(b_cut.text, "Cut")
        self.assertEqual(b_cut.style.icon, 2001)
        self.assertEqual(b_set.text, "Settings")
        self.assertEqual(b_set.style.icon, 2002)

    def test_pbtn_inline_and_text_with_premium_icons(self):
        set_premium_emoji_state(True, {"🎬": 999888, "👑": 777666})
        b_in = pbtn_inline("🎬 1080p", b"dl:1080:abc:orig", style="success")
        self.assertEqual(b_in.text, "1080p")
        self.assertEqual(b_in.style.icon, 999888)
        self.assertTrue(b_in.style.bg_success)

        b_txt = pbtn_text("👑 Админ-панель", resize=True, persistent=False)
        self.assertEqual(b_txt.button.text, "Админ-панель")
        self.assertEqual(b_txt.button.style.icon, 777666)

    def test_reply_keyboard_allows_hiding_with_toggle_icon(self):
        kb = get_reply_keyboard(123, "ru")
        rm = ButtonMethods.build_reply_markup(kb)
        self.assertTrue(rm.resize)
        self.assertFalse(rm.persistent)


if __name__ == "__main__":
    unittest.main()
