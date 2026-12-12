"""Tests for downloader format tier selection and audio track detection."""

import unittest

from src.downloader import (
    _should_retry_without_cookies,
    detect_audio_tracks,
    estimate_size_mb,
    get_available_tiers,
    get_format_tier,
    ytdlp_opts,
)


class TestDownloader(unittest.TestCase):
    def test_ytdlp_speed_and_sponsorblock_opts(self):
        opts = ytdlp_opts(sponsorblock=True)
        self.assertGreaterEqual(opts["concurrent_fragment_downloads"], 4)
        self.assertGreaterEqual(opts["retries"], 15)
        self.assertEqual(opts["throttled_rate"], 100 * 1024)
        self.assertNotIn("sleep_interval_requests", opts)
        self.assertNotIn("http_chunk_size", opts)
        self.assertIn("ejs:github", opts.get("remote_components", []))
        self.assertNotIn("extractor_args", opts)
        keys = [p["key"] for p in opts.get("postprocessors", [])]
        self.assertIn("SponsorBlock", keys)
        self.assertIn("ModifyChapters", keys)

    def test_cookie_fallback_detection(self):
        opts = {"cookiefile": "cookies.txt"}
        self.assertTrue(_should_retry_without_cookies("ERROR: Requested format is not available", opts))
        self.assertTrue(_should_retry_without_cookies("ERROR: No video formats found!", opts))
        self.assertFalse(_should_retry_without_cookies("ERROR: Requested format is not available", {}))
    def test_format_tiers(self):
        self.assertEqual(get_format_tier(1920, 1080), 1080)
        self.assertEqual(get_format_tier(720, 1280), 720)  # Vertical Shorts
        self.assertEqual(get_format_tier(0, 0, "1080p60"), 1080)

    def test_available_tiers_and_size(self):
        info = {"width": 1280, "height": 720, "formats": [{"vcodec": "avc1", "width": 1280, "height": 720}]}
        self.assertEqual(get_available_tiers(info), [720, 480, 360])
        self.assertGreater(estimate_size_mb(120, 720), 0)

    def test_detect_audio_tracks_english_needs_yandex(self):
        info = {
            "title": "I Built a Giant Robot",
            "formats": [{"acodec": "mp4a", "vcodec": "none", "language": "en", "format_note": "English"}],
        }
        res = detect_audio_tracks(info)
        self.assertFalse(res["has_official_dub"])
        self.assertTrue(res["needs_yandex_ai"])

    def test_detect_audio_tracks_official_dub(self):
        info = {
            "title": "World's Largest Explosion",
            "formats": [
                {"acodec": "mp4a", "vcodec": "none", "language": "en", "format_note": "English original"},
                {"acodec": "mp4a", "vcodec": "none", "language": "ru", "format_note": "Russian dubbed"},
            ],
        }
        res = detect_audio_tracks(info)
        self.assertTrue(res["has_official_dub"])
        self.assertFalse(res["needs_yandex_ai"])


if __name__ == "__main__":
    unittest.main()
