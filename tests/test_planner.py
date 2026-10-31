import tempfile
import unittest
from pathlib import Path

from test_llm import FakeClient
from test_treeindex import build_tree

from mysysinfo.planner import plan
from mysysinfo.treeindex import TreeIndex
from mysysinfo.understanding import PathScore


def pjson(cmds):
    items = ",".join(f'{{"cmd":"{c}","purpose":"{p}"}}' for c, p in cmds)
    return f'{{"commands":[{items}]}}'


class TestPlan(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        build_tree(self.root)
        self.idx = TreeIndex(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_ok_and_blocked_mixed(self):
        c = FakeClient([pjson([("free -h", "内存"), ("rm -rf /tmp/x", "清理")])])
        res = plan("内存占用", self.idx, [PathScore(path="net-网络/通达检查", conformity=90, leaf=True)], client=c)
        self.assertEqual(len(res.commands), 1)
        self.assertEqual(res.commands[0].cmd, "free -h")
        self.assertEqual(res.commands[0].source_path, "net-网络/通达检查")
        self.assertEqual(len(res.blocked), 1)
        self.assertEqual(res.blocked[0][0], "rm -rf /tmp/x")

    def test_prompt_contains_readme_and_question(self):
        c = FakeClient([pjson([("ping -c1 192.168.1.1", "网关连通")])])
        plan("网络通不通", self.idx, [PathScore(path="net-网络/通达检查", conformity=90, leaf=True)], client=c)
        user = c.last_kwargs["messages"][1]["content"]
        self.assertIn("网络通不通", user)
        self.assertIn("通达检查", user)
        self.assertIn("运行环境", user)

    def test_non_leaf_path_skipped(self):
        c = FakeClient([])
        res = plan("网络概况", self.idx, [PathScore(path="net-网络", conformity=90, leaf=False)], client=c)
        self.assertEqual(res.commands, [])
        self.assertEqual(c.calls, 0)

    def test_dedupe_across_paths(self):
        c = FakeClient([pjson([("free -h", "内存")]), pjson([("free -h", "内存再来"), ("df -h", "磁盘")])])
        paths = [
            PathScore(path="net-网络/通达检查", conformity=90, leaf=True),
            PathScore(path="OS-基础信息", conformity=80, leaf=True),
        ]
        res = plan("系统状态", self.idx, paths, client=c)
        cmds = [x.cmd for x in res.commands]
        self.assertEqual(cmds, ["free -h", "df -h"])

    def test_cap_at_max(self):
        many = [
            ("free -h", "p1"), ("df -h /", "p2"), ("uname -r", "p3"), ("uptime", "p4"),
            ("whoami", "p5"), ("date", "p6"), ("id", "p7"),
        ]
        c = FakeClient([pjson(many)])
        res = plan("系统信息", self.idx, [PathScore(path="net-网络/通达检查", conformity=90, leaf=True)], client=c)
        self.assertEqual(len(res.commands), 5)

    def test_llm_error_skips_path(self):
        c = FakeClient([RuntimeError("x"), RuntimeError("x"), RuntimeError("x")])
        res = plan("网络通不通", self.idx, [PathScore(path="net-网络/通达检查", conformity=90, leaf=True)], client=c)
        self.assertEqual(res.commands, [])
        self.assertEqual(res.blocked, [])

    def test_no_commands_answer(self):
        c = FakeClient([pjson([])])
        res = plan("通达检查的思路", self.idx, [PathScore(path="net-网络/通达检查", conformity=90, leaf=True)], client=c)
        self.assertEqual(res.commands, [])

    def test_sudo_stripped(self):
        c = FakeClient([pjson([("sudo free -h", "内存"), ("doas df -h /", "磁盘")])])
        res = plan("系统状态", self.idx, [PathScore(path="net-网络/通达检查", conformity=90, leaf=True)], client=c)
        self.assertEqual([x.cmd for x in res.commands], ["free -h", "df -h /"])

    def test_sudo_stripped_but_blacklist_still_applies(self):
        c = FakeClient([pjson([("sudo nft list ruleset", "防火墙")])])
        res = plan("防火墙", self.idx, [PathScore(path="net-网络/通达检查", conformity=90, leaf=True)], client=c)
        self.assertEqual(res.commands, [])
        self.assertIn("nft", res.blocked[0][1])

    def test_same_bin_capped(self):
        c = FakeClient([pjson([("uname -r", "a"), ("uname -a", "b"), ("uname -m", "c"), ("free -h", "d")])])
        res = plan("系统信息", self.idx, [PathScore(path="net-网络/通达检查", conformity=90, leaf=True)], client=c)
        self.assertEqual([x.cmd for x in res.commands], ["uname -r", "uname -a", "free -h"])


if __name__ == "__main__":
    unittest.main()
