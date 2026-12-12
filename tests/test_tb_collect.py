import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from mysysinfo.executor import ExecResult
from mysysinfo.treeindex import TreeIndex

from treebuilder.collect import extract_commands, collect
from treebuilder.contract import ProbeResult

README = """# 已装清单

路径：pkg-软件信息/已装清单

## 历史实测（快照，勿作现状）

快照日期：2026-10-25
再验证命令：equery list '*'
再验证命令：wc -l /var/lib/portage/world

## 包级清单

```
equery list '*'             # 全量
wc -l /var/lib/portage/world
```

## 样例输出

```
Filesystem 1K-blocks Used Available
/dev/sda3 123456 789 456
```

## PAM 类比（应被过滤）

```
auth required pam_succeed_if.so user ingroup wheel
```

## 其他

```
equery list '*'
LANG=C man ls
FOO=bar /bin/true
echo $HOME
top
```
"""


class TestExtractCommands(unittest.TestCase):
    def test_reverify_lines_first(self):
        cmds = extract_commands(README)
        self.assertEqual(cmds[0], "equery list '*'")
        self.assertEqual(cmds[1], "wc -l /var/lib/portage/world")

    def test_trailing_comment_stripped(self):
        self.assertIn("equery list '*'", extract_commands(README))

    def test_sample_output_block_excluded(self):
        for c in extract_commands(README):
            self.assertNotIn("Filesystem", c)

    def test_pam_line_filtered(self):
        self.assertNotIn("auth required pam_succeed_if.so user ingroup wheel",
                         extract_commands(README))

    def test_dedup(self):
        self.assertEqual(extract_commands(README).count("equery list '*'"), 1)

    def test_kv_and_interactive_filtered(self):
        cmds = extract_commands(README)
        self.assertNotIn("top", cmds)
        self.assertNotIn("FOO=bar", cmds)
        self.assertIn("FOO=bar /bin/true", cmds)

    def test_limit(self):
        cmds = extract_commands(README, limit=1)
        self.assertEqual(cmds, ["equery list '*'"])

    def test_prompt_prefix_stripped(self):
        readme = "## 实测\n\n```\n$ ip link show enp2s0\n```\n"
        self.assertEqual(extract_commands(readme), ["ip link show enp2s0"])

    def test_real_leaf_fixture(self):
        readme = (Path("tree/pkg-软件信息/已装清单/README.md")
                  .read_text(encoding="utf-8"))
        cmds = extract_commands(readme)
        self.assertTrue(cmds)
        self.assertIn("equery list '*'", cmds)


def _res(cmd, status="ok", exit_code=0, output="out"):
    return ExecResult(cmd=cmd, purpose="p", status=status, exit_code=exit_code, output=output)


