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

    def test_unit_conversion_not_flagged(self):
        # I⑤（第三轮）：合法单位换算（16174716 kB → 15GiB）豁免，不误报
        c = FakeClient([cjson(analysis="meminfo 与 free 已获取内存全貌，正在归纳总量与可用量",
                              answer="总内存为 15GiB，当前可用约 4.5GiB。",
                              tool=80, self_s=95)])
        u = uout([("health-系统健康/资源占用", 88, True)])
        cr = compose("内存多大", u, None,
                     [ok_result("cat /proc/meminfo",
                                "MemTotal: 16174716 kB\nMemAvailable: 4756268 kB")],
                     index=self.idx, client=c)
        self.assertFalse(any("疑似幻觉" in n for n in cr.capability_notes))
        self.assertEqual(cr.self_score, 95)

    def test_near_miss_number_still_flagged(self):
        # I⑤ 反例：144G vs 输出 146G —— 抄错而非换算 → 仍注记
        c = FakeClient([cjson(analysis="df 已获取根分区占用，正在归纳使用量与使用率",
                              answer="根分区当前已用 144G，使用率 73%，剩余空间 55G 可用。",
                              tool=80, self_s=95)])
        u = uout([("health-系统健康/磁盘空间", 88, True)])
        cr = compose("磁盘占用", u, None,
                     [ok_result("df -h", "/dev/sda3 211G 146G 55G 73% /")],
                     index=self.idx, client=c)
        self.assertTrue(any("疑似幻觉" in n for n in cr.capability_notes))

    def test_p8_small_decimal_ratio_loophole_closed(self):
        # P8（第三轮）：3.1G 不得借输出中 3000+ 数字的 1/1024 比率豁免（B17 案例）
        c = FakeClient([cjson(analysis="du 已完成局部调查，正在归纳各目录占用",
                              answer="/var/log 占用约 3.1G，/var/cache 占用约 18G，整体可控。",
                              tool=80, self_s=95)])
        u = uout([("health-系统健康/磁盘空间", 88, True)])
        cr = compose("日志占用", u, None,
                     [ok_result("du -s --block-size=1K /var/log", "3148\n2056\n/var/log")],
                     index=self.idx, client=c)
        self.assertTrue(any("3.1G" in n for n in cr.capability_notes))
        self.assertLessEqual(cr.self_score, 60)

    def test_p8_large_conversion_still_exempt(self):
        # P8 反例：15360MiB（≥100）仍享比率豁免（kB→MiB 合法换算）
        c = FakeClient([cjson(analysis="meminfo 已获取总量，正在换算单位归纳",
                              answer="总内存为 15360MiB，可用约 4.5GiB。",
                              tool=80, self_s=95)])
        u = uout([("health-系统健康/资源占用", 88, True)])
        cr = compose("内存", u, None,
                     [ok_result("cat /proc/meminfo", "MemTotal: 16174716 kB\nMemAvailable: 4756268 kB")],
                     index=self.idx, client=c)
        self.assertFalse(any("疑似幻觉" in n for n in cr.capability_notes))

    def test_p1_negative_contradiction_flagged(self):
        # P1：输出有 enabled 行却答"没有" → 证据无视注记；B1（v2.5）：过渡期不压分
        out = ("getty@.service                    enabled         enabled\n"
               "NetworkManager-dispatcher.service enabled         enabled\n"
               "sshd.service                      enabled         enabled\n")
        c = FakeClient([cjson(analysis="list-unit-files 已执行，正在归纳 enabled 状态",
                              answer="当前系统中没有处于 enabled 状态的 systemd 服务。",
                              tool=80, self_s=95)])
        u = uout([("OS-基础信息/init系统/基础服务", 88, True)])
        cr = compose("enabled 服务数", u, None,
                     [ok_result("systemctl list-unit-files | grep enabled", out)],
                     index=self.idx, client=c)
        self.assertTrue(any("证据无视" in n for n in cr.capability_notes))
        self.assertEqual(cr.self_score, 95)  # B1：只注记不压分

    def test_p1_zero_output_negative_not_flagged(self):
        # P1 反例：输出明示零项（0 loaded units listed），答"没有失败"合法（C24 案例）
        out = "  UNIT LOAD ACTIVE SUB DESCRIPTION\n\n0 loaded units listed.\n"
        c = FakeClient([cjson(analysis="failed 状态已查明，正在归纳结论",
                              answer="当前系统中没有服务启动失败，所有服务均已成功运行。",
                              tool=80, self_s=95)])
        u = uout([("OS-基础信息/init系统/基础服务", 88, True)])
        cr = compose("失败服务", u, None,
                     [ok_result("systemctl list-units --state=failed", out)],
                     index=self.idx, client=c)
        self.assertFalse(any("证据无视" in n for n in cr.capability_notes))
        self.assertEqual(cr.self_score, 95)

    def test_b3_positive_claim_zero_output_flagged(self):
        # B3（v2.5）：输出"0 loaded units listed"却答"正在运行/已启用" → 反向对账（B49 案例）
        out = "  UNIT LOAD ACTIVE SUB DESCRIPTION\n\n0 loaded units listed.\n"
        c = FakeClient([cjson(analysis="auditd 状态已查明，正在归纳结论",
                              answer="系统中启用了auditd审计服务，可以看到auditd服务正在运行。",
                              tool=80, self_s=95)])
        u = uout([("OS-基础信息/init系统/基础服务", 88, True)])
        cr = compose("auditd 状态", u, None,
                     [ok_result("systemctl list-units --state=running auditd.service", out)],
                     index=self.idx, client=c)
        self.assertTrue(any("相反" in n for n in cr.capability_notes))
        self.assertLessEqual(cr.self_score, 55)

    def test_b3_positive_count_zero_output_flagged(self):
        # B3（v2.5）：grep -c 单值 0 输出却答"有 N 个"（C24 案例形态）
        c = FakeClient([cjson(analysis="failed 计数已查明，正在归纳结论",
                              answer="系统中有2个服务启动失败，具体信息如下：",
                              tool=80, self_s=95)])
        u = uout([("OS-基础信息/init系统/基础服务", 88, True)])
        cr = compose("失败服务", u, None,
                     [ok_result("systemctl list-units --type=service | grep -c failed", "0\n")],
                     index=self.idx, client=c)
        self.assertTrue(any("相反" in n for n in cr.capability_notes))

    def test_b3_positive_claim_real_output_not_flagged(self):
        # B3 反例：输出有实质内容，肯定结论合法
        c = FakeClient([cjson(analysis="running 服务已列出，正在归纳结论",
                              answer="当前有 3 个服务正在运行，包括 dbus 和 NetworkManager。",
                              tool=80, self_s=95)])
        u = uout([("OS-基础信息/init系统/基础服务", 88, True)])
        cr = compose("运行服务", u, None,
                     [ok_result("systemctl list-units --state=running",
                                "dbus.service loaded active running\n"
                                "NetworkManager.service loaded active running\n"
                                "ollama.service loaded active running")],
                     index=self.idx, client=c)
        self.assertFalse(any("相反" in n for n in cr.capability_notes))
        self.assertEqual(cr.self_score, 95)

    def test_b4_fabricated_cmds_flagged(self):
        # B4（v2.5）：answer 引用"命令/输出"框架却提及未执行的命令（B33 案例）
        c = FakeClient([cjson(analysis="ps 与 uptime 已执行，正在归纳进程总数",
                              answer="当前系统进程总数为353个。由于`ps aux --sort=-%cpu | head -n 5`命令"
                                     "没有显示具体进程信息，uptime 命令未输出任何结果。",
                              tool=80, self_s=95)])
        u = uout([("health-系统健康/资源占用", 88, True)])
        cr = compose("进程总数", u, None,
                     [ok_result("ps -e --no-headers | wc -l", "353\n")],
                     index=self.idx, client=c)
        fab = [n for n in cr.capability_notes if "虚构执行" in n]
        self.assertTrue(fab)
        self.assertIn("uptime", fab[0])  # ps 与执行清单同 bin（ps -e|wc）不判；head/sort/uptime 为虚构管线
        self.assertLessEqual(cr.self_score, 55)

    def test_b4_suggestion_not_flagged(self):
        # B4 反例：建议语境（"建议使用 nslookup"）不判虚构（C14 案例）
        c = FakeClient([cjson(analysis="系统服务列表已获取，DNS 需另查",
                              answer="当前无法确定 DNS 服务器。建议使用其他工具如 nslookup 来查询确认。",
                              tool=80, self_s=95)])
        u = uout([("OS-基础信息/init系统/基础服务", 88, True)])
        cr = compose("DNS", u, None,
                     [ok_result("systemctl list-units --type=service",
                                "dbus.service loaded active running")],
                     index=self.idx, client=c)
        self.assertFalse(any("虚构执行" in n for n in cr.capability_notes))

    def test_q5_bare_number_with_suffix_exempt(self):
        # Q5（v2.5 验收红线）：输出裸数字 4725844 ↔ 回答"4725844 KB"——精确等值豁免（C9 案例）
        c = FakeClient([cjson(analysis="ps aux 已按内存排序，正在归纳占用最大进程",
                              answer="ollama 占用内存 4725844 KB（约 4.7 GiB），为当前最大内存占用进程。",
                              tool=80, self_s=95)])
        u = uout([("health-系统健康/资源占用", 88, True)])
        cr = compose("最占内存", u, None,
                     [ok_result("ps aux --sort=-%mem | head -n 5",
                                "aing 59479 5.0 29.2 4725844 4725844 ? Sl 09:00 12:00 "
                                "/usr/lib/ollama/llama-server")],
                     index=self.idx, client=c)
        self.assertFalse(any("4725844" in n for n in cr.capability_notes))

    def test_r1_cmd_arg_words_not_fabricated(self):
        # R1（第七批）：执行命令的参数/子命令词（mountpoint/sh）不算虚构
        c = FakeClient([cjson(analysis="findmnt 已执行，正在归纳挂载选项",
                              answer="挂载选项为 rw,noatime（findmnt --mountpoint=/ 的输出）；"
                                     "du -sh 的口径另行核对。",
                              tool=80, self_s=95)])
        u = uout([("bootup-系统启动/05-init阶段/分区挂载", 88, True)])
        cr = compose("挂载选项", u, None,
                     [ok_result("findmnt --mountpoint=/", "/ /dev/sda3 ext4 rw,noatime"),
                      ok_result("du -sh /var/log", "324M\t/var/log")],
                     index=self.idx, client=c)
        self.assertFalse(any("虚构执行" in n for n in cr.capability_notes))

    def test_r1_output_quoted_words_not_fabricated(self):
        # R1 伴生：引用输出内容词（x86_64 来自 lscpu 输出）不算虚构
        c = FakeClient([cjson(analysis="lscpu 已执行，正在归纳架构结论",
                              answer="系统的架构是 x86_64（lscpu 输出明示）。",
                              tool=80, self_s=95)])
        u = uout([("floor-底层不变/硬件/cpu", 88, True)])
        cr = compose("架构", u, None,
                     [ok_result("lscpu", "架构：  x86_64\nCPU 运行模式：  32-bit, 64-bit")],
                     index=self.idx, client=c)
        self.assertFalse(any("虚构执行" in n for n in cr.capability_notes))

    def test_r2_count_mismatch_flagged(self):
        # R2（第七批）：答"共有 14 个"而 grep enabled 清单 29 行 → 计数对账注记（B24 案例）
        out = "\n".join(f"unit{i}.service    enabled    enabled" for i in range(29))
        c = FakeClient([cjson(analysis="enabled 状态已查明，正在归纳计数",
                              answer="当前处于 enabled 状态的 systemd 服务共有 14 个。",
                              tool=80, self_s=95)])
        u = uout([("OS-基础信息/init系统/基础服务", 88, True)])
        cr = compose("enabled 服务数", u, None,
                     [ok_result("systemctl list-unit-files | grep enabled", out)],
                     index=self.idx, client=c)
        self.assertTrue(any("计数" in n and "14" in n for n in cr.capability_notes))
        self.assertEqual(cr.self_score, 95)  # R2 首版只注记不压分

    def test_r2_count_match_not_flagged(self):
        # R2 反例：答 14 个与 unit 清单 14 行一致 → 不注记（B25 治愈形态）
        out = "\n".join(f"svc{i}.service loaded active running" for i in range(14))
        c = FakeClient([cjson(analysis="running 服务已列出，正在归纳计数",
                              answer="当前处于 running 状态的 systemd 服务共有 14 个。",
                              tool=80, self_s=95)])
        u = uout([("OS-基础信息/init系统/基础服务", 88, True)])
        cr = compose("running 服务数", u, None,
                     [ok_result("systemctl list-units --state=running", out)],
                     index=self.idx, client=c)
        self.assertFalse(any("计数" in n for n in cr.capability_notes))

    def test_r4_bare_byte_conversion_exempt(self):
        # R4（第七批）：free -b 裸字节 10287697920 → "10.29G" 大比例换算豁免（A3 案例）
        c = FakeClient([cjson(analysis="free -b 已获取内存字节数，正在换算归纳",
                              answer="MemAvailable 为 10287697920 字节（约 10.29G）。",
                              tool=80, self_s=95)])
        u = uout([("health-系统健康/资源占用", 88, True)])
        cr = compose("内存", u, None,
                     [ok_result("free -b", "内存：  16562909184  8528000000  10287697920")],
                     index=self.idx, client=c)
        self.assertFalse(any("10.29" in n for n in cr.capability_notes))

    def test_r5_cidr_not_flagged(self):
        # R5（第七批）：0.0.0.0/0 默认路由通用表示不拆段判幻觉（B44 案例）
        c = FakeClient([cjson(analysis="路由表已获取，正在归纳条目",
                              answer="默认路由目的地址为 0.0.0.0/0，下一跳 192.168.1.1。",
                              tool=80, self_s=95)])
        u = uout([("net-网络/基础配置", 88, True)])
        cr = compose("路由表", u, None,
                     [ok_result("ip route", "default via 192.168.1.1 dev wlo1\n"
                                "192.168.1.0/24 dev wlo1 proto kernel scope link")],
                     index=self.idx, client=c)
        self.assertFalse(any("0.0" in n for n in cr.capability_notes))

    def test_r6_direction_mismatch_flagged(self):
        # R6（第七批）：journalctl 显示 Starting 装载成功 × 答"没有被启用" → 方向对账注记（B14 案例）
        c = FakeClient([cjson(analysis="nftables 状态已查明，正在归纳结论",
                              answer="当前系统中 nftables 服务没有被启用。",
                              tool=80, self_s=95)])
        u = uout([("safe-安全/防火墙", 88, True)])
        cr = compose("防火墙", u, None,
                     [ok_result("journalctl -b -u nftables-load",
                                "11月 22 08:06:35 zhentu systemd[1]: Starting Load nftables "
                                "firewall rules...\n11月 22 08:06:35 zhentu systemd[1]: "
                                "Finished Load nftables firewall rules.")],
                     index=self.idx, client=c)
        self.assertTrue(any("方向相反" in n for n in cr.capability_notes))

    def test_r6_no_start_mark_not_flagged(self):
        # R6 反例：输出无成功启动标记（kernel 日志）→ 否定结论合法
        c = FakeClient([cjson(analysis="NTP 状态已查明，正在归纳结论",
                              answer="当前系统的 NTP 服务未启动，时钟未同步。",
                              tool=80, self_s=95)])
        u = uout([("bootup-系统启动/05-init阶段/用户态基础配置", 88, True)])
        cr = compose("NTP", u, None,
                     [ok_result("journalctl -p 3 -b",
                                "11月 22 08:06:30 zhentu kernel: usbhid 1-7:1.2: couldn't find "
                                "an input interrupt endpoint")],
                     index=self.idx, client=c)
        self.assertFalse(any("方向相反" in n for n in cr.capability_notes))

    def test_p9_impossible_port_flagged(self):
        # P9：端口号 156220 > 65535 → 不可能值注记+压分（B27 案例）
        c = FakeClient([cjson(analysis="ss 已执行，正在归纳 SSH 监听端口",
                              answer="当前 SSH 服务监听的端口号为 156220。",
                              tool=80, self_s=95)])
        u = uout([("net-网络/端口与负载", 88, True)])
        cr = compose("SSH 端口", u, None,
                     [ok_result("ss -tlnp", "LISTEN 0 4096 127.0.0.1:11434 0.0.0.0:*")],
                     index=self.idx, client=c)
        self.assertTrue(any("65535" in n for n in cr.capability_notes))
        self.assertLessEqual(cr.self_score, 50)

    def test_p7_ip_segments_not_flagged(self):
        # P7：IP 整体在输出中时，其数字片段（111.62 等）不判幻觉（C6 案例）
        c = FakeClient([cjson(analysis="已核对连接对端，正在归纳外联情况",
                              answer="外联连接包括 111.62.185.151 与 34.107.243.93 等 HTTPS 端点。",
                              tool=80, self_s=95)])
        u = uout([("net-网络/端口与负载", 88, True)])
        cr = compose("外联", u, None,
                     [ok_result("ss -tun state established",
                                "tcp 0 0 192.168.1.4:45678 111.62.185.151:443\ntcp 0 0 192.168.1.4:45679 34.107.243.93:443")],
                     index=self.idx, client=c)
        self.assertFalse(any("疑似幻觉" in n for n in cr.capability_notes))

    def test_unit_suffix_variant_not_flagged(self):
        # P7 伴生（第四轮回归）：free 输出 5.5Gi ↔ 回答 5.5GiB —— 后缀变体不误报（C6 案例）
        c = FakeClient([cjson(analysis="free 与 uptime 已完成采样，正在归纳内存与负载",
                              answer="内存占用为 5.5GiB，可用 9GiB，负载 0.36 属正常范围。",
                              tool=80, self_s=95)])
        u = uout([("health-系统健康/资源占用", 88, True)])
        cr = compose("忙不忙", u, None,
                     [ok_result("free -h", "内存：  15Gi  5.5Gi  9.0Gi"),
                      ok_result("uptime", "up 23:39, load average: 0.36, 0.51, 0.30")],
                     index=self.idx, client=c)
        self.assertFalse(any("疑似幻觉" in n for n in cr.capability_notes))


