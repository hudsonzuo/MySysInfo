import tempfile
import unittest
from pathlib import Path

from test_llm import FakeClient
from test_treeindex import build_tree

from mysysinfo.agent import Agent
from mysysinfo.treeindex import TreeIndex


def ujson(restated="r", domain="in", paths=(), kids=()):
    items = ",".join(
        f'{{"path":"{p}","conformity":{c},"leaf":{str(l).lower()}}}' for p, c, l in paths
    )
    kids_s = ",".join(f'"{k}"' for k in kids)
    return f'{{"restated":"{restated}","domain":"{domain}","paths":[{items}],"expected_kids":[{kids_s}]}}'


def rjson(paths=()):
    items = ",".join(f'{{"path":"{p}","conformity":{c},"leaf":{str(l).lower()}}}' for p, c, l in paths)
    return f'{{"paths":[{items}]}}'


def pjson(cmds):
    items = ",".join(f'{{"cmd":"{c}","purpose":"{p}"}}' for c, p in cmds)
    return f'{{"commands":[{items}]}}'


def cjson(tool=90, self_s=85):
    return f'{{"analysis":"分析：定位路径并执行命令","answer":"回答内容：根据实测输出归纳出的完整结论如下。","tool_score":{tool},"self_score":{self_s}}}'


class TestAgent(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        build_tree(self.root)
        self.idx = TreeIndex(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_leaf_pipeline(self):
        c = FakeClient([
            ujson(paths=[("net-网络/通达检查", 90, True)]),
            rjson(paths=[("net-网络/通达检查", 90, True)]),
            pjson([("echo hello", "探测")]),
            cjson(tool=90, self_s=85),
        ])
        ag = Agent(index=self.idx, client=c)
        cr = ag.chat("网络通不通")
        self.assertEqual(c.calls, 4)
        self.assertIn("【回答】回答内容：根据实测输出归纳出的完整结论如下。", cr.reply)
        self.assertEqual(cr.conformity, round((90 + 90 + 85) / 3))
        self.assertTrue(cr.tool_mode)

    def test_non_leaf_skips_planner(self):
        c = FakeClient([
            ujson(paths=[("net-网络", 90, False)]),
            rjson(paths=[("net-网络", 90, False)]),
            cjson(tool=0, self_s=80),
        ])
        ag = Agent(index=self.idx, client=c)
        cr = ag.chat("网络有哪些方面")
        self.assertEqual(c.calls, 3)
        self.assertFalse(cr.tool_mode)
        self.assertEqual(cr.conformity, round((90 + 80) / 2))

    def test_out_of_domain_single_call(self):
        c = FakeClient([ujson(domain="out")])
        ag = Agent(index=self.idx, client=c)
        cr = ag.chat("今天天气怎么样")
        self.assertEqual(c.calls, 1)
        self.assertEqual(cr.conformity, 0)
        self.assertIn("纪律1", cr.reply)


if __name__ == "__main__":
    unittest.main()
