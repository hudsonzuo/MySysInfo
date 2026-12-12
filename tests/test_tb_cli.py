import io
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from treebuilder.cli import (
    DEFAULT_MODEL,
    DEFAULT_NEW_NODE_QUOTA,
    DEFAULT_STALE_DAYS,
    main,
    parse_args,
)


class TestParseArgs(unittest.TestCase):
    def test_check_defaults(self):
        a = parse_args(["check"])
        self.assertEqual(a.mode, "check")
        self.assertIsNone(a.path)
        self.assertEqual(a.stale_days, DEFAULT_STALE_DAYS)
        self.assertEqual(a.new_node_quota, DEFAULT_NEW_NODE_QUOTA)
        self.assertEqual(a.model, DEFAULT_MODEL)

    def test_draft_with_path(self):
        a = parse_args(["draft", "pkg-软件信息/已装清单"])
        self.assertEqual((a.mode, a.path), ("draft", "pkg-软件信息/已装清单"))

    def test_rebuild(self):
        a = parse_args(["rebuild"])
        self.assertEqual(a.mode, "rebuild")

    def test_option_overrides(self):
        a = parse_args(["draft", "--stale-days", "30",
                        "--new-node-quota", "4", "--model", "qwen3:8b"])
        self.assertEqual((a.stale_days, a.new_node_quota, a.model), (30, 4, "qwen3:8b"))

    def test_bad_mode_rejected(self):
        with self.assertRaises(SystemExit):
            parse_args(["serve"])

    def test_negative_quota_rejected(self):
        with self.assertRaises(SystemExit):
            parse_args(["draft", "--new-node-quota", "-1"])


class TestMainStub(unittest.TestCase):
    def test_all_modes_wired(self):
        for mode in ("check", "draft", "rebuild"):
            self.assertIn(f"run_{mode}", main.__globals__)


