import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path

from mysysinfo.treeindex import TreeIndex

from treebuilder.compare import (
    _declared_paths,
    _declared_tools,
    _expand_braces,
    _path_exists,
    _snapshot_date,
    _snapshot_numbers,
    analyze_leaf,
    compare,
)
from treebuilder.contract import NodeFinding, ProbeResult

README = """# 测试叶

路径：X/测试

来源：实测 TOOL:id, zzz_nosuchbin_qq；DIR:/nonexistent_dir_xyz；FILE:/etc/passwd
验证：2026-01-01

## 历史实测（快照，勿作现状）

快照日期：2026-01-01
再验证命令：cat /etc/passwd

| 项 | 值 |
|---|---|
| 已装包 | 1587 |
| 桌面项 | 214 个 |

## 正文

```
cat /etc/passwd
```
"""


def _probe(path, cmd, out_text, exit_v=0, status="ok", tmp=Path("/tmp")):
    out = tmp / (cmd.replace(" ", "_").replace("/", "_")[:40] + ".out")
    out.write_text(out_text, encoding="utf-8")
    return ProbeResult(path=path, cmd=cmd, exit=exit_v, status=status,
                       out_path=str(out), ran_at=datetime(2026, 12, 10, 9, 0, 0))


class TestParsers(unittest.TestCase):
    def test_expand_braces(self):
        self.assertEqual(_expand_braces("/a/{x,y}.wants/"), ["/a/x.wants/", "/a/y.wants/"])
        self.assertEqual(_expand_braces("/plain"), ["/plain"])

    def test_declared_tools(self):
        tools = _declared_tools(README)
        self.assertEqual(tools, ["id", "zzz_nosuchbin_qq"])

    def test_declared_tools_with_args(self):
        readme = "来源：实测 TOOL:dracut --version, lsmod\n"
        self.assertEqual(_declared_tools(readme), ["dracut", "lsmod"])

    def test_declared_paths(self):
        paths = _declared_paths(README)
        self.assertEqual(paths, ["/nonexistent_dir_xyz", "/etc/passwd"])

    def test_declared_paths_brace_and_tilde(self):
        readme = "来源：实测 DIR:/usr/lib/systemd/system/{sysinit,timers}.target.wants/；DIR:~/.config/autostart\n"
        paths = _declared_paths(readme)
        self.assertIn("/usr/lib/systemd/system/sysinit.target.wants", paths)
        self.assertIn("/usr/lib/systemd/system/timers.target.wants", paths)
        self.assertIn("~/.config/autostart", paths)

    def test_path_exists_wildcard(self):
        self.assertTrue(_path_exists("/sys/class/ata_*"))
        self.assertFalse(_path_exists("/sys/class/zz_nothing_*"))

    def test_snapshot_numbers_dedup_and_year(self):
        readme = ("## 历史实测（快照）\n| a | 1587 |\n| b | 1587 |\n"
                  "| c | 2026-10-24 实测 |\n| d | 999 |\n")
        self.assertEqual(_snapshot_numbers(readme), ["1587", "999"])

    def test_snapshot_numbers_skip_ip_and_version_fragments(self):
        readme = ("## 历史实测（快照）\n| IP | 192.168.1.4 |\n| 内核 | 6.18.38-gentoo |\n"
                  "| 端口 | 443 |\n| 计数 | 1587 |\n")
        self.assertEqual(sorted(_snapshot_numbers(readme)), ["1587", "443"])
        readme = ("## 历史实测（快照）\n| a | 1587 |\n| b | 1587 |\n"
                  "| c | 2026-10-24 实测 |\n| d | 999 |\n")
        self.assertEqual(_snapshot_numbers(readme), ["1587", "999"])

    def test_snapshot_numbers_dedup_real(self):
        self.assertEqual(sorted(_snapshot_numbers(README)), ["1587", "214"])

    def test_tool_builtin_not_missing(self):
        readme = "来源：实测 TOOL:umask, cd, ls\n"
        findings = analyze_leaf("X/测试", readme, [], stale_days=90, today=date(2026, 12, 10))
        self.assertNotIn("tool_missing", [f.kind for f in findings])

    def test_snapshot_date(self):
        self.assertEqual(_snapshot_date(README), date(2026, 1, 1))

    def test_snapshot_date_max(self):
        readme = "快照日期：2026-01-01\n\n## 历史\n快照日期：2026-06-01\n"
        self.assertEqual(_snapshot_date(readme), date(2026, 6, 1))


