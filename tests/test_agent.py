import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from test_llm import FakeClient
from test_treeindex import build_tree

from mysysinfo.agent import Agent, _loop_decision
from mysysinfo.executor import ExecResult
from mysysinfo.planner import PlanResult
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
    items = ",".join(f'{{"cmd_line":"{c}","purpose":"{p}"}}' for c, p in cmds)
    return f'{{"picks":[{items}]}}'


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
            '{"picks":[]}', cjson(tool=90, self_s=85),
        ])
        ag = Agent(index=self.idx, client=c)
        cr = ag.chat("网络通不通")
        self.assertEqual(c.calls, 5)
        self.assertIn("【回答】回答内容：根据实测输出归纳出的完整结论如下。", cr.reply)
        self.assertEqual(cr.conformity, round((90 + 90 + 85) / 3))
        self.assertTrue(cr.tool_mode)

    def _chat_quiet(self, ag, q):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            cr = ag.chat(q)
        return cr

    def test_loop_replans_on_missing(self):
        c = FakeClient([
            ujson(paths=[("net-网络/通达检查", 90, True)]),
            rjson(paths=[("net-网络/通达检查", 90, True)]),
            pjson([("definitely_missing_xyz_x9 -l", "查")]),
            '{"picks":[]}',
            pjson([("echo replan-ok", "替代")]),
            '{"picks":[]}',
            cjson(),
        ])
        ag = Agent(index=self.idx, client=c)
        self._chat_quiet(ag, "网络通不通")
        self.assertEqual(c.calls, 7)
        self.assertEqual([r.status for r in ag.last.exec], ["missing", "ok"])
        self.assertEqual(ag.last.exec[1].output.strip(), "replan-ok")
        self.assertEqual(len(ag.last.plan.commands), 2)

    def test_loop_stops_on_same_missing_bin(self):
        c = FakeClient([
            ujson(paths=[("net-网络/通达检查", 90, True)]),
            rjson(paths=[("net-网络/通达检查", 90, True)]),
            pjson([("definitely_missing_xyz_x9 -l", "查")]),
            '{"picks":[]}',
            pjson([("definitely_missing_xyz_x9 -l", "换汤")]),
            '{"picks":[]}',
            cjson(),
        ])
        ag = Agent(index=self.idx, client=c)
        self._chat_quiet(ag, "网络通不通")
        self.assertEqual(len(ag.last.exec), 1)
        self.assertEqual(ag.last.exec[0].status, "missing")

    def test_loop_stops_when_no_new(self):
        c = FakeClient([
            ujson(paths=[("net-网络/通达检查", 90, True)]),
            rjson(paths=[("net-网络/通达检查", 90, True)]),
            pjson([("definitely_missing_xyz_x9 -l", "查")]),
            '{"picks":[]}',
            pjson([("definitely_missing_xyz_x9 -l", "原样")]),
            '{"picks":[]}',
            cjson(),
        ])
        ag = Agent(index=self.idx, client=c)
        self._chat_quiet(ag, "网络通不通")
        self.assertEqual(len(ag.last.exec), 1)

    def test_loop_not_triggered_by_exit_nonzero(self):
        c = FakeClient([
            ujson(paths=[("net-网络/通达检查", 90, True)]),
            rjson(paths=[("net-网络/通达检查", 90, True)]),
            pjson([("grep -q zzz /etc/hostname", "查")]),
            '{"picks":[]}',
            cjson(),
        ])
        ag = Agent(index=self.idx, client=c)
        self._chat_quiet(ag, "网络通不通")
        self.assertEqual(c.calls, 5)
        self.assertEqual(ag.last.exec[0].exit_code, 1)
        self.assertEqual(ag.last.exec[0].status, "ok")

    def test_loop_budget_exhausted(self):
        c = FakeClient([
            ujson(paths=[("net-网络/通达检查", 90, True), ("OS-基础信息", 80, True)]),
            rjson(paths=[("net-网络/通达检查", 90, True), ("OS-基础信息", 80, True)]),
            pjson([("echo a", "1"), ("true", "2"), ("uname -r", "3"), ("id", "4")]),
            pjson([("definitely_missing_xyz_x9 -l", "5")]),
            '{"picks":[]}', '{"picks":[]}', '{"picks":[]}', '{"picks":[]}', '{"picks":[]}',
            cjson(),
        ])
        ag = Agent(index=self.idx, client=c)
        self._chat_quiet(ag, "系统状态")
        self.assertEqual(c.calls, 10)
        self.assertEqual(len(ag.last.exec), 5)
        self.assertEqual([r.status for r in ag.last.exec][-1], "missing")

    def test_loop_fires_when_pick_blocked_no_fallback(self):
        (self.root / "net-网络" / "通达检查" / "README.md").write_text(
            "# 通达检查\n本机网关 10.0.0.9（实测）。用法：`ping -c1 192.168.1.1`\n", encoding="utf-8")
        idx = TreeIndex(self.root)
        c = FakeClient([
            ujson(paths=[("net-网络/通达检查", 90, True)]),
            rjson(paths=[("net-网络/通达检查", 90, True)]),
            pjson([("tracepath 10.0.0.9", "示例值照抄类")]),
            pjson([("ping -c1 192.168.1.1", "原样")]),
            '{"picks":[]}',
            cjson(),
        ])
        ag = Agent(index=idx, client=c)
        self._chat_quiet(ag, "网络通不通")
        self.assertEqual(c.calls, 6)
        self.assertEqual([pc.cmd for pc in ag.last.plan.commands], ["ping -c1 192.168.1.1"])
        self.assertEqual([r.status for r in ag.last.exec], ["ok"])

    def test_loop_decision_unit(self):
        pr = PlanResult(blocked=[("rm x", "禁用命令 rm")])
        ex = [ExecResult(cmd="dig x", purpose="", status="missing", missing_bin="dig,nslookup"),
              ExecResult(cmd="t", purpose="", status="ok", exit_code=1)]
        trig, ctx, excl, mbins = _loop_decision(pr, ex)
        self.assertTrue(trig)
        self.assertIn("dig", mbins)
        self.assertIn("nslookup", mbins)
        self.assertIn("rm x", excl)
        self.assertTrue(any("exit=1" in r for _, r in ctx))
        trig2, _, _, _ = _loop_decision(None, [ExecResult(cmd="t", purpose="", status="timeout")])
        self.assertFalse(trig2)
        trig3, _, _, _ = _loop_decision(None, [ExecResult(cmd="t", purpose="", status="ok", exit_code=3)])
        self.assertFalse(trig3)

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
