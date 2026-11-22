import tempfile
import unittest
from pathlib import Path

from test_llm import FakeClient
from test_treeindex import build_tree

from mysysinfo.planner import plan, readme_command_lines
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
        many = [
            ("free -h", "p1"), ("df -h /", "p2"), ("uname -r", "p3"), ("uptime", "p4"),
            ("whoami", "p5"), ("date", "p6"), ("id", "p7"),
        ]
        c = FakeClient([pjson(many)])
        res = plan("系统信息", self.idx, [PathScore(path="net-网络/通达检查", conformity=90, leaf=True)], client=c)
        self.assertEqual(len(res.commands), 4)

        paths = [PathScore(path="net-网络/通达检查", conformity=90, leaf=True),
                 PathScore(path="OS-基础信息", conformity=80, leaf=True)]
        c2 = FakeClient([pjson(many[:4]), pjson(many[4:])])
        res2 = plan("系统信息", self.idx, paths, client=c2)
        self.assertEqual(len(res2.commands), 5)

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


if __name__ == "__main__":
    unittest.main()