class TestAnalyzeLeaf(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        import os as _os
        hidden = self.dir / "hidden"
        if hidden.is_dir():
            _os.chmod(hidden, 0o755)
        self.tmp.cleanup()

    def test_path_permission_blind_not_gone(self):
        import os as _os
        hidden = self.dir / "hidden"
        hidden.mkdir()
        target = hidden / "f"
        target.write_text("x", encoding="utf-8")
        _os.chmod(hidden, 0)
        try:
            self.assertTrue(_path_exists(str(target)))
        finally:
            _os.chmod(hidden, 0o755)

    def _kinds(self, findings):
        return [f.kind for f in findings]

    def test_full_five_kinds(self):
        probes = [
            _probe("X/测试", "cat /etc/passwd", "root:x:0:0:total 214\n", 0, "ok", self.dir),
            _probe("X/测试", "false_cmd", "boom", 2, "ok", self.dir),
        ]
        findings = analyze_leaf("X/测试", README, probes,
                                stale_days=90, today=date(2026, 12, 10))
        kinds = self._kinds(findings)
        self.assertIn("tool_missing", kinds)
        self.assertIn("file_gone", kinds)
        self.assertIn("snapshot_stale", kinds)
        self.assertIn("cmd_failed", kinds)
        self.assertIn("output_drift", kinds)
        drift = [f for f in findings if f.kind == "output_drift"]
        self.assertEqual(len(drift), 1)
        self.assertIn("1587", drift[0].evidence)
        self.assertNotIn("214", drift[0].evidence)

    def test_no_outputs_no_drift(self):
        findings = analyze_leaf("X/测试", README, [], stale_days=90, today=date(2026, 12, 10))
        self.assertNotIn("output_drift", self._kinds(findings))

    def test_fresh_snapshot_not_stale(self):
        readme = "验证：2026-12-01\n\n## 历史实测（快照）\n快照日期：2026-12-01\n"
        findings = analyze_leaf("X/测试", readme, [], stale_days=90, today=date(2026, 12, 10))
        self.assertNotIn("snapshot_stale", self._kinds(findings))

    def test_timeout_and_denied_map_to_cmd_failed(self):
        probes = [
            _probe("X/测试", "sleep 999", "", None, "timeout", self.dir),
            _probe("X/测试", "bootctl status", "权限不够", 126, "denied", self.dir),
        ]
        findings = analyze_leaf("X/测试", "来源：实测（无）", probes,
                                stale_days=90, today=date(2026, 12, 10))
        failed = [f for f in findings if f.kind == "cmd_failed"]
        self.assertEqual(len(failed), 2)

    def test_finding_contract_roundtrip(self):
        probes = [_probe("X/测试", "cat /etc/passwd", "214\n", 0, "ok", self.dir)]
        for f in analyze_leaf("X/测试", README, probes,
                              stale_days=90, today=date(2026, 12, 10)):
            NodeFinding.model_validate(f.model_dump(mode="json"))


class TestCompare(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        leaf = self.root / "X__测试叶"
        leaf.mkdir()
        (leaf / "README.md").write_text(README, encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_compare_end_to_end(self):
        index = TreeIndex(self.root)
        out = self.root / "o.out"
        out.write_text("214\n", encoding="utf-8")
        probes = [ProbeResult(path="X__测试叶", cmd="cat /etc/passwd", exit=0, status="ok",
                              out_path=str(out), ran_at=datetime(2026, 12, 10, 9, 0, 0))]
        findings = compare(index, probes, stale_days=90, today=date(2026, 12, 10))
        self.assertTrue(findings)
        self.assertTrue(all(f.path == "X__测试叶" for f in findings))


if __name__ == "__main__":
    unittest.main()
