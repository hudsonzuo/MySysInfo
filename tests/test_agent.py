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
            pjson([("echo hi", "探测")]),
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
            pjson([("echo ok2", "替代")]),
            '{"picks":[]}',
            cjson(),
        ])
        ag = Agent(index=self.idx, client=c)
        self._chat_quiet(ag, "网络通不通")
        self.assertEqual(c.calls, 7)
        self.assertEqual([r.status for r in ag.last.exec], ["missing", "ok"])
        self.assertEqual(ag.last.exec[1].output.strip(), "ok2")
        self.assertEqual(len(ag.last.plan.commands), 2)

    def test_budget_missing_refund(self):
        # v2.4（§5.5）：有效执行记账——3 条全 missing 不占预算，重规划可补满 3 条（旧记账仅 2 条）
        c = FakeClient([
            ujson(paths=[("net-网络/通达检查", 90, True)]),
            rjson(paths=[("net-网络/通达检查", 90, True)]),
            pjson([("definitely_missing_xyz_x1 -l", "查1"),
                   ("definitely_missing_xyz_x2 -l", "查2"),
                   ("definitely_missing_xyz_x3 -l", "查3")]),
            '{"picks":[]}', '{"picks":[]}', '{"picks":[]}',
            pjson([("echo a1", "替1"), ("date", "替2"), ("id", "替3")]),
            '{"picks":[]}', '{"picks":[]}', '{"picks":[]}',
            cjson(),
        ])
        ag = Agent(index=self.idx, client=c)
        self._chat_quiet(ag, "网络通不通")
        oks = [r for r in ag.last.exec if r.status == "ok"]
        self.assertEqual(len(oks), 3)
        self.assertEqual(len(ag.last.exec), 6)  # 3 missing + 3 ok

    def test_l5_value_hint_error_detected(self):
        # L5 (v2.7 §5.5)：exit≠0 + 值域提示 → 触发
        from mysysinfo.agent import _is_value_hint_error
        r1 = ExecResult(cmd="systemctl --type=cron", purpose="", status="ok",
                        exit_code=1, output="Unknown unit type. Use -t help.")
        r2 = ExecResult(cmd="grep -c enabled /f", purpose="", status="ok",
                        exit_code=1, output="0")
        r3 = ExecResult(cmd="lsblk -o XX", purpose="", status="ok",
                        exit_code=1, output="lsblk: 未知列: XX")
        r4 = ExecResult(cmd="ok cmd", purpose="", status="ok",
                        exit_code=0, output="success")
        self.assertTrue(_is_value_hint_error(r1))
        self.assertFalse(_is_value_hint_error(r2))  # grep 零匹配不触发
        self.assertTrue(_is_value_hint_error(r3))
        self.assertFalse(_is_value_hint_error(r4))  # exit=0 不触发

    def test_l5_value_hint_in_loop_decision(self):
        # L5：值域提示类失败进入 D8 触发与上下文
        from mysysinfo.agent import _loop_decision
        plan = PlanResult(commands=[])
        execs = [ExecResult(cmd="systemctl --type=cron", purpose="", status="ok",
                            exit_code=1, output="Unknown unit type. Use -t help.")]
        trigger, failures, _, _ = _loop_decision(plan, execs)
        self.assertTrue(trigger)
        self.assertTrue(any("值域线索" in f[1] for f in failures))

    def test_l5_retry_corrected_no_crash(self):
        # 1129 三轮实测崩溃根因：L5 修正命中时 exclude 未先赋值 → UnboundLocalError 整题崩溃
        (self.root / "net-网络" / "通达检查" / "README.md").write_text(
            "# 通达检查\n用法：`findmnt --noheadings -o %util /`\n", encoding="utf-8")
        idx = TreeIndex(self.root)
        c = FakeClient([
            ujson(paths=[("net-网络/通达检查", 90, True)]),
            rjson(paths=[("net-网络/通达检查", 90, True)]),
            pjson([("findmnt --noheadings -o %util /", "查")]),
            '{"picks":[]}',
            '{"picks":[{"idx":1,"cmd_line":"findmnt /"}]}',
            '{"picks":[]}',
            cjson(),
        ])
        ag = Agent(index=idx, client=c)
        self._chat_quiet(ag, "网络通不通")
        self.assertEqual(c.calls, 7)
        self.assertEqual([r.exit_code for r in ag.last.exec], [1, 0])
        self.assertEqual(ag.last.exec[1].cmd, "findmnt /")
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
        # v2.4 语义：1 条契约拦截（触发）+ 3 条 ok（PLAN_CAP 满）；预算 5-3=2 →
        # 重规划 3 条只补 2 条（第 3 条被 budget 切片丢弃——预算耗尽行为）。
        # 注：问句须用"网络通不通"（词法多候选触发精排 LLM② 消费 rjson——
        # 单候选问句会跳过精排导致响应错位，见 understanding._recall 分支）
        c = FakeClient([
            ujson(paths=[("net-网络/通达检查", 90, True)]),
            rjson(paths=[("net-网络/通达检查", 90, True)]),
            pjson([("echo $(rm -rf /tmp/x)", "契约拦"),
                   ("echo a", "1"), ("true", "2"), ("uname -r", "3")]),
            '{"picks":[]}', '{"picks":[]}', '{"picks":[]}',
            pjson([("echo b1", "替1"), ("date", "替2"), ("id", "替3")]),
            '{"picks":[]}', '{"picks":[]}', '{"picks":[]}',
            cjson(),
        ])
        ag = Agent(index=self.idx, client=c)
        self._chat_quiet(ag, "网络通不通")
        self.assertEqual(len(ag.last.exec), 5)          # 3 ok + 2 补充（date/id 中丢 1）
        self.assertTrue(all(r.status == "ok" for r in ag.last.exec))
        self.assertEqual(len(ag.last.plan.commands), 5)
        self.assertTrue(any("契约" in b[1] for b in ag.last.plan.blocked))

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
