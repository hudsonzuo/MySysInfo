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
