import tempfile
import unittest
from pathlib import Path

from test_llm import FakeClient
from test_treeindex import build_tree

from mysysinfo.planner import (S2Pick, _assemble_field_choices,
                               _build_s2_format_schema, plan, readme_command_lines)
from mysysinfo.treeindex import TreeIndex
from mysysinfo.understanding import PathScore


def pjson(cmds):
    items = ",".join(f'{{"cmd_line":"{c}","purpose":"{p}"}}' for c, p in cmds)
    return f'{{"picks":[{items}]}}'


class TestPlan(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        build_tree(self.root)
        self.idx = TreeIndex(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_ok_and_blocked_mixed(self):
        c = FakeClient([pjson([("free -h", "内存"), ("rm -rf /tmp/x", "清理")]), '{"picks":[]}'])
        res = plan("内存占用", self.idx, [PathScore(path="net-网络/通达检查", conformity=90, leaf=True)], client=c)
        self.assertEqual(len(res.commands), 1)
        self.assertEqual(res.commands[0].cmd, "free -h")
        self.assertEqual(res.commands[0].source_path, "net-网络/通达检查")
        self.assertEqual(len(res.blocked), 1)
        self.assertEqual(res.blocked[0][0], "rm -rf /tmp/x")

    def test_prompt_contains_readme_and_question(self):
        class Cap(FakeClient):
            s1_user = ""
            def chat(self, **kw):
                if "主体规划" in kw["messages"][0]["content"]:
                    self.s1_user = kw["messages"][1]["content"]
                return super().chat(**kw)

        c = Cap([pjson([("ping -c1 192.168.1.1", "网关")]), '{"picks":[]}'])
        plan("网络通不通", self.idx, [PathScore(path="net-网络/通达检查", conformity=90, leaf=True)], client=c)
        self.assertIn("网络通不通", c.s1_user)
        self.assertIn("通达检查", c.s1_user)
        self.assertIn("运行环境", c.s1_user)

    def test_non_leaf_path_skipped(self):
        c = FakeClient([])
        res = plan("网络概况", self.idx, [PathScore(path="net-网络", conformity=90, leaf=False)], client=c)
        self.assertEqual(res.commands, [])
        self.assertEqual(c.calls, 0)

    def test_contract_reject_pick_blocked(self):
        c = FakeClient([pjson([("echo $(rm -rf /tmp/x)", "替换体")])])
        res = plan("测试", self.idx, [PathScore(path="net-网络/通达检查", conformity=90, leaf=True)], client=c)
        self.assertEqual(res.commands, [])
        self.assertIn("契约外语法", res.blocked[0][1])

    def test_compound_pick_splits_tools(self):
        c = FakeClient([pjson([("ip link show wlo1 && ip addr show wlo1", "链路")])])
        res = plan("网络", self.idx, [PathScore(path="net-网络/通达检查", conformity=90, leaf=True)], client=c)
        self.assertEqual([x.cmd for x in res.commands],
                         ["ip link show wlo1", "ip addr show wlo1"])

    def test_source_marking(self):
        readme = (self.root / "net-网络" / "通达检查" / "README.md")
        readme.write_text("# 通达检查\n用法：`ping -c1 192.168.1.1`\n", encoding="utf-8")
        c = FakeClient([pjson([("ping -c1 192.168.1.1", "网关"),
                               ("tracepath 192.168.1.1", "路径")])])
        res = plan("网络通不通", TreeIndex(self.root),
                   [PathScore(path="net-网络/通达检查", conformity=90, leaf=True)], client=c)
        by_cmd = {x.cmd: x.source for x in res.commands}
        self.assertEqual(by_cmd.get("ping -c1 192.168.1.1"), "readme")
        self.assertEqual(by_cmd.get("tracepath 192.168.1.1"), "self")

    def test_candidate_menu_in_prompt(self):
        (self.root / "net-网络" / "通达检查" / "README.md").write_text(
            "# 通达检查\n用法：`ping -c1 192.168.1.1`\n", encoding="utf-8")

        class Cap(FakeClient):
            s1_user = ""
            def chat(self, **kw):
                if "主体规划" in kw["messages"][0]["content"]:
                    self.s1_user = kw["messages"][1]["content"]
                return super().chat(**kw)

        c = Cap([pjson([("ping -c1 192.168.1.1", "网关")]), '{"picks":[]}'])
        plan("网络通不通", TreeIndex(self.root),
             [PathScore(path="net-网络/通达检查", conformity=90, leaf=True)], client=c)
        self.assertIn("候选命令清单", c.s1_user)
        self.assertIn("ping -c1 192.168.1.1", c.s1_user)

    def _write_readme(self, text):
        f = self.root / "net-网络" / "通达检查" / "README.md"
        f.write_text(text, encoding="utf-8")
        return TreeIndex(self.root)

    def _plan_one(self, idx, line, question="测试"):
        c = FakeClient([pjson([(line, "测试")]), '{"picks":[]}'])
        return plan(question, idx, [PathScore(path="net-网络/通达检查", conformity=90, leaf=True)], client=c)

    def test_fidelity_iw_incident_falls_back_to_curated(self):
        idx = self._write_readme("# t\n用法：`iw dev wlo1 link`\n")
        res = self._plan_one(idx, "iw dev wlo1 link | grep Signal")
        self.assertEqual([x.cmd for x in res.commands], ["iw dev wlo1 link"])
        self.assertEqual(res.commands[0].source, "readme")
        self.assertEqual(res.blocked, [])

    def test_fidelity_aide_incident_falls_back_to_curated(self):
        idx = self._write_readme("# t\n用法：`aide --check`\n")
        res = self._plan_one(idx, "aide --check /")
        self.assertEqual([x.cmd for x in res.commands], ["aide --check"])
        self.assertEqual(res.blocked, [])

    def test_fidelity_example_value_incident(self):
        idx = self._write_readme("# t\n本机地址 192.168.1.4（实测）。用法：`tracepath 8.8.8.8`\n")
        res = self._plan_one(idx, "ip addr show wlo1 | grep 192.168.1.4")
        self.assertEqual(res.commands, [])
        self.assertIn("示例值照抄", res.blocked[0][1])

    def test_fidelity_legit_self_passes(self):
        idx = self._write_readme("# t\n用法：`tracepath 8.8.8.8`\n")
        res = self._plan_one(idx, "uname -a")
        self.assertEqual([x.cmd for x in res.commands], ["uname -a"])
        self.assertEqual(res.commands[0].source, "self")

    def test_fidelity_bare_candidate_keeps_s1_args(self):
        # P0：候选是裸命令（sysctl）→ S1 加参数是填空 → 保留 S1
        idx = self._write_readme("# t\n用法：`sysctl`\n")
        res = self._plan_one(idx, "sysctl vm.swappiness", question="vm.swappiness 的当前值")
        self.assertEqual([x.cmd for x in res.commands], ["sysctl vm.swappiness"])

    def test_fidelity_complete_candidate_falls_back(self):
        # P0：候选已有参数（aide --check）→ S1 加 / 是画蛇添足 → 回落候选
        idx = self._write_readme("# t\n用法：`aide --check`\n")
        res = self._plan_one(idx, "aide --check /")
        self.assertEqual([x.cmd for x in res.commands], ["aide --check"])

    def test_f1_bare_command_replaced_by_parametrized_candidate(self):
        # F1：S1 输出裸 ip，候选有 ip -br addr → 机械替换为带参版
        idx = self._write_readme("# t\n用法：`ip -br addr`\n")
        res = self._plan_one(idx, "ip")
        self.assertEqual([x.cmd for x in res.commands], ["ip -br addr"])

    def test_f1_bare_command_no_parametrized_candidate_kept(self):
        # F1：S1 输出裸 lsblk，候选也只有裸 lsblk → 保持原样（lsblk 无参可用）
        idx = self._write_readme("# t\n用法：`lsblk`\n")
        res = self._plan_one(idx, "lsblk")
        self.assertEqual([x.cmd for x in res.commands], ["lsblk"])

    def test_fidelity_readme_source_always_passes(self):
        idx = self._write_readme("# t\n用法：`ping -c1 192.168.1.1`\n")
        res = self._plan_one(idx, "ping -c1 192.168.1.1")
        self.assertEqual([x.cmd for x in res.commands], ["ping -c1 192.168.1.1"])
        self.assertEqual(res.commands[0].source, "readme")

    def test_readme_candidates_three_forms(self):
        readme = (
            "# t\n\n用法：`free -h`\n\n"
            "```\njournalctl -p 3 -b   # error及以上\njournalctl -u <unit>\n```\n\n"
            "    df -h /            # 根分区\n"
            "    systemctl restart systemd-journald\n"
        )
        cands = {c: ctx for c, ctx in readme_command_lines(readme)}
        self.assertIn("free -h", cands)
        self.assertIn("journalctl -p 3 -b", cands)
        self.assertIn("journalctl -u <unit>", cands)
        self.assertIn("df -h /", cands)
        self.assertNotIn("systemctl restart systemd-journald", cands)
        for c in cands:
            self.assertNotIn("#", c)

    def test_candidate_context_annotation(self):
        readme = (
            "# t\n\n"
            "- 蓝牙：`systemctl status bluetooth` + `bluetoothctl show`；打印：`systemctl status cups`\n"
        )
        cands = dict(readme_command_lines(readme))
        self.assertIn("蓝牙", cands.get("systemctl status bluetooth", ""))
        self.assertIn("打印", cands.get("systemctl status cups", ""))
        self.assertNotIn("蓝牙", cands.get("systemctl status cups", ""))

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
        # v2.4：S1 首轮规划上限 PLAN_CAP=3（原 MAX=5 时的 4/5 预期同步下调）
        many = [
            ("free -h", "p1"), ("df -h /", "p2"), ("uname -r", "p3"), ("uptime", "p4"),
            ("whoami", "p5"), ("date", "p6"), ("id", "p7"),
        ]
        c = FakeClient([pjson(many)])
        res = plan("系统信息", self.idx, [PathScore(path="net-网络/通达检查", conformity=90, leaf=True)], client=c)
        self.assertEqual(len(res.commands), 3)

        paths = [PathScore(path="net-网络/通达检查", conformity=90, leaf=True),
                 PathScore(path="OS-基础信息", conformity=80, leaf=True)]
        c2 = FakeClient([pjson(many[:4]), pjson(many[4:])])
        res2 = plan("系统信息", self.idx, paths, client=c2)
        self.assertEqual(len(res2.commands), 3)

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

    # ── 20261122 缺陷修复回归 ──

    def test_a2_bare_requires_args_blocked(self):
        # A2：裸 ip 且候选无带参版、S2 未补参 → 拦截执行
        idx = self._write_readme("# t\n用法：`ip`\n")
        res = self._plan_one(idx, "ip", question="默认网关")
        self.assertEqual(res.commands, [])
        self.assertIn("需参数", res.blocked[0][1])

    def test_a2_bare_free_kept(self):
        # A2 反例：free 等裸命令可用 → 不拦
        idx = self._write_readme("# t\n用法：`free`\n")
        res = self._plan_one(idx, "free", question="内存")
        self.assertEqual([x.cmd for x in res.commands], ["free"])

    def test_l_s2_adapt_dedup(self):
        # L：S2 把两条不同命令适配成同一条 → 去重
        idx = self._write_readme("# t\n用法：`cat /proc/version`\n")
        c = FakeClient([
            pjson([("cat /proc/version", "内核"), ("cat /proc/cmdline", "启动参数")]),
            '{"picks":[{"idx":1,"cmd_line":"cat /proc/cmdline"}]}',
            '{"picks":[]}',
        ])
        res = plan("内核启动参数", idx,
                   [PathScore(path="net-网络/通达检查", conformity=90, leaf=True)], client=c)
        self.assertEqual([x.cmd for x in res.commands], ["cat /proc/cmdline"])

    def test_b_self_unsourced_arg_blocked(self):
        # B(S1侧)：自补参数值无出处 → 拦截
        idx = self._write_readme("# t\n用法：`equery list`\n")
        res = self._plan_one(idx, "equery patchlevel", question="测试")
        self.assertEqual(res.commands, [])
        self.assertIn("无出处", res.blocked[0][1])

    def test_b_self_real_path_passes(self):
        # B(S1侧) 反例：真实存在的路径 → 放行
        idx = self._write_readme("# t\n用法：`cat /proc/version`\n")
        res = self._plan_one(idx, "cat /proc/cpuinfo", question="测试")
        self.assertEqual([x.cmd for x in res.commands], ["cat /proc/cpuinfo"])

    def test_b_s2_unsourced_addition_rejected(self):
        # B(S2侧)：S2 新增取值无出处 → 保留原命令
        idx = self._write_readme("# t\n用法：`uptime`\n")
        c = FakeClient([
            pjson([("uptime", "运行时长")]),
            '{"picks":[{"idx":1,"cmd_line":"uptime --until nonsense"}]}',
        ])
        res = plan("运行多久了", idx,
                   [PathScore(path="net-网络/通达检查", conformity=90, leaf=True)], client=c)
        self.assertEqual([x.cmd for x in res.commands], ["uptime"])

    def test_b_self_dollar_arg_blocked(self):
        # B(v3-B7)：$ 变量残留 → 拦截
        idx = self._write_readme("# t\n用法：`du -sh /var/log`\n")
        res = self._plan_one(idx, "du -sh '$HOME/.cache'", question="缓存占用")
        self.assertEqual(res.commands, [])
        self.assertIn("无出处", res.blocked[0][1])

    # ── 20261122 第三轮修复回归（O1/O2/O3） ──

    def test_o1_stdin_bare_blocked(self):
        # O1：裸 tail 读 stdin 挂起 → S2 未补参则拦截
        idx = self._write_readme("# t\n用法：`uptime`\n")
        res = self._plan_one(idx, "tail", question="日志尾部")
        self.assertEqual(res.commands, [])
        self.assertIn("需参数", res.blocked[0][1])

    def test_o1_bare_grep_blocked(self):
        idx = self._write_readme("# t\n用法：`uptime`\n")
        res = self._plan_one(idx, "grep", question="过滤")
        self.assertEqual(res.commands, [])
        self.assertIn("需参数", res.blocked[0][1])

    def test_o2_bare_interactive_blocked(self):
        # O2：裸 top（交互）未加批量参数 → 拦截
        idx = self._write_readme("# t\n用法：`uptime`\n")
        res = self._plan_one(idx, "top", question="负载")
        self.assertEqual(res.commands, [])
        self.assertIn("批量参数", res.blocked[0][1])

    def test_o3_grep_pattern_and_awk_body_exempt(self):
        # O3①：grep PATTERN 与 awk 程序体不做取值溯源（B8/B34 误拦案例）
        idx = self._write_readme("# t\n用法：`uptime`\n")
        for line in ("who | awk '{print $1}'",
                     "grep '^model name' /proc/cpuinfo | head -n 1",
                     "cat /proc/cpuinfo | grep processor | wc -l"):
            res = self._plan_one(idx, line, question="CPU 型号与登录用户")
            self.assertEqual([x.cmd for x in res.commands], [line], line)

    def test_o3_probe_path_ls_ok_cat_blocked(self):
        # O3②：ls 探测不存在路径放行；cat 编造路径仍拦（B15/B39 分界）
        idx = self._write_readme("# t\n用法：`uptime`\n")
        res = self._plan_one(idx, "ls /sys/fs/selinux", question="SELinux 状态")
        self.assertEqual([x.cmd for x in res.commands], ["ls /sys/fs/selinux"])
        res2 = self._plan_one(idx, "cat /sys/class/net/fake/tx_queue_limit",
                              question="队列上限")
        self.assertEqual(res2.commands, [])
        self.assertIn("无出处", res2.blocked[0][1])

    def test_o3_safe_words_cover_systemd_vocab(self):
        # O3③：loginctl list-users 等白名单词不再误拦（C5 案例）
        idx = self._write_readme("# t\n用法：`uptime`\n")
        res = self._plan_one(idx, "loginctl list-users", question="登录用户")
        self.assertEqual([x.cmd for x in res.commands], ["loginctl list-users"])

    # ── L1 选择/装配分离（v2.7 §5.4.5 阶段二） ──

    def test_l1_assemble_field_choices_eq_form(self):
        # L1 装配器：--flag=value 形态（--sort=-%cpu → --sort=-%mem）
        result = _assemble_field_choices(
            "ps aux --sort=-%cpu | head -n 5", {"--sort": "%mem"})
        self.assertIn("--sort=-%mem", result)
        self.assertNotIn("--sort=-%cpu", result)

    def test_l1_assemble_field_choices_space_form(self):
        # L1 装配器：flag value 形态（state established → state time-wait）
        result = _assemble_field_choices(
            "ss -tun state established", {"state": "time-wait"})
        self.assertIn("state time-wait", result)
        self.assertNotIn("state established", result)

    def test_l1_assemble_no_change_on_same_value(self):
        # L1 装配器：值相同时不改动
        cmd = "ps aux --sort=-%cpu"
        result = _assemble_field_choices(cmd, {"--sort": "%cpu"})
        self.assertEqual(result, cmd)

    def test_l1_build_s2_format_schema(self):
        # L1 动态 schema：命令含值域 flag 时构建 enum（pydantic v2 $defs 结构）
        domains = {"--sort": ["%cpu", "%mem", "pid"], "state": ["established", "time-wait"]}
        schema = _build_s2_format_schema(domains, "ps aux --sort=-%cpu")
        self.assertIsNotNone(schema)
        pick_props = schema["$defs"]["S2Pick"]["properties"]
        self.assertIn("field_choices", pick_props)
        self.assertIn("enum", pick_props["field_choices"]["properties"]["--sort"])
        self.assertIn("%cpu", pick_props["field_choices"]["properties"]["--sort"]["enum"])

    def test_l1_build_s2_format_schema_no_match(self):
        # L1 动态 schema：命令不含值域 flag → 返回 None（用默认 schema）
        domains = {"--sort": ["%cpu", "%mem"]}
        schema = _build_s2_format_schema(domains, "uptime")
        self.assertIsNone(schema)

    def test_l1_s2pick_field_choices_accepted(self):
        # L1：S2Pick 含 field_choices 字段（pydantic 验证）
        pick = S2Pick(idx=1, cmd_line="ps aux --sort=-%mem",
                      field_choices={"--sort": "%mem"})
        self.assertEqual(pick.field_choices["--sort"], "%mem")

    def test_o7_pam_config_lines_not_candidates(self):
        # O7（第三轮回归）：PAM 栈配置行不得被候选化
        readme = (
            "# system-auth\n\n```\n"
            "auth required pam_faillock.so preauth\n"
            "account required pam_unix.so\n"
            "session required pam_limits.so\n"
            "grep -c root /etc/passwd\n"
            "```\n"
        )
        cands = {c for c, _ in readme_command_lines(readme)}
        self.assertEqual(cands, {"grep -c root /etc/passwd"})

    def test_p5_pam_arg_words_not_candidates(self):
        # P5（第四轮）：PAM 模块参数词（nullok 等）单独成行也不得被候选化（B34 案例）
        readme = "# system-auth\n\n用法：`uptime`\n```\nnullok\nuse_authtok\n```\n"
        cands = {c for c, _ in readme_command_lines(readme)}
        self.assertNotIn("nullok", cands)
        self.assertNotIn("use_authtok", cands)
        self.assertIn("uptime", cands)

    def test_truncation_ranks_by_question_relevance(self):
        # S10.5：A1 同型——TOOL 头文档序最前，截断须按提问相关性，不得挤掉围栏策展命令
        tools = ", ".join(f"tool{i}" for i in range(20))
        readme = (
            f"来源：实测 TOOL:{tools}\n\n"
            "## 通用\n\n```\ntool0 -x\n```\n\n"
            "## 端口监听\n\n```\nss -tlnp\n```\n"
        )
        out = readme_command_lines(readme, limit=5, question="现在哪些端口在监听")
        cmds = [c for c, _ in out]
        self.assertIn("ss -tlnp", cmds)
        out_noq = readme_command_lines(readme, limit=5)
        self.assertNotIn("ss -tlnp", [c for c, _ in out_noq])

    def test_truncation_latin_word_match(self):
        readme = (
            "来源：实测 TOOL:a, b, c, d, e\n\n"
            "## 通用\n\n```\na -x\nb -x\nc -x\nd -x\ne -x\n```\n\n"
            "## 服务状态\n\n```\nsystemctl status sshd\n```\n"
        )
        out = readme_command_lines(readme, limit=3, question="sshd 服务状态")
        self.assertIn("systemctl status sshd", [c for c, _ in out])


if __name__ == "__main__":
    unittest.main()
