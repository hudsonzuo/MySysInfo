import subprocess
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

from mysysinfo.treeindex import TreeIndex

from treebuilder.contract import DraftEdit, GateResult, NodeFinding, ProbeResult, VerifyReport
from treebuilder.draft import DraftOutcome, NeedsHuman
from treebuilder.patch import (
    apply_drafts,
    check_clean_worktree,
    disposal_audit,
    write_draft_report,
)

README = """# 测试叶

路径：X/leaf
定位：测试

## 历史实测（快照，勿作现状）

快照日期：2026-01-01
"""


def _git_repo(tmp: Path) -> Path:
    root = tmp / "repo"
    (root / "tree/X/leaf").mkdir(parents=True)
    (root / "tree/X/leaf/README.md").write_text(README, encoding="utf-8")
    for cmd in (["git", "init", "-q"], ["git", "config", "user.email", "t@t"],
                ["git", "config", "user.name", "t"],
                ["git", "add", "-A"], ["git", "commit", "-qm", "init"]):
        subprocess.run(cmd, cwd=root, check=True, capture_output=True)
    return root


class TestCheckCleanWorktree(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = _git_repo(Path(self.tmp.name))

    def tearDown(self):
        self.tmp.cleanup()

    def test_clean_ok(self):
        ok, reason = check_clean_worktree(self.root)
        self.assertTrue(ok, reason)
        self.assertEqual(reason, "")

    def test_dirty_rejected(self):
        (self.root / "tree/X/leaf/README.md").write_text("改了", encoding="utf-8")
        ok, reason = check_clean_worktree(self.root)
        self.assertFalse(ok)
        self.assertIn("未提交改动", reason)

    def test_git_missing_rejected(self):
        ok, reason = check_clean_worktree(Path(self.tmp.name) / "nope")
        self.assertFalse(ok)

    def test_not_a_repo_rejected(self):
        empty = Path(self.tmp.name) / "empty"
        empty.mkdir()
        ok, _ = check_clean_worktree(empty)
        self.assertFalse(ok)


class TestApplyDrafts(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "repo"
        (self.root / "tree/X/leaf").mkdir(parents=True)
        (self.root / "tree/X/leaf/README.md").write_text(README, encoding="utf-8")
        self.index = TreeIndex(self.root / "tree")

    def tearDown(self):
        self.tmp.cleanup()

    def _draft(self, path, file="README.md", text="# 新\n"):
        return DraftEdit(path=path, file=file, new_text=text, rationale="测试")

    def test_overwrite_existing(self):
        written = apply_drafts([self._draft("X/leaf", text="# 改\n")], self.index)
        self.assertEqual(len(written), 1)
        self.assertEqual((self.root / "tree/X/leaf/README.md").read_text(encoding="utf-8"), "# 改\n")

    def test_new_node_dirs_created(self):
        drafts = [self._draft("X/新叶"), self._draft("X/新叶", file="keys.md", text="intent: x\n")]
        written = apply_drafts(drafts, self.index)
        self.assertEqual(len(written), 2)
        self.assertTrue((self.root / "tree/X/新叶/README.md").is_file())
        self.assertTrue((self.root / "tree/X/新叶/keys.md").is_file())

    def test_path_escape_rejected(self):
        with self.assertRaises(ValueError):
            apply_drafts([self._draft("X/../../evil")], self.index)
        self.assertFalse((Path(self.tmp.name) / "evil").exists())


class TestWriteDraftReport(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_report_contents(self):
        args = SimpleNamespace(path="X/leaf", model="qwen3:14b",
                               stale_days=90, new_node_quota=16)
        probes = [ProbeResult(path="X/leaf", cmd="x", exit=0, status="ok",
                              out_path="/tmp/x", ran_at=datetime(2026, 12, 10))]
        findings = [NodeFinding(path="X/leaf", kind="tool_missing",
                                evidence="TOOL 声明 nope：which 无命中（求助清单）")]
        outcome = DraftOutcome(
            drafts=[DraftEdit(path="X/leaf", file="README.md", new_text="# 新\n",
                              rationale="更新验证日期")],
            reports=[VerifyReport(path="X/leaf", passed=True, gates={
                "W1": GateResult(passed=True), "W2": GateResult(passed=True),
                "W3": GateResult(passed=True)})],
            needs_human=[NeedsHuman(path="X/other", reasons=["打回重试耗尽"])],
        )
        written = [self.dir / "tree/X/leaf/README.md"]
        report = write_draft_report(self.dir / "r.md", outcome=outcome, findings=findings,
                                     probes=probes, skipped=[], written=written,
                                     args=args, new_nodes=["X/新叶"])
        text = report.read_text(encoding="utf-8")
        for needle in ("draft 报告", "更新验证日期", "needs_human", "打回重试耗尽",
                       "求助清单", "TOOL 声明 nope", "建议 commit message", "X/新叶"):
            self.assertIn(needle, text)

    def test_report_without_written(self):
        args = SimpleNamespace(path=None, model="qwen3:14b", stale_days=90, new_node_quota=16)
        outcome = DraftOutcome(needs_human=[NeedsHuman(path="a", reasons=["x"])])
        report = write_draft_report(self.dir / "r2.md", outcome=outcome, findings=[],
                                    probes=[], skipped=[], written=[], args=args)
        text = report.read_text(encoding="utf-8")
        self.assertIn("needs_human", text)
        self.assertNotIn("建议 commit message", text)


class TestDisposalAudit(unittest.TestCase):
    ORIG = "来源：实测 TOOL:cat；FILE:/gone/path；FILE:/etc/passwd\n"
    KEPT = "来源：实测 TOOL:cat；FILE:/gone/path；FILE:/etc/passwd\n验证：2026-12-12\n"
    CLEANED = "来源：实测 TOOL:cat；FILE:/etc/passwd\n验证：2026-12-12\n"

    def _findings(self):
        from treebuilder.compare import header_findings
        return header_findings("X/leaf", self.ORIG)

    def setUp(self):
        self.findings = self._findings()
        self.assertTrue(any("gone/path" in f.evidence for f in self.findings))

    def _draft(self, text):
        return DraftEdit(path="X/leaf", file="README.md", new_text=text, rationale="r")

    def test_undisposed_reported(self):
        rows = disposal_audit([self._draft(self.KEPT)], self.findings)
        self.assertEqual(len(rows), 1)
        self.assertEqual(len(rows[0]["left"]), 1)
        self.assertEqual(rows[0]["resolved"], [])
        self.assertIn("gone/path", rows[0]["left"][0])

    def test_disposed_reported(self):
        rows = disposal_audit([self._draft(self.CLEANED)], self.findings)
        self.assertEqual(rows[0]["left"], [])
        self.assertEqual(len(rows[0]["resolved"]), 1)

    def test_node_without_header_findings_skipped(self):
        rows = disposal_audit([self._draft("任意")], [])
        self.assertEqual(rows, [])

    def test_report_contains_audit_section(self):
        args = SimpleNamespace(path=None, model="qwen3:14b", stale_days=90, new_node_quota=16)
        outcome = DraftOutcome(
            drafts=[self._draft(self.KEPT)],
            reports=[VerifyReport(path="X/leaf", passed=True, gates={
                "W1": GateResult(passed=True), "W2": GateResult(passed=True),
                "W3": GateResult(passed=True)})],
        )
        with tempfile.TemporaryDirectory() as tmp:
            report = write_draft_report(Path(tmp) / "r.md", outcome=outcome,
                                        findings=self.findings, probes=[],
                                        skipped=[], written=[Path(tmp) / "t.md"],
                                        args=args)
            text = report.read_text(encoding="utf-8")
        for needle in ("处置核对", "未处置", "gone/path", "自述未经校验"):
            self.assertIn(needle, text)


if __name__ == "__main__":
    unittest.main()