class TestRunRebuild(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        import treebuilder.cli as cli
        self.cli = cli
        self._orig_reports = cli.REPORTS_ROOT
        cli.REPORTS_ROOT = Path(self.tmp.name)

    def tearDown(self):
        self.cli.REPORTS_ROOT = self._orig_reports
        self.tmp.cleanup()

    def test_rebuild_refuses_dirty(self):
        with patch("treebuilder.patch.check_clean_worktree", return_value=(False, "脏")):
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = self.cli.run_rebuild(self.cli.parse_args(["rebuild"]))
        self.assertEqual(rc, 2)
        self.assertIn("拒绝启动", buf.getvalue())

    def test_check_compare_receives_path_filter(self):
        captured = {}

        def fake_compare(index, probes, *, stale_days=90, today=None, path_filter=None):
            captured["path_filter"] = path_filter
            return []

        with patch.object(self.cli, "REPORTS_ROOT", Path(self.tmp.name)), \
             patch("treebuilder.collect.collect", return_value=([], [])), \
             patch("treebuilder.compare.compare", side_effect=fake_compare):
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = self.cli.run_check(self.cli.parse_args(["check", "pkg-软件信息"]))
        self.assertEqual(rc, 0)
        self.assertEqual(captured["path_filter"], "pkg-软件信息")


class TestNormFilter(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name) / "tree"
        (root / "X/leaf").mkdir(parents=True)
        (root / "X/leaf/README.md").write_text("# t\n", encoding="utf-8")
        from mysysinfo.treeindex import TreeIndex
        self.index = TreeIndex(root)

    def tearDown(self):
        self.tmp.cleanup()

    def _norm(self, raw):
        buf = io.StringIO()
        with redirect_stdout(buf):
            out = self.cli_mod._norm_filter(self.index, raw)
        return out, buf.getvalue()

    @property
    def cli_mod(self):
        import treebuilder.cli as cli
        return cli

    def test_strips_tree_prefix(self):
        out, _ = self._norm("tree/X/leaf")
        self.assertEqual(out, "X/leaf")

    def test_strips_leading_slash(self):
        out, _ = self._norm("/X/leaf")
        self.assertEqual(out, "X/leaf")

    def test_plain_path_untouched(self):
        out, _ = self._norm("X")
        self.assertEqual(out, "X")

    def test_no_match_warns(self):
        out, msg = self._norm("不存在/节点")
        self.assertEqual(out, "不存在/节点")
        self.assertIn("未命中任何叶子", msg)

    def test_none_passthrough(self):
        self.assertIsNone(self.cli_mod._norm_filter(self.index, None))


class TestRunCheck(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        import treebuilder.cli as cli
        self.cli = cli
        self._orig_reports = cli.REPORTS_ROOT
        cli.REPORTS_ROOT = Path(self.tmp.name)

    def tearDown(self):
        self.cli.REPORTS_ROOT = self._orig_reports
        self.tmp.cleanup()

    def _fake_probes(self):
        from treebuilder.contract import ProbeResult
        return [ProbeResult(path="a/b", cmd="x", exit=0, status="ok",
                            out_path="/tmp/x.out", ran_at=datetime(2026, 12, 10))]

    def test_check_reports_and_exit_codes(self):
        from treebuilder.contract import NodeFinding
        findings = [NodeFinding(path="a/b", kind="cmd_failed", evidence="exit=1：x")]
        with patch.object(self.cli, "REPORTS_ROOT", Path(self.tmp.name)), \
             patch("treebuilder.collect.collect", return_value=(self._fake_probes(), [])), \
             patch("treebuilder.compare.compare", return_value=findings):
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = self.cli.run_check(self.cli.parse_args(["check"]))
        self.assertEqual(rc, 1)
        self.assertIn("cmd_failed", buf.getvalue())
        report = Path(self.tmp.name) / f"{datetime.now().strftime('%Y%m%d-%H%M%S')}-check.md"
        self.assertTrue(report.is_file())
        self.assertIn("exit=1：x", report.read_text(encoding="utf-8"))

    def test_check_zero_findings_exit_0(self):
        with patch.object(self.cli, "REPORTS_ROOT", Path(self.tmp.name)), \
             patch("treebuilder.collect.collect", return_value=(self._fake_probes(), [])), \
             patch("treebuilder.compare.compare", return_value=[]):
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = self.cli.run_check(self.cli.parse_args(["check"]))
        self.assertEqual(rc, 0)


class TestRunDraft(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        import treebuilder.cli as cli
        self.cli = cli
        self._orig_reports = cli.REPORTS_ROOT
        cli.REPORTS_ROOT = Path(self.tmp.name)

    def tearDown(self):
        self.cli.REPORTS_ROOT = self._orig_reports
        self.tmp.cleanup()

    def _mk_outcome(self, with_draft=True):
        from treebuilder.contract import DraftEdit, GateResult, ProbeResult, VerifyReport
        from treebuilder.draft import DraftOutcome
        drafts = [DraftEdit(path="a/b", file="README.md", new_text="# x\n", rationale="r")] \
            if with_draft else []
        reports = [VerifyReport(path="a/b", passed=True, gates={
            "W1": GateResult(passed=True), "W2": GateResult(passed=True),
            "W3": GateResult(passed=True)})] if with_draft else []
        return DraftOutcome(drafts=drafts, reports=reports)

    def _probe(self, path):
        from treebuilder.contract import ProbeResult
        return ProbeResult(path=path, cmd="x", exit=0, status="ok",
                           out_path="/tmp/x.out", ran_at=datetime(2026, 12, 10))

    def test_dirty_worktree_refused(self):
        with patch("treebuilder.patch.check_clean_worktree", return_value=(False, "脏")):
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = self.cli.run_draft(self.cli.parse_args(["draft"]))
        self.assertEqual(rc, 2)
        self.assertIn("拒绝启动", buf.getvalue())

    def test_draft_error_prints_help_request(self):
        from treebuilder.draft import DraftError
        with patch("treebuilder.patch.check_clean_worktree", return_value=(True, "")), \
             patch("treebuilder.collect.collect", return_value=([], [])), \
             patch("treebuilder.compare.compare", return_value=[]), \
             patch("treebuilder.draft.draft_all", side_effect=DraftError("模型缺失")):
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = self.cli.run_draft(self.cli.parse_args(["draft"]))
        self.assertEqual(rc, 2)
        self.assertIn("【求助】", buf.getvalue())

    def test_happy_path_writes_and_reports(self):
        import shutil as _sh
        from mysysinfo.treeindex import TreeIndex
        index_root = Path(self.tmp.name) / "tree"
        _sh.copytree(Path(__file__).resolve().parent.parent / "tree", index_root)
        index = TreeIndex(index_root)
        node = sorted(index.leaves)[0]
        probe = self._probe(node)
        outcome = self._mk_outcome()
        outcome.drafts[0] = outcome.drafts[0].model_copy(update={"path": node})
        outcome.reports[0] = outcome.reports[0].model_copy(update={"path": node})

        with patch("treebuilder.patch.check_clean_worktree", return_value=(True, "")), \
             patch("mysysinfo.treeindex.TreeIndex", return_value=index), \
             patch("treebuilder.collect.collect", return_value=([probe], [])), \
             patch("treebuilder.compare.compare", return_value=[]), \
             patch("treebuilder.draft.draft_all", return_value=outcome):
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = self.cli.run_draft(self.cli.parse_args(["draft", node]))
        self.assertEqual(rc, 0)
        self.assertTrue((index_root / node / "README.md").read_text(encoding="utf-8") == "# x\n")
        report = Path(self.tmp.name) / f"{datetime.now().strftime('%Y%m%d-%H%M%S')}-draft.md"
        self.assertTrue(report.is_file())
        text = report.read_text(encoding="utf-8")
        self.assertIn("已写入工作区", text)
        self.assertIn("建议 commit message", text)


if __name__ == "__main__":
    unittest.main()
