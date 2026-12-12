"""Tests for thread-safe SQLite DB, LRU metadata cache, and monitor tables."""

import os
import tempfile
import threading
import unittest

from src.database import DB


class TestDatabase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp.name, "test.db")
        self.db = DB(path=self.db_path, meta_cache_limit=3, meta_ttl_seconds=60)

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def test_user_and_lang_persistence(self):
        self.db.register_user(101, "alice")
        self.assertEqual(self.db.get_user_username(101), "alice")
        self.assertIsNone(self.db.get_user_lang(101))
        self.db.set_user_lang(101, "ru")
        self.assertEqual(self.db.get_user_lang(101), "ru")
        self.assertIsNone(self.db.get_user_sponsorblock(101))
        self.db.set_user_sponsorblock(101, True)
        self.assertTrue(self.db.get_user_sponsorblock(101))

    def test_cache_crud(self):
        self.db.set_cache("vid12345678", "720", "orig", "file_abc", "Test Title")
        hit = self.db.get_cache("vid12345678", "720", "orig")
        self.assertEqual(hit, ("file_abc", "Test Title"))
        self.assertEqual(self.db.del_cache("vid12345678", "720_orig"), 1)
        self.assertIsNone(self.db.get_cache("vid12345678", "720", "orig"))

    def test_video_meta_lru_and_sqlite_fallback(self):
        for i in range(5):
            self.db.set_video_meta(f"v{i}", {"title": f"Video {i}"})
        # v0 evicted from 3-item memory LRU, still recoverable from SQLite
        self.assertEqual(self.db.get_video_meta("v0"), {"title": "Video 0"})

    def test_concurrent_monitor_failures_locked(self):
        def worker(i):
            self.db.monitor_record_failure("vid_race", f"err_{i}")
            self.db.monitor_get_failure_count("vid_race")

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(10)]
        for th in threads:
            th.start()
        for th in threads:
            th.join()

        self.assertEqual(self.db.monitor_get_failure_count("vid_race"), 10)
        self.db.monitor_clear_failure("vid_race")
        self.assertEqual(self.db.monitor_get_failure_count("vid_race"), 0)


if __name__ == "__main__":
    unittest.main()
