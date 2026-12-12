"""Tests for cookie directory safety and headless TUI detection."""

import os
import tempfile
import unittest

from src import config
from src.cookies import get_cookie_opts
from src.tui import should_skip_menu


class TestCookiesAndTui(unittest.TestCase):
    def test_cookie_ignores_directory_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            dir_path = os.path.join(tmp, "cookies.txt")
            os.makedirs(dir_path)
            orig_cookie_file = config.COOKIE_FILE
            orig_browser = config.BROWSER_COOKIES
            try:
                config.COOKIE_FILE = dir_path
                config.BROWSER_COOKIES = ""
                opts = get_cookie_opts()
                self.assertNotEqual(opts.get("cookiefile"), dir_path)
            finally:
                config.COOKIE_FILE = orig_cookie_file
                config.BROWSER_COOKIES = orig_browser

    def test_headless_flags(self):
        self.assertTrue(should_skip_menu(["--headless"]))
        self.assertTrue(should_skip_menu(["-H"]))
        self.assertTrue(should_skip_menu(["--no-menu"]))


if __name__ == "__main__":
    unittest.main()
