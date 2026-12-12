"""Tests for URL extraction, timecode parsing, and formatting utilities."""

import unittest

from src.utils import extract_url, format_seconds, hashtag, parse_time_range, progress_bar


class TestUtils(unittest.TestCase):
    def test_extract_youtube_variants(self):
        self.assertEqual(extract_url("check https://www.youtube.com/watch?v=dQw4w9WgXcQ"), "https://www.youtube.com/watch?v=dQw4w9WgXcQ")
        self.assertEqual(extract_url("https://m.youtube.com/watch?app=desktop&v=abc12345678"), "https://m.youtube.com/watch?app=desktop&v=abc12345678")
        self.assertEqual(extract_url("https://music.youtube.com/watch?v=xyz98765432"), "https://music.youtube.com/watch?v=xyz98765432")
        self.assertEqual(extract_url("https://youtu.be/dQw4w9WgXcQ?si=123"), "https://youtu.be/dQw4w9WgXcQ?si=123")
        self.assertEqual(extract_url("https://youtube.com/shorts/abcdefghijk"), "https://youtube.com/shorts/abcdefghijk")
        self.assertEqual(extract_url("https://www.youtube.com/live/abcdefghijk?feature=share"), "https://www.youtube.com/live/abcdefghijk?feature=share")
        self.assertEqual(extract_url("https://www.youtube.com/playlist?list=PL12345"), "https://www.youtube.com/playlist?list=PL12345")

    def test_extract_other_platforms_toggle(self):
        tiktok = "https://www.tiktok.com/@user/video/123456"
        self.assertIsNone(extract_url(tiktok, allow_other_platforms=False))
        self.assertEqual(extract_url(tiktok, allow_other_platforms=True), tiktok)

    def test_parse_time_range(self):
        self.assertEqual(parse_time_range("https://youtu.be/abc12345678 01:20-02:45"), (80, 165))
        self.assertEqual(parse_time_range("1:02:03 - 1:05:00"), (3723, 3900))
        self.assertIsNone(parse_time_range("05:00-02:00"))
        self.assertIsNone(parse_time_range("https://youtu.be/abc12345678"))

    def test_format_seconds_and_hashtag(self):
        self.assertEqual(format_seconds(80), "01:20")
        self.assertEqual(format_seconds(3723), "01:02:03")
        self.assertEqual(hashtag("MrBeast Gaming!"), "#mrbeast_gaming")
        self.assertEqual(len(progress_bar(50, length=10)), 10)


if __name__ == "__main__":
    unittest.main()