class TestCollect(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.index = TreeIndex()

    def tearDown(self):
        self.tmp.cleanup()

    def _run_ok(self, cmd, purpose=""):
        return _res(cmd, output=f"OUT::{cmd}")

    def test_collect_writes_probe_and_manifest(self):
        now = datetime(2026, 12, 10, 9, 0, 0)
        probes, skipped = collect(self.index, "pkg-软件信息/已装清单",
                                  run_fn=self._run_ok, probes_root=self.root, now=now)
        self.assertEqual(skipped, [])
        self.assertTrue(probes)
        for p in probes:
            self.assertEqual(p.status, "ok")
            self.assertIn("pkg-软件信息__已装清单", p.out_path)
            self.assertTrue(Path(p.out_path).is_file())
            self.assertEqual(Path(p.out_path).read_text(encoding="utf-8"),
                             f"OUT::{p.cmd}")
        manifest = self.root / "20261210" / "manifest.json"
        self.assertTrue(manifest.is_file())
        data = json.loads(manifest.read_text(encoding="utf-8"))
        self.assertEqual(len(data["probes"]), len(probes))
        self.assertEqual(data["path_filter"], "pkg-软件信息/已装清单")

    def test_path_filter_prefix(self):
        now = datetime(2026, 12, 10, 9, 0, 0)
        probes, _ = collect(self.index, "pkg-软件信息",
                            run_fn=self._run_ok, probes_root=self.root, now=now)
        self.assertTrue(probes)
        self.assertTrue(all(p.path.startswith("pkg-软件信息/") for p in probes))

    def test_blocked_skipped_not_probed(self):
        def fake(cmd, purpose=""):
            if cmd.startswith("equery"):
                return _res(cmd, status="blocked", output="写操作拦截")
            return _res(cmd)
        probes, skipped = collect(self.index, "pkg-软件信息/已装清单",
                                  run_fn=fake, probes_root=self.root,
                                  now=datetime(2026, 12, 10, 9, 0, 0))
        self.assertTrue(skipped)
        self.assertEqual(skipped[0]["status"], "blocked")
        for p in probes:
            self.assertNotIn("equery", p.cmd)

    def test_missing_exit_none(self):
        def fake(cmd, purpose=""):
            return _res(cmd, status="missing", exit_code=127, output="工具未安装：s")
        probes, _ = collect(self.index, "pkg-软件信息/已装清单",
                            run_fn=fake, probes_root=self.root,
                            now=datetime(2026, 12, 10, 9, 0, 0))
        for p in probes:
            self.assertEqual(p.status, "missing")
            self.assertIsNone(p.exit)

    def test_rerun_clears_stale_outputs(self):
        now = datetime(2026, 12, 10, 9, 0, 0)
        collect(self.index, "pkg-软件信息/已装清单",
                run_fn=self._run_ok, probes_root=self.root, now=now)
        node_glob = list((self.root / "20261210").glob("pkg-软件信息__已装清单/*.out"))
        n_first = len(node_glob)
        stale = node_glob[-1].parent / "99.out"
        stale.write_text("陈旧输出", encoding="utf-8")
        collect(self.index, "pkg-软件信息/已装清单",
                run_fn=self._run_ok, probes_root=self.root, now=now)
        self.assertFalse(stale.exists())
        self.assertEqual(len(list((self.root / "20261210").glob("pkg-软件信息__已装清单/*.out"))), n_first)

    def test_derived_count_probe(self):
        calls = []

        def fake(cmd, purpose=""):
            calls.append(cmd)
            if cmd == "ls /usr/share/applications":
                return _res(cmd, output="a.desktop\nb.desktop\nc.desktop\nd.desktop\n")
            if cmd == "ls /usr/share/applications | wc -l":
                return _res(cmd, output="4\n")
            return _res(cmd, output="x\n")

        now = datetime(2026, 12, 10, 9, 0, 0)
        probes, _ = collect(self.index, "pkg-软件信息/已装清单",
                            run_fn=fake, probes_root=self.root, now=now)
        self.assertIn("ls /usr/share/applications | wc -l", calls)
        derived = [p for p in probes if p.cmd == "ls /usr/share/applications | wc -l"]
        self.assertEqual(len(derived), 1)
        self.assertEqual(Path(derived[0].out_path).read_text(encoding="utf-8"), "4\n")

    def test_no_derived_probe_for_single_line(self):
        root = self.root / "tree" / "X__leaf"
        root.mkdir(parents=True)
        (root / "README.md").write_text(
            "# t\n\n```\nwc -l /var/lib/portage/world\n```\n", encoding="utf-8")
        index = TreeIndex(self.root / "tree")
        calls = []

        def fake(cmd, purpose=""):
            calls.append(cmd)
            return _res(cmd, output="x\n")

        probes, _ = collect(index, "X__leaf",
                            run_fn=fake, probes_root=self.root, now=datetime(2026, 12, 10))
        self.assertEqual([c for c in calls if c.endswith("| wc -l")], [])
        self.assertEqual(len(probes), 1)

    def test_probe_contract_roundtrip(self):
        now = datetime(2026, 12, 10, 9, 0, 0)
        probes, _ = collect(self.index, "pkg-软件信息/已装清单",
                            run_fn=self._run_ok, probes_root=self.root, now=now)
        for p in probes:
            ProbeResult.model_validate(p.model_dump(mode="json"))


if __name__ == "__main__":
    unittest.main()
