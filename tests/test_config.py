import unittest
from unittest import mock

from mysysinfo import config


class TestConfig(unittest.TestCase):
    def test_data_dir_under_home(self):
        self.assertTrue(str(config.DATA_DIR).endswith(".local/share/mysysinfo"))
        self.assertEqual(config.SESSIONS_DIR.parent, config.DATA_DIR)

    def test_blacklist_covers_write_bins(self):
        for b in ("rm", "mv", "cp", "tee", "chmod", "kill", "reboot", "sudo", "emerge", "pip", "mount", "dd"):
            self.assertIn(b, config.DENY_BINS, b)

    def test_blacklist_prefix_family(self):
        self.assertIn("mkfs.", config.DENY_BIN_PREFIXES)

    def test_deny_tokens_cover_redirect_and_substitution(self):
        self.assertIn("\n", config.DENY_TOKENS)
        for t in (">", "`", "$(", "&"):
            self.assertNotIn(t, config.DENY_TOKENS, t)

    def test_tree_root_exists(self):
        self.assertTrue(config.TREE_ROOT.is_dir())

    def test_limits(self):
        self.assertEqual(config.MAX_TREE_DEPTH, 8)
        self.assertEqual(config.MAX_COMMANDS_PER_TURN, 5)
        self.assertEqual(config.DEFAULT_TTL_DAYS, 30)

    def test_debug_on_matches_function_name(self):
        with mock.patch.object(config, "DEBUG", "run"):
            self.assertTrue(config.debug_on("run"))
            self.assertFalse(config.debug_on("_recall"))
        with mock.patch.object(config, "DEBUG", "_recall"):
            self.assertFalse(config.debug_on("run"))
            self.assertTrue(config.debug_on("_recall"))

    def test_debug_off_when_unset_or_mismatch(self):
        for val in ("", "1", "true"):
            with mock.patch.object(config, "DEBUG", val):
                self.assertFalse(config.debug_on("run"))
                self.assertFalse(config.debug_on("_recall"))


if __name__ == "__main__":
    unittest.main()


class TestDebugOnMultiValue(unittest.TestCase):
    def _with_debug(self, val, fn):
        import mysysinfo.config as cfg
        old = cfg.DEBUG
        cfg.DEBUG = val
        try:
            fn()
        finally:
            cfg.DEBUG = old

    def test_single_and_multi(self):
        import mysysinfo.config as cfg
        cases = [
            ("plan", "plan", True), ("plan", "timing", False),
            ("plan,timing", "plan", True), ("plan,timing", "timing", True),
            ("plan,timing", "run", False),
            (" plan , timing ", "timing", True),
            ("", "plan", False),
        ]
        for val, name, want in cases:
            def fn(v=val, n=name, w=want):
                self.assertEqual(cfg.debug_on(n), w, f"{v!r}→{n}")
            self._with_debug(val, fn)
