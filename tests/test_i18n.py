"""Tests for EN/RU localization key parity and safe kwarg interpolation."""

import unittest

from src.i18n import CONSOLE_STRINGS, STRINGS, ct, detect_lang, t


class TestI18n(unittest.TestCase):
    def test_en_ru_key_parity(self):
        self.assertEqual(set(STRINGS["en"].keys()), set(STRINGS["ru"].keys()))
        self.assertEqual(set(CONSOLE_STRINGS["en"].keys()), set(CONSOLE_STRINGS["ru"].keys()))
        self.assertIn("ЗАПУСТИТЬ БОТА", ct("m_start", "ru"))
        self.assertIn("START BOT", ct("m_start", "en"))

    def test_detect_lang(self):
        self.assertEqual(detect_lang("ru-RU"), "ru")
        self.assertEqual(detect_lang("uk"), "ru")
        self.assertEqual(detect_lang("en-US"), "en")
        self.assertEqual(detect_lang("de", default="ru"), "ru")

    def test_interpolation_with_lang_kwarg_does_not_collide(self):
        for ui_lang in ("en", "ru"):
            msg1 = t("preparing", ui_lang, q="1080p 🎬", lang="🤖 Яндекс AI")
            self.assertIn("1080p", msg1)
            self.assertIn("Яндекс AI", msg1)

            msg2 = t(
                "downloading_progress",
                ui_lang,
                q="1080p 🎬",
                lang="🤖 Яндекс AI",
                bar="████░░░░",
                pct=50.0,
                dl_mb=100.0,
                tot_mb=200.0,
                speed=5.2,
                eta=19,
            )
            self.assertIn("50.0%", msg2)

            msg3 = t("downloading_progress_unknown", ui_lang, q="720p", lang="Orig", dl_mb=24.5, speed=3.1)
            self.assertIn("24.5", msg3)

            msg4 = t(
                "uploading_progress",
                ui_lang,
                contour="💎 Premium 4GB",
                lang="🤖 Яндекс AI",
                bar="████░░░░",
                pct=40.0,
                speed=10.5,
                eta="0:01:00",
            )
            self.assertIn("40.0%", msg4)


if __name__ == "__main__":
    unittest.main()
