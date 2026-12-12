"""Smoke tests verifying top-level entrypoints and all package modules import cleanly."""

import importlib
import unittest


class TestImports(unittest.TestCase):
    def test_entrypoint_and_package_imports(self):
        for mod_name in (
            "bot",
            "channel_monitor",
            "src.handlers",
            "src.monitor.handlers",
            "src.ai_summary",
            "src.dubbing",
            "src.maintenance",
            "src.uploader",
        ):
            with self.subTest(module=mod_name):
                mod = importlib.import_module(mod_name)
                self.assertIsNotNone(mod)


if __name__ == "__main__":
    unittest.main()
