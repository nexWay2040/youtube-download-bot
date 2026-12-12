"""Tests for channel monitor game & genre hashtag extraction, caption builder, and link dedup."""

import unittest
from types import SimpleNamespace

from telethon import types

from src.monitor.service import extract_youtube_ids_from_message
from src.monitor.tagging import (
    build_video_caption,
    detect_video_tags,
    extract_game_from_title_patterns,
)


class TestMonitorTagging(unittest.TestCase):
    def test_kuplinov_arrow_pattern(self):
        title = "СТРАШНАЯ НОЧЬ ► [Хоррор] Tenebris Somnia #1"
        self.assertEqual(extract_game_from_title_patterns(title), "#TenebrisSomnia")

    def test_parentheses_game_extraction(self):
        title = "Спасаем город ( Poppy Playtime ) финал"
        self.assertEqual(extract_game_from_title_patterns(title), "#PoppyPlaytime")

    def test_ignore_non_game_parentheses(self):
        title = "Жесткий пранк ( 18+ )"
        self.assertIsNone(extract_game_from_title_patterns(title))

    def test_detect_video_tags_genres(self):
        tags = detect_video_tags({"description": ""}, "Обзор новой игры Minecraft (100 дней)")
        self.assertIn("🔍 #Обзор", tags)
        self.assertIn("🎮 #Minecraft", tags)

    def test_gta6_vs_gta5_and_new_2025_2026_games(self):
        cases = [
            ("GTA 6 Первый геймплей и разбор трейлера", "#GTA6"),
            ("ГТА 6 на русском!", "#GTA6"),
            ("Grand Theft Auto V Онлайн будни", "#GTA5"),
            ("Clair Obscur: Expedition 33 — Лучшая игра года?", "#Expedition33"),
            ("СТРАШНЫЙ КООП ► R.E.P.O. #1", "#REPO"),
            ("Спустя 7 лет! Hollow Knight: Silksong", "#Silksong"),
            ("Kingdom Come: Deliverance II — Полное прохождение", "#KingdomCome2"),
            ("Resident Evil Requiem (Обитель зла 9) финал", "#ResidentEvilRequiem"),
            ("Subnautica 2 — Первое погружение", "#Subnautica2"),
            ("MiSide — Все концовки", "#MiSide"),
        ]
        for title, expected_tag in cases:
            tags = detect_video_tags({"description": ""}, title)
            self.assertIn(f"🎮 {expected_tag}", tags, msg=f"Failed for title: {title!r} -> {tags}")

    def test_build_video_caption_format_and_truncation(self):
        long_title = "Very Long Video Title " * 70
        cap = build_video_caption(
            title=long_title,
            uploader="Kuplinov Play",
            video_id="dQw4w9WgXcQ",
            tags_list=["👻 #Хоррор", "🎮 #GTA6"],
            translated_title="Очень длинный перевод названия " * 25,
            caption_suffix=" [🤖 Yandex AI]",
            is_youtube=True,
            max_length=1024,
        )
        self.assertLessEqual(len(cap), 1024)
        self.assertIn("👻 #Хоррор 🎮 #GTA6", cap)
        self.assertIn("👤 #kuplinov_play", cap)
        self.assertIn("🔗 youtu.be/dQw4w9WgXcQ", cap)

    def test_extract_youtube_ids_from_message_text_and_entities(self):
        msg = SimpleNamespace(
            raw_text="Смотрите https://youtu.be/GJxBJ7sOaYM и ещё ролик",
            text=None,
            message=None,
            entities=[
                types.MessageEntityTextUrl(offset=0, length=5, url="https://www.youtube.com/watch?v=hKRzhQI-1Ho&t=10s"),
                types.MessageEntityTextUrl(offset=10, length=4, url="https://youtube.com/shorts/abcdefghijk"),
            ],
        )
        ids = extract_youtube_ids_from_message(msg)
        self.assertEqual(ids, {"GJxBJ7sOaYM", "hKRzhQI-1Ho", "abcdefghijk"})


if __name__ == "__main__":
    unittest.main()
