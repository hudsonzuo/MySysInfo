import shutil
import tempfile
import unittest
from pathlib import Path

from test_llm import FakeClient

from mysysinfo import ksources
from mysysinfo.contract import import_tools
from mysysinfo.planner import PlannedCommand, PlanResult, adapt_tools, build_user_s2


def s2json(pairs):
    items = ",".join(f'{{"idx":{i},"cmd_line":"{c}"}}' for i, c in pairs)
    return f'{{"picks":[{items}]}}'


def make_pc(line, purpose="t"):
    t = import_tools(line, purpose)
    return PlannedCommand(cmd=t[0].cmd, purpose=purpose, source_path="p", tool=t[0], source="readme")


class TestAdaptTools(unittest.TestCase):
    def test_placeholder_adapted_with_runtime_value(self):
        pc = make_pc("iw dev <接口> link", "链路")
        res = PlanResult(commands=[pc])
        c = FakeClient([s2json([(1, "iw dev wlo1 link")])])
        adapt_tools("无线链路", res, c, runtime_values={"网络接口名": "wlo1"})
        self.assertEqual(res.commands[0].cmd, "iw dev wlo1 link")

    def test_llm_failure_keeps_default(self):
        # O2（1122 第二轮）：S2 失败且占位符残留 → 不再放行执行，改标 blocked
        pc = make_pc("iw dev <接口> link", "链路")
        res = PlanResult(commands=[pc])
        c = FakeClient([RuntimeError("x")])
        adapt_tools("无线链路", res, c, runtime_values={})
        self.assertEqual(res.commands, [])
        self.assertIn("占位符未替换", res.blocked[0][1])

    def test_unauthorized_replacement_rejected(self):
        pc = make_pc("iw dev <接口> link", "链路")
        res = PlanResult(commands=[pc])
        c = FakeClient([s2json([(1, "nmap -sT localhost")])])
        adapt_tools("无线链路", res, c, runtime_values={})
        self.assertEqual(res.commands, [])
        self.assertIn("占位符未替换", res.blocked[0][1])

    def test_missing_tool_replacement_allowed(self):
        pc = make_pc("definitely_missing_xyz_x9 -l", "查询")
        res = PlanResult(commands=[pc])
        c = FakeClient([s2json([(1, "ss -tlnp")])])
        adapt_tools("端口", res, c, runtime_values={})
        self.assertEqual(res.commands[0].cmd, "ss -tlnp")

    def test_env_restriction(self):
        pc = make_pc("iw dev <接口> link", "链路")
        res = PlanResult(commands=[pc])
        c = FakeClient([s2json([(1, "LANG=xx iw dev wlo1 link")])])
        adapt_tools("无线链路", res, c, runtime_values={"网络接口名": "wlo1"})
        # 非法 env 被拒 → 占位符残留 → O2 拦截（原为保留）
        self.assertEqual(res.commands, [])
        self.assertTrue(any("占位符" in r for _, r in res.blocked))

    def test_batch_cap_and_no_adapt_skip(self):
        pcs = [make_pc("free -h"), make_pc("uname -r")]
        res = PlanResult(commands=pcs)
        c = FakeClient(['{"picks":[]}', '{"picks":[]}'])
        adapt_tools("状态", res, c, runtime_values={})
        self.assertEqual(c.calls, 2)
        self.assertEqual(res.commands[0].cmd, "free -h")


class TestKsources(unittest.TestCase):
    @unittest.skipUnless(shutil.which("man"), "man 不可用")
    def test_man_entries_capped_and_relevant(self):
        mat = ksources.man_entries("free", ["-h"])
        self.assertLessEqual(len(mat), ksources._chars(1500))
        self.assertTrue(mat)

    @unittest.skipUnless(shutil.which("man"), "man 不可用")
    def test_man_entries_flag_drilldown(self):
        mat = ksources.man_entries("systemctl", ["list-units"])
        self.assertLessEqual(len(mat), ksources._chars(1500))
        self.assertTrue(len(mat) > 100, "条目化下钻应产出实质材料")

    def test_man_missing_bin(self):
        self.assertEqual(ksources.man_entries("definitely_missing_xyz_x9", ["-x"]), "")

    def test_runtime_values(self):
        vals = ksources.runtime_values()
        self.assertIn("当前用户", vals)
        self.assertIn("lo", vals.get("网络接口名", ""))

    def test_budget_assembler_shape(self):
        user = build_user_s2("问", ["iw dev <接口> link"], ["man 材料X" * 50],
                             {"网络接口名": "wlo1"}, [])
        for key in ("待适配命令", "参考资料", "运行态值表", "缺失工具清单"):
            self.assertIn(key, user)

    # ── L2 值域表提取（v2.7 §5.4.5 阶段一） ──

    @unittest.skipUnless(shutil.which("ps"), "ps 不可用")
    def test_l2_ps_sort_domain(self):
        d = ksources.value_domains("ps")
        self.assertIn("--sort", d)
        self.assertIn("%cpu", d["--sort"])
        self.assertIn("%mem", d["--sort"])

    @unittest.skipUnless(shutil.which("ss"), "ss 不可用")
    def test_l2_ss_state_domain(self):
        d = ksources.value_domains("ss")
        self.assertIn("state", d)
        self.assertIn("established", d["state"])
        self.assertIn("time-wait", d["state"])

    @unittest.skipUnless(shutil.which("systemctl"), "systemctl 不可用")
    def test_l2_systemctl_type_domain(self):
        d = ksources.value_domains("systemctl")
        self.assertTrue("-t" in d or "--type" in d)
        types = d.get("-t", d.get("--type", []))
        self.assertIn("service", types)

    def test_l2_format_domains(self):
        fmt = ksources.format_domains({"--sort": ["%cpu", "%mem"], "state": ["established"]})
        self.assertIn("«--sort»", fmt)
        self.assertIn("%cpu", fmt)
        self.assertIn("«state»", fmt)
        self.assertEqual(ksources.format_domains({}), "")


if __name__ == "__main__":
    unittest.main()
