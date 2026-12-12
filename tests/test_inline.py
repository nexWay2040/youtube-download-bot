"""Tests for case-insensitive cache search, YouTube inline search, and inline article builder."""

import asyncio
import os
import tempfile
import unittest
from unittest.mock import patch

from telethon import types
from telethon.client.buttons import ButtonMethods
from telethon.tl.custom import InlineBuilder

from src import downloader
from src.database import DB
from src.handlers.inline import build_inline_results


class _StubClient:
    build_reply_markup = staticmethod(ButtonMethods.build_reply_markup)

    async def _parse_message_text(self, text, parse_mode):
        return text, []


class TestInline(unittest.TestCase):
    def setUp(self):
        downloader._INLINE_SEARCH_CACHE.clear()
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp.name, "inline_test.db")
        self.db = DB(path=self.db_path, meta_cache_limit=10, meta_ttl_seconds=60)

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()
        downloader._INLINE_SEARCH_CACHE.clear()

    def test_search_cache_cyrillic_case_insensitive(self):
        self.db.set_cache("jI-OaMGgHbY", "1080", "orig", "fid_1", "СМЕШНЫЕ МОМЕНТЫ С КУПЛИНОВЫМ #4")
        self.db.set_cache("dQw4w9WgXcQ", "720", "ru", "fid_2", "Never Gonna Give You Up")

        hits = self.db.search_cache("куплинов", limit=10)
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0][0], "jI-OaMGgHbY")

        hits_en = self.db.search_cache("never gonna", limit=10)
        self.assertEqual(len(hits_en), 1)
        self.assertEqual(hits_en[0][0], "dQw4w9WgXcQ")

    def test_search_youtube_inline_normalization_and_ttl_cache(self):
        calls = [0]

        class _FakeYDL:
            def __init__(self, opts):
                self.opts = opts

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def extract_info(self, target, download=False):
                calls[0] += 1
                return {
                    "entries": [
                        {
                            "id": "WcLCnIqUygE",
                            "title": "GTA 6 Gameplay",
                            "channel": "Kuplinov",
                            "duration": 125.0,
                        },
                        {"id": "bad", "title": "Skip short ID"},
                        {"id": "WcLCnIqUygE", "title": "Duplicate should be skipped"},
                    ]
                }

        with patch("yt_dlp.YoutubeDL", _FakeYDL):
            res1 = downloader.search_youtube_inline("gta 6", limit=5)
            res2 = downloader.search_youtube_inline("GTA 6", limit=5)

        self.assertEqual(calls[0], 1)  # Second call hits TTL cache
        self.assertEqual(len(res1), 1)
        self.assertEqual(res1[0]["id"], "WcLCnIqUygE")
        self.assertEqual(res1[0]["duration"], 125)
        self.assertEqual(res1[0]["thumb"], "https://i.ytimg.com/vi/WcLCnIqUygE/hqdefault.jpg")
        self.assertEqual(res2, res1)

    def test_build_inline_results_produces_valid_articles_with_deeplink(self):
        builder = InlineBuilder(_StubClient())
        items = [
            {
                "id": "WcLCnIqUygE",
                "title": "GTA 6 Gameplay",
                "channel": "Kuplinov",
                "duration": 125,
                "thumb": "https://i.ytimg.com/vi/WcLCnIqUygE/hqdefault.jpg",
                "cached_q": "1080_orig",
            },
            {
                "id": "dQw4w9WgXcQ",
                "title": "Clip Two",
                "channel": "Artist",
                "duration": 212,
                "thumb": "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg",
            },
        ]
        results = asyncio.run(build_inline_results(builder, items, ui_lang="ru", bot_username="@TestBot"))
        self.assertEqual(len(results), 2)
        for r in results:
            self.assertIsInstance(r, types.InputBotInlineResult)
            self.assertEqual(r.type, "article")
            self.assertIsInstance(r.thumb, types.InputWebDocument)
            self.assertLessEqual(len(r.id), 64)
            btn = r.send_message.reply_markup.rows[0].buttons[0]
            self.assertIn("https://t.me/TestBot?start=dl_", btn.url)
        self.assertNotEqual(results[0].id, results[1].id)
        self.assertIn("⚡ В кэше (1080_orig)", results[0].description)


if __name__ == "__main__":
    unittest.main()
