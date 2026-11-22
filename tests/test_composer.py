import tempfile
import unittest
from pathlib import Path

from test_llm import FakeClient
from test_treeindex import build_tree

from mysysinfo.composer import (
    calc_conformity,
    collect_capability_notes,
    compose,
    compose_out_of_domain,
)
from mysysinfo.executor import ExecResult
from mysysinfo.planner import PlanResult, PlannedCommand
from mysysinfo.treeindex import TreeIndex
from mysysinfo.understanding import PathScore, UOut


def cjson(analysis="分析：定位路径并执行命令，过程顺利", answer="回答：根据实测输出归纳出的完整结论内容。", tool=90, self_s=85):
    return f'{{"analysis":"{analysis}","answer":"{answer}","tool_score":{tool},"self_score":{self_s}}}'


def uout(paths, domain="in"):
    return UOut(restated="重述问题", domain=domain,
                paths=[PathScore(path=p, conformity=c, leaf=l) for p, c, l in paths],
                expected_kids=[])


def ok_result(cmd="free -h", output="total 15Gi"):
    return ExecResult(cmd=cmd, purpose="内存", status="ok", exit_code=0, duration_ms=5, output=output)


class TestCompose(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        build_tree(self.root)
        self.idx = TreeIndex(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_degenerate_answer_retried_then_recovered(self):
        c = FakeClient([
            cjson(analysis="ps aux --sort=-%cpu | head -n 10 | awk '{print $2,", answer="CPU:", tool=90, self_s=85),
            cjson(answer="完整回答" * 10, tool=90, self_s=85),
        ])
        u = uout([("health-系统健康/资源占用", 88, True)])
        cr = compose("资源占用", u, None, [ok_result()], index=self.idx, client=c)
        self.assertEqual(c.calls, 2)
        self.assertFalse(cr.degraded)
        self.assertIn("完整回答", cr.reply)

    def test_degenerate_answer_falls_back(self):
        c = FakeClient([
            cjson(analysis="截", answer="CPU:", tool=90, self_s=85),
            cjson(analysis="又截", answer="短", tool=90, self_s=85),
        ])
        u = uout([("health-系统健康/资源占用", 88, True)])
        cr = compose("资源占用", u, None, [ok_result("free -h", "16Gi total")], index=self.idx, client=c)
        self.assertEqual(c.calls, 2)
        self.assertTrue(cr.degraded)
        self.assertIn("16Gi total", cr.reply)

    def test_four_sections_and_conformity(self):
        c = FakeClient([cjson(tool=90, self_s=85)])
        u = uout([("health-系统健康/资源占用", 80, True)])
        cr = compose("内存", u, None, [ok_result()], index=self.idx, client=c)
        for mark in ("【问题】", "【分析与工具调用】", "【回答】", "【符合度】"):
            self.assertIn(mark, cr.reply)
        self.assertEqual(cr.conformity, round((80 + 90 + 85) / 3))
        self.assertIn("路径80 + 工具90 + 自评85", cr.reply)

    def test_analysis_header_assembled_by_code(self):
        c = FakeClient([cjson(analysis="free -h成功获取占用")])
        u = uout([("health-系统健康/资源占用", 80, True), ("net-网络", 70, True)])
        cr = compose("内存", u, None, [ok_result("free -h"), ok_result("uptime")], index=self.idx, client=c)
        self.assertTrue(cr.analysis.startswith("路径：health-系统健康/资源占用(80%)、net-网络(70%)；工具：free -h、uptime。"))
        self.assertIn("free -h成功获取占用", cr.analysis)

    def test_analysis_header_knowledge_mode_and_blocked(self):
        c = FakeClient([cjson(analysis="依据参考知识回答", tool=0, self_s=80)])
        u = uout([("pam-授权管理/PAM/四类阶段", 90, False)])
        cr = compose("PAM阶段", u, None, [], index=self.idx, client=c)
        self.assertIn("路径：pam-授权管理/PAM/四类阶段(90%)；无工具调用", cr.analysis)

        c2 = FakeClient([cjson(analysis="说明拦截情况", tool=0, self_s=60)])
        plan = PlanResult(commands=[], blocked=[("rm -rf /tmp", "禁用命令 rm")])
        cr2 = compose("清理", uout([("net-网络", 80, True)]), plan, [], index=self.idx, client=c2)
        self.assertIn("工具：规划命令全部被拦截", cr2.analysis)

    def test_degraded_analysis_keeps_header(self):
        c = FakeClient([RuntimeError("x"), RuntimeError("x"), RuntimeError("x")])
        u = uout([("net-网络/通达检查", 80, True)])
        cr = compose("网络", u, None, [ok_result("free -h", "16Gi")], index=self.idx, client=c)
        self.assertTrue(cr.analysis.startswith("路径：net-网络/通达检查(80%)；工具：free -h。"))
        self.assertIn("降级", cr.analysis)

    def test_path_score_averaged(self):
        c = FakeClient([cjson(tool=90, self_s=85)])
        u = uout([("net-网络", 80, True), ("OS-基础信息", 90, True)])
        cr = compose("系统", u, None, [ok_result()], index=self.idx, client=c)
        self.assertEqual(cr.path_score, 85)
        self.assertEqual(cr.conformity, round((85 + 90 + 85) / 3))

    def test_scores_clamped(self):
        c = FakeClient([cjson(tool=150, self_s=-5)])
        u = uout([("net-网络", 80, True)])
        cr = compose("网络", u, None, [ok_result()], index=self.idx, client=c)
        self.assertEqual(cr.tool_score, 100)
        self.assertEqual(cr.self_score, 0)

    def test_non_leaf_two_term_formula(self):
        c = FakeClient([cjson(answer="知识性回答：四类阶段的完整说明内容在此。", tool=0, self_s=80)])
        u = uout([("pam-授权管理/PAM/四类阶段", 90, False)])
        cr = compose("PAM阶段", u, None, [], index=self.idx, client=c)
        self.assertFalse(cr.tool_mode)
        self.assertEqual(cr.conformity, round((90 + 80) / 2))
        self.assertIn("无工具调用", cr.reply)
        self.assertIn("四类阶段", c.last_kwargs["messages"][1]["content"])

    def test_prompt_contains_exec_records(self):
        c = FakeClient([cjson()])
        u = uout([("net-网络/通达检查", 90, True)])
        compose("网络", u, None, [ok_result("ping -c1 gw", "rtt 1.9ms")], index=self.idx, client=c)
        user = c.last_kwargs["messages"][1]["content"]
        self.assertIn("ping -c1 gw", user)
        self.assertIn("rtt 1.9ms", user)

    def test_degraded_fallback_on_llm_error(self):
        c = FakeClient([RuntimeError("x"), RuntimeError("x"), RuntimeError("x")])
        u = uout([("net-网络/通达检查", 80, True)])
        cr = compose("网络", u, None, [ok_result("free -h", "16Gi")], index=self.idx, client=c)
        self.assertTrue(cr.degraded)
        self.assertIn("free -h", cr.reply)
        self.assertIn("16Gi", cr.reply)
        self.assertIn("降级", cr.analysis)
        self.assertEqual(cr.tool_score, 100)
        self.assertEqual(cr.self_score, 40)

    def test_capability_notes(self):
        results = [
            ExecResult(cmd="dig x", purpose="dns", status="missing", missing_bin="dig", output="工具未安装：dig"),
            ExecResult(cmd="aide --check", purpose="rootkit", status="denied", exit_code=126, output="无执行权限"),
            ExecResult(cmd="nft list", purpose="fw", status="timeout", output="超时"),
            ExecResult(cmd="seq 1 999999", purpose="大输出", status="ok", exit_code=0, truncated=True, output="1 2 3"),
            ExecResult(cmd="du -sh /var/log", purpose="占用", status="ok", exit_code=1, output="du: /var/log/audit: 权限不够"),
            ExecResult(cmd="lshw -C memory", purpose="规格", status="ok", exit_code=0,
                       output="WARNING: you should run this program as super-user.\n  *-memory\n size: 16GiB"),
            ExecResult(cmd="lshw -C memory | grep product | grep DDR", purpose="规格", status="ok", exit_code=1, output=""),
        ]
        plan = PlanResult(commands=[], blocked=[("rm -rf /tmp", "禁用命令 rm")])
        notes = collect_capability_notes(results, plan)
        joined = "\n".join(notes)
        self.assertIn("dig（已终端求助）", joined)
        self.assertIn("无权限执行：aide --check", joined)
        self.assertIn("执行超时：nft list", joined)
        self.assertIn("输出超长已截断", joined)
        self.assertIn("输出提示权限受限（可能需提权）：du -sh /var/log", joined)
        self.assertIn("输出提示权限受限（可能需提权）：lshw -C memory", joined)
        self.assertIn("命令无输出（exit=1，信息未获取）：lshw -C memory | grep product | grep DDR", joined)
        self.assertIn("规划命令被拦截：rm -rf /tmp", joined)

    def test_capability_notes_clean_when_all_ok(self):
        notes = collect_capability_notes([ok_result()], None)
        self.assertEqual(notes, [])


    def test_unsourced_number_flagged(self):
        # I（1122）：回答含工具输出未出现的显著数值 → 注记 + 自评压分
        c = FakeClient([cjson(analysis="df 已获取占用，正在归纳根分区使用情况与上限数值",
                              answer="经实测，当前系统的文件描述符上限（fs.file-max）为 1046508，处于正常范围。",
                              tool=80, self_s=95)])
        u = uout([("health-系统健康/磁盘空间", 88, True)])
        cr = compose("文件描述符上限", u, None,
                     [ok_result("df", "文件系统 已用 73%")], index=self.idx, client=c)
        self.assertTrue(any("疑似幻觉" in n for n in cr.capability_notes))
        self.assertLessEqual(cr.self_score, 60)

    def test_sourced_number_not_flagged(self):
        # I 反例：数值见于输出 → 不注记不自降
        c = FakeClient([cjson(analysis="df 已获取占用，正在归纳根分区使用情况",
                              answer="根分区总容量 211G，当前已用 145G，使用率 73%，剩余 55G。",
                              tool=80, self_s=95)])
        u = uout([("health-系统健康/磁盘空间", 88, True)])
        cr = compose("磁盘占用", u, None,
                     [ok_result("df -h", "/dev/sda3 211G 145G 55G 73% /")],
                     index=self.idx, client=c)
        self.assertFalse(any("疑似幻觉" in n for n in cr.capability_notes))
        self.assertEqual(cr.self_score, 95)


class TestOutOfDomain(unittest.TestCase):
    def test_fixed_reply(self):
        cr = compose_out_of_domain("今天天气", restated="询问天气")
        self.assertEqual(cr.conformity, 0)
        self.assertIn("纪律1", cr.reply)
        self.assertIn("超出", cr.reply)
        self.assertIn("【问题】询问天气", cr.reply)

    def test_collab_note_appended(self):
        cr = compose_out_of_domain("帮我订机票", collab_note="已委托 X 查证…")
        self.assertIn("已委托 X 查证", cr.reply)


class TestCalcConformity(unittest.TestCase):
    def test_tool_mode_three_terms(self):
        self.assertEqual(calc_conformity(80, 90, 70, True), 80)

    def test_no_tool_two_terms(self):
        self.assertEqual(calc_conformity(80, 0, 70, False), 75)


if __name__ == "__main__":
    unittest.main()