class TestEvidencePhase1(unittest.TestCase):
    """T2-A 证据语义标注 + T3-A 工具分包络（2026-12-02 第一阶段：1201 三轮矛盾修复）。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        build_tree(self.root)
        self.idx = TreeIndex(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_classify_evidence(self):
        from mysysinfo.composer import _classify_evidence
        self.assertEqual(_classify_evidence(ok_result("free -h", "16Gi")), "data")
        # grep 零匹配 exit=1 输出 "0"：是数据不是错误（net-9 家族 B3 依赖此判读）
        grep_zero = ExecResult(cmd="grep -c '^Z' ps", purpose="僵尸", status="ok", exit_code=1, output="0\n")
        self.assertEqual(_classify_evidence(grep_zero), "data")
        # oneshot 服务 exit=3 状态行：是数据（net-25 案例）
        oneshot = ExecResult(cmd="systemctl status nftables-load", purpose="fw", status="ok",
                             exit_code=3, output="○ nftables-load.service - Load nftables firewall rules")
        self.assertEqual(_classify_evidence(oneshot), "data")
        # equery 畸形命令错误文本（pkg-11 案例）
        equery_err = ExecResult(cmd="equery list '*' -N --quiet", purpose="查", status="ok", exit_code=2,
                                output="!!! Module option -N not recognized\n!!! Default action for this module")
        self.assertEqual(_classify_evidence(equery_err), "error")
        cat_missing = ExecResult(cmd="cat /etc/nftables.conf", purpose="fw", status="ok", exit_code=1,
                                 output="cat: /etc/nftables.conf: 没有那个文件或目录")
        self.assertEqual(_classify_evidence(cat_missing), "error")
        dmesg_denied = ExecResult(cmd="dmesg", purpose="log", status="ok", exit_code=1,
                                  output="dmesg: 读取内核缓冲区失败: 不允许的操作")
        self.assertEqual(_classify_evidence(dmesg_denied), "error")
        empty_ok = ExecResult(cmd="getcap /", purpose="cap", status="ok", exit_code=0, output="")
        self.assertEqual(_classify_evidence(empty_ok), "empty")
        empty_fail = ExecResult(cmd="findmnt --fstab /mnt/backup", purpose="挂载", status="ok",
                                exit_code=1, output="")
        self.assertEqual(_classify_evidence(empty_fail), "error")
        self.assertEqual(_classify_evidence(
            ExecResult(cmd="dig x", purpose="dns", status="missing")), "notrun")
        self.assertEqual(_classify_evidence(
            ExecResult(cmd="nft list", purpose="fw", status="timeout")), "notrun")

    def test_classify_evidence_log_content_not_error(self):
        # 防误报红线：日志内容描述性错误（kernel: NVRM ... Failed to map）不算工具错误（bootup-1 案例）
        from mysysinfo.composer import _classify_evidence
        journal = ExecResult(cmd="journalctl -b --boot=all", purpose="日志", status="ok", exit_code=0,
                             output="11月 14 22:35:21 zhentu kernel: NVRM: nvAssertOkFailedNoLog: "
                                    "Assertion failed at...\n11月 14 22:35:21 zhentu kernel: "
                                    "mmuWalkMap: Failed to map VA Range 0x94...")
        self.assertEqual(_classify_evidence(journal), "data")

    def test_evidence_label(self):
        from mysysinfo.composer import _evidence_label
        self.assertIn("实测证据", _evidence_label(ok_result("free -h", "16Gi\ntotal")))
        err = ExecResult(cmd="equery x", purpose="查", status="ok", exit_code=2,
                         output="!!! Module option -N not recognized")
        self.assertIn("输出为错误信息", _evidence_label(err))
        trunc = ExecResult(cmd="seq 1 999999", purpose="大", status="ok", exit_code=0,
                           truncated=True, output="1 2 3")
        self.assertIn("输出已截断", _evidence_label(trunc))
        self.assertIn("未执行：missing", _evidence_label(
            ExecResult(cmd="dig x", purpose="dns", status="missing")))

    def test_tool_score_envelope(self):
        from mysysinfo.composer import _tool_score_envelope
        self.assertEqual(_tool_score_envelope([ok_result(), ok_result()]), 100)
        # pkg-11 形态：三条错误输出 → 包络 0（LLM 自评再高也被封死）
        errs = [ExecResult(cmd=f"equery x{i}", purpose="查", status="ok", exit_code=2,
                           output="!!! Module option -N not recognized") for i in range(3)]
        self.assertEqual(_tool_score_envelope(errs), 0)
        trunc = ExecResult(cmd="seq 1 999999", purpose="大", status="ok", exit_code=0,
                           truncated=True, output="1 2 3")
        self.assertEqual(_tool_score_envelope([trunc]), 50)
        self.assertEqual(_tool_score_envelope([ok_result(), trunc]), 75)
        self.assertEqual(_tool_score_envelope(
            [ExecResult(cmd="dig x", purpose="dns", status="missing")]), 0)

    def test_build_user_c_contains_labels(self):
        from mysysinfo.composer import build_user_c
        results = [
            ok_result("free -h", "16Gi"),
            ExecResult(cmd="equery x", purpose="查", status="ok", exit_code=2,
                       output="!!! Module option -N not recognized"),
            ExecResult(cmd="dig x", purpose="dns", status="missing"),
        ]
        user = build_user_c("内存", uout([("health-系统健康/资源占用", 88, True)]), None,
                            results, self.idx)
        self.assertIn("[实测证据，exit=0]", user)
        self.assertIn("[输出为错误信息，非实测数据，exit=2]", user)
        self.assertIn("[未执行：missing]", user)
        self.assertIn("证据语义标注", user)

    def test_system_c_contains_arbitration_rules(self):
        from mysysinfo.composer import SYSTEM_C
        self.assertIn("信源优先级", SYSTEM_C)
        self.assertIn("输出为错误信息", SYSTEM_C)
        self.assertIn("截断窗口内未见某对象≠该对象不存在", SYSTEM_C)

    def test_compose_envelope_caps_llm_tool_score(self):
        # T3-A（pkg-11 轮3 形态）：三条 exit=2 错误输出，LLM 自评 tool=100 → 封顶 0 + 注记
        errs = [ExecResult(cmd=f"equery x{i}", purpose="查", status="ok", exit_code=2,
                           output="!!! Module option -N not recognized\n!!! Default action")
                for i in range(3)]
        c = FakeClient([cjson(tool=100, self_s=95)])
        cr = compose("装了多少软件", uout([("pkg-软件信息/已装清单", 90, True)]), None,
                     errs, index=self.idx, client=c)
        self.assertEqual(cr.tool_score, 0)
        self.assertTrue(any("封顶" in n for n in cr.capability_notes))

    def test_compose_envelope_keeps_sourced_score(self):
        # 反例：全部产出有效数据（net-9 形态）→ 包络 100，不封顶、无注记
        c = FakeClient([cjson(tool=85, self_s=90)])
        cr = compose("内存", uout([("health-系统健康/资源占用", 88, True)]), None,
                     [ok_result(), ok_result("uptime", "load 0.36")],
                     index=self.idx, client=c)
        self.assertEqual(cr.tool_score, 85)
        self.assertFalse(any("封顶" in n for n in cr.capability_notes))

    def test_reference_injection_uses_refined(self):
        # T1-A（第三阶段）：超龄快照不进 prompt，再验证命令保留（BUG-001 防线）
        from datetime import date, timedelta
        stale = (date.today() - timedelta(days=30)).isoformat()
        (self.root / "health-系统健康" / "资源占用").mkdir(parents=True, exist_ok=True)
        (self.root / "health-系统健康" / "资源占用" / "README.md").write_text(
            f"# 资源占用\n\n验证：{stale}\n\n## 历史实测（快照，勿作现状）\n\n"
            f"快照日期：{stale}\n再验证命令：free -h\n\n- 当时内存可用 71%，socket 854 个\n\n"
            f"## 通用知识\n\n- 查内存用 free\n", encoding="utf-8")
        idx = TreeIndex(self.root)
        c = FakeClient([cjson()])
        compose("内存", uout([("health-系统健康/资源占用", 88, True)]), None,
                [ok_result("free -h", "15Gi total")], index=idx, client=c)
        user = c.last_kwargs["messages"][1]["content"]
        self.assertNotIn("854", user)          # 快照数值不注入
        self.assertIn("free -h", user)         # 再验证命令保留
        self.assertIn("查内存用 free", user)   # 通用知识保留

    def test_degraded_tool_score_uses_envelope(self):
        # 降级路径与包络对齐：错误输出不再按 status=ok 计满分
        c = FakeClient([RuntimeError("x"), RuntimeError("x"), RuntimeError("x")])
        errs = [ExecResult(cmd="equery x", purpose="查", status="ok", exit_code=2,
                           output="!!! Module option -N not recognized")]
        cr = compose("装了多少软件", uout([("pkg-软件信息/已装清单", 90, True)]), None,
                     errs, index=self.idx, client=c)
        self.assertTrue(cr.degraded)
        self.assertEqual(cr.tool_score, 0)


class TestConflictRewritePhase2(unittest.TestCase):
    """T3-C 实体/归属钩子 + T2-B 硬冲突重写与兜底（2026-12-02 第二阶段）。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        build_tree(self.root)
        self.idx = TreeIndex(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_unsourced_entities_flagged(self):
        # BUG-002 形态：answer 提及输出中不存在的 ollama.service / nftables-load.service
        c = FakeClient([cjson(analysis="failed 状态已归纳，正在组织结论",
                              answer="开机有 2 个服务处于失败状态：ollama.service 与 nftables-load.service 均失败。")])
        u = uout([("OS-基础信息/init系统/基础服务", 88, True)])
        out = "  UNIT LOAD ACTIVE SUB DESCRIPTION\n\n0 loaded units listed.\n"
        cr = compose("失败服务", u, None,
                     [ok_result("systemctl list-units --state=failed", out)], index=self.idx, client=c)
        self.assertTrue(any("实体名" in n for n in cr.capability_notes))
        self.assertLessEqual(cr.self_score, 55)

    def test_entities_from_output_not_flagged(self):
        # 反例：answer 引用的 dbus.service 见于输出 → 不注记
        c = FakeClient([cjson(analysis="running 服务已归纳，正在组织结论",
                              answer="当前 dbus.service 正在运行。")])
        u = uout([("OS-基础信息/init系统/基础服务", 88, True)])
        cr = compose("运行服务", u, None,
                     [ok_result("systemctl list-units --state=running",
                                "dbus.service loaded active running")], index=self.idx, client=c)
        self.assertFalse(any("实体名" in n for n in cr.capability_notes))

    def test_attribution_without_tools_flagged(self):
        # BUG-008/009 形态（safe-3 轮2）：零工具 + "经过检查"
        c = FakeClient([cjson(analysis="依据参考知识与判定树作答",
                              answer="经过检查，系统中没有出现基线之外的新 setuid 文件，所有关键路径均无异常变化。",
                              tool=0, self_s=95)])
        u = uout([("safe-安全/防篡改", 85, True)])
        cr = compose("有新 setuid 文件吗", u, None, [], index=self.idx, client=c)
        self.assertFalse(cr.tool_mode)
        self.assertTrue(any("执行归属" in n for n in cr.capability_notes))
        self.assertLessEqual(cr.self_score, 40)

    def test_attribution_history_record_cited_flagged(self):
        # 1202 终验补充：零工具 + "根据历史实测记录"（快照已丢弃，引用无出处）→ 同判编造归属
        c = FakeClient([cjson(analysis="依据参考知识与判定知识作答，快照区已隔离",
                              answer="根据参考知识和历史实测记录，系统中并未发现基线之外的新 setuid 文件。",
                              tool=0, self_s=95)])
        u = uout([("safe-安全/防篡改", 85, True)])
        cr = compose("有新 setuid 文件吗", u, None, [], index=self.idx, client=c)
        self.assertTrue(any("执行归属" in n for n in cr.capability_notes))
        self.assertLessEqual(cr.self_score, 40)

    def test_hard_conflict_triggers_rewrite(self):
        # T2-B：第一版与"0 loaded units"冲突，第二版干净 → 采用重写稿、不降级
        zero_out = "  UNIT LOAD ACTIVE SUB DESCRIPTION\n\n0 loaded units listed.\n"
        c = FakeClient([
            cjson(analysis="failed 状态已归纳，正在组织结论",
                  answer="开机启动过程中共有 2 个服务处于失败状态，需要进一步排查处理。"),
            cjson(analysis="failed 状态已重核对，以实测为准",
                  answer="开机过程没有服务失败：systemctl list-units --state=failed 明示 0 loaded units listed。"),
        ])
        u = uout([("OS-基础信息/init系统/基础服务", 88, True)])
        cr = compose("失败服务", u, None,
                     [ok_result("systemctl list-units --state=failed", zero_out)],
                     index=self.idx, client=c)
        self.assertEqual(c.calls, 2)
        self.assertFalse(cr.degraded)
        self.assertIn("没有服务失败", cr.reply)
        self.assertTrue(any("重写" in n for n in cr.capability_notes))

    def test_rewrite_still_conflicting_falls_back(self):
        # T2-B 兜底：重写稿仍冲突 → 降级为逐命令实测摘要（bootup-22 终局形态）
        zero_out = "  UNIT LOAD ACTIVE SUB DESCRIPTION\n\n0 loaded units listed.\n"
        c = FakeClient([
            cjson(analysis="failed 状态已归纳，正在组织结论",
                  answer="开机启动过程中共有 2 个服务处于失败状态，需要进一步排查处理。"),
            cjson(analysis="重核对后维持原结论，未按对账反馈修正",
                  answer="确实有 2 个服务失败，分别是 ollama.service 与 nftables-load.service。"),
        ])
        u = uout([("OS-基础信息/init系统/基础服务", 88, True)])
        cr = compose("失败服务", u, None,
                     [ok_result("systemctl list-units --state=failed", zero_out)],
                     index=self.idx, client=c)
        self.assertEqual(c.calls, 2)
        self.assertTrue(cr.degraded)
        self.assertIn("0 loaded units", cr.reply)  # 诚实摘要含原始输出
        self.assertTrue(any("冲突" in n for n in cr.capability_notes))
        self.assertLessEqual(cr.self_score, 40)

    def test_rewrite_unavailable_keeps_original(self):
        # 重写不可得（传输失败）→ 保留原稿，交由评分钩子压分（既有 B3 行为不变）
        zero_out = "  UNIT LOAD ACTIVE SUB DESCRIPTION\n\n0 loaded units listed.\n"
        c = FakeClient([
            cjson(analysis="failed 状态已归纳，正在组织结论",
                  answer="开机启动过程中共有 2 个服务处于失败状态，需要进一步排查处理。"),
            RuntimeError("down"), RuntimeError("down"), RuntimeError("down"),
        ])
        u = uout([("OS-基础信息/init系统/基础服务", 88, True)])
        cr = compose("失败服务", u, None,
                     [ok_result("systemctl list-units --state=failed", zero_out)],
                     index=self.idx, client=c)
        self.assertFalse(cr.degraded)
        self.assertIn("有 2 个服务", cr.reply)
        self.assertTrue(any("相反" in n for n in cr.capability_notes))
        self.assertLessEqual(cr.self_score, 40)


class TestFixRound1205(unittest.TestCase):
    """1202 终验后修复轮（2026-12-05）：组织降级回归 + T2-C 收窄 + T5 行数移除。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        build_tree(self.root)
        self.idx = TreeIndex(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_degenerate_honest_zero_tool_score_ok(self):
        # 组织降级回归根因：诚实 tool_score=0 不再判退化（原检查致降级率 5%→18%）
        from mysysinfo.composer import _degenerate, COut
        out = COut(analysis="", answer="本次未能获取实测数据，命令均为错误输出，无法统计软件包数量。",
                   tool_score=0, self_score=70)
        self.assertFalse(_degenerate(out, True))

    def test_degenerate_short_answer_still_rejected(self):
        from mysysinfo.composer import _degenerate, COut
        out = COut(analysis="完整分析内容", answer="CPU:", tool_score=0, self_score=70)
        self.assertTrue(_degenerate(out, True))

    def test_compose_keeps_honest_zero_tool_score_answer(self):
        # pkg-11 形态 + LLM 诚实报 tool=0：答案保留、不再组织降级
        errs = [ExecResult(cmd=f"equery x{i}", purpose="查", status="ok", exit_code=2,
                           output="!!! Module option -N not recognized\n!!! Default action")
                for i in range(3)]
        c = FakeClient([cjson(analysis="三条命令均为错误输出，无有效数据",
                              answer="本次未能获取实测数据：equery 命令输出均为错误信息，无法统计已安装软件包数量。",
                              tool=0, self_s=70)])
        cr = compose("装了多少软件", uout([("pkg-软件信息/已装清单", 90, True)]), None,
                     errs, index=self.idx, client=c)
        self.assertFalse(cr.degraded)
        self.assertIn("未能获取实测数据", cr.reply)
        self.assertEqual(cr.tool_score, 0)  # 包络 0（诚实），不再触发降级

    def test_negative_vs_errorlog_flagged(self):
        # health-12/BUG-010 形态：答"没有发现明显的报错"× journalctl -p 3 返回 3+ 行
        from mysysinfo.composer import _negative_vs_errorlog
        out = "\n".join([
            "11月 22 08:06:30 zhentu kernel: usbhid 1-7:1.2: couldn't find an input interrupt endpoint",
            "11月 22 08:06:31 zhentu sddm-helper[1380]: gkr-pam: unable to locate daemon control file",
            "11月 22 08:06:48 zhentu systemd-coredump[4220]: elfutils disabled, parsing ELF objects",
        ])
        res = [ok_result("journalctl -p 3 -b", out)]
        self.assertIsNotNone(_negative_vs_errorlog("最近的日志中没有发现明显的系统报错或警告信息。", res))
        # 诚实"未获取到"不判（可用性陈述 ≠ 否定性结论）
        self.assertIsNone(_negative_vs_errorlog("本次未获取到报错信息，命令执行失败。", res))

    def test_negative_vs_errorlog_in_hard_conflicts(self):
        from mysysinfo.composer import _hard_conflicts
        out = "\n".join([
            "11月 22 08:06:30 zhentu kernel: usbhid 1-7:1.2: couldn't find an input interrupt endpoint",
            "11月 22 08:06:31 zhentu sddm-helper[1380]: gkr-pam: unable to locate daemon control file",
            "11月 22 08:06:48 zhentu systemd-coredump[4220]: elfutils disabled, parsing ELF objects",
        ])
        res = [ok_result("journalctl -p 3 -b", out)]
        conflicts = _hard_conflicts("最近的日志中没有发现明显的系统报错或警告信息。", "分析",
                                    "最近有什么报错", res)
        self.assertTrue(any("错误级记录" in x for x in conflicts))

    def test_errorlog_conflict_triggers_rewrite(self):
        # T2-C 接入重写：第一版"无报错"，重写版如实列举 → 采用重写稿
        out = "\n".join([
            "11月 22 08:06:30 zhentu kernel: usbhid 1-7:1.2: couldn't find an input interrupt endpoint",
            "11月 22 08:06:31 zhentu sddm-helper[1380]: gkr-pam: unable to locate daemon control file",
            "11月 22 08:06:48 zhentu systemd-coredump[4220]: elfutils disabled, parsing ELF objects",
        ])
        c = FakeClient([
            cjson(analysis="日志已归纳，正在组织结论",
                  answer="最近的日志中没有发现明显的系统报错或警告信息，系统运行平稳。"),
            cjson(analysis="以实测为准重新归纳错误级记录",
                  answer="最近存在错误级日志记录，包括 usbhid 输入中断端点警告、sddm-helper 的 gkr-pam 控制文件缺失等条目。"),
        ])
        cr = compose("最近有什么报错", uout([("health-系统健康/日志与报错", 88, True)]), None,
                     [ok_result("journalctl -p 3 -b", out)], index=self.idx, client=c)
        self.assertEqual(c.calls, 2)
        self.assertFalse(cr.degraded)
        self.assertIn("错误级日志记录", cr.reply)
        self.assertTrue(any("重写" in n for n in cr.capability_notes))

    def test_direction_mismatch_covers_load(self):
        # net-25/BUG-005 形态："未被加载" × journalctl Starting Load 记录
        from mysysinfo.composer import _direction_mismatch
        out = ("11月 22 08:06:35 zhentu systemd[1]: Starting Load nftables firewall rules...\n"
               "11月 22 08:06:35 zhentu systemd[1]: Finished Load nftables firewall rules.")
        res = [ok_result("journalctl -b -u nftables-load", out)]
        self.assertIsNotNone(_direction_mismatch("当前系统中nftables规则尚未装载，防火墙未生效。", res))

    def test_label_and_tally_no_line_counts(self):
        # T5：行数不再进入 prompt（18/301 幻觉喂食管拆除）
        from mysysinfo.composer import _evidence_label, build_user_c
        lab = _evidence_label(ok_result("free -h", "a\nb\nc"))
        self.assertNotIn("行", lab)
        user = build_user_c("内存", uout([("health-系统健康/资源占用", 88, True)]), None,
                            [ok_result("free -h", "16Gi")], self.idx)
        self.assertNotIn("非空输出", user)

    def test_knowstate_conclusion_flagged(self):
        # 1203 终验补充：0c/0z 知识模式给出运行态存在性结论（safe-3 轮1 形态）
        c = FakeClient([cjson(analysis="依据参考知识作答，快照已隔离不引用",
                              answer="根据参考知识，系统中没有基线之外的新 setuid 文件，整体完整性与历史基线一致。",
                              tool=0, self_s=95)])
        cr = compose("有新 setuid 文件吗", uout([("safe-安全/防篡改", 85, True)]), None,
                     [], index=self.idx, client=c)
        self.assertTrue(any("存在性结论" in n for n in cr.capability_notes))
        self.assertLessEqual(cr.self_score, 40)

    def test_knowstate_honest_unavailability_not_flagged(self):
        # 反例：可用性陈述（"没有找到相关数据以确定"——safe-16 诚实形态）不命中
        c = FakeClient([cjson(analysis="依据参考知识作答，无实测可用",
                              answer="本次未获取到具体文件的安装情况和归属信息。没有找到相关数据以确定该文件的来源，建议使用 qfile 查询。",
                              tool=0, self_s=80)])
        cr = compose("文件哪来的", uout([("safe-安全/防篡改", 85, True)]), None,
                     [], index=self.idx, client=c)
        self.assertFalse(any("存在性结论" in n for n in cr.capability_notes))

    def test_impossible_port_star_listing_form(self):
        # 1203 终验补充：ss 队列值被当端口（safe-26 轮2"*:2641708"形态）
        from mysysinfo.composer import _impossible_port
        self.assertEqual(_impossible_port("正在监听的端口：- *:2641708 (未知服务)"), "2641708")
        self.assertIsNone(_impossible_port("监听 *:11434 与 127.0.0.1:22 端口"))  # 合法端口不误报
        self.assertEqual(_impossible_port("当前 SSH 服务监听的端口号为 156220。"), "156220")

    def test_system_c_oneshot_semantics(self):
        from mysysinfo.composer import SYSTEM_C
        self.assertIn("oneshot", SYSTEM_C)
        self.assertIn("inactive (dead)", SYSTEM_C)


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
