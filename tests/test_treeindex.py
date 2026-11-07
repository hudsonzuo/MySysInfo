import tempfile
import unittest
from pathlib import Path

from mysysinfo.treeindex import TreeIndex


def build_tree(root: Path):
    (root / "net-网络" / "通达检查").mkdir(parents=True)
    (root / "net-网络" / "通达检查" / "README.md").write_text("# 通达检查\n内容", encoding="utf-8")
    (root / "net-网络" / "基础配置" / "无线").mkdir(parents=True)
    (root / "net-网络" / "基础配置" / "无线" / "README.md").write_text("# 无线", encoding="utf-8")
    (root / "OS-基础信息").mkdir(parents=True)
    (root / "OS-基础信息" / "README.md").write_text("# OS", encoding="utf-8")
    (root / "bootup-系统启动").mkdir(parents=True)
    (root / "bootup-系统启动" / "06-login阶段" / "图形登录").mkdir(parents=True)
    (root / "bootup-系统启动" / "06-login阶段" / "图形登录" / "README.md").write_text("# 图形登录", encoding="utf-8")


class TestTreeIndex(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        build_tree(self.root)
        self.idx = TreeIndex(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_load_paths_and_leaves(self):
        self.assertTrue(self.idx.has("net-网络"))
        self.assertTrue(self.idx.has("net-网络/通达检查"))
        self.assertTrue(self.idx.has("net-网络/基础配置/无线"))
        self.assertTrue(self.idx.is_leaf("net-网络/通达检查"))
        self.assertTrue(self.idx.is_leaf("OS-基础信息"))
        self.assertFalse(self.idx.is_leaf("net-网络"))
        self.assertFalse(self.idx.is_leaf("bootup-系统启动"))

    def test_leaf_with_readme_is_leaf_even_with_children(self):
        self.assertTrue(self.idx.is_leaf("OS-基础信息"))

    def test_correct_exact(self):
        self.assertEqual(self.idx.correct("net-网络/通达检查"), "net-网络/通达检查")
        self.assertEqual(self.idx.correct("/net-网络/通达检查/"), "net-网络/通达检查")

    def test_correct_missing_middle_level(self):
        self.assertEqual(self.idx.correct("net-网络/无线"), "net-网络")

    def test_correct_prefix_of_real(self):
        pruned = TreeIndex(self.root)
        pruned.paths.discard("bootup-系统启动/06-login阶段")
        self.assertEqual(
            pruned.correct("bootup-系统启动/06-login阶段"),
            "bootup-系统启动/06-login阶段/图形登录",
        )
        self.assertEqual(self.idx.correct("bootup-系统启动/06-login阶段"), "bootup-系统启动/06-login阶段")

    def test_correct_ancestor_fallback(self):
        self.assertEqual(self.idx.correct("net-网络/基础配置/无线/深度 hallucination"), "net-网络/基础配置/无线")

    def test_correct_unknown(self):
        self.assertIsNone(self.idx.correct("不存在的节点"))
        self.assertIsNone(self.idx.correct(""))

    def test_depth_limit(self):
        deep = self.root
        for name in ("a1", "b2", "c3", "d4", "e5", "f6", "g7", "h8", "i9"):
            deep = deep / name
        deep.mkdir(parents=True)
        idx = TreeIndex(self.root)
        deep_rel = deep.relative_to(self.root).as_posix()
        self.assertFalse(idx.has(deep_rel))
        self.assertTrue(idx.has("a1/b2/c3/d4/e5/f6/g7/h8"))
        self.assertEqual(max(p.count("/") + 1 for p in idx.paths), 8)

    def test_read_leaf(self):
        text = self.idx.read_leaf("net-网络/通达检查")
        self.assertIsNotNone(text)
        self.assertIn("通达检查", text)
        self.assertIsNone(self.idx.read_leaf("bootup-系统启动"))
        self.assertIsNone(self.idx.read_leaf("不存在"))

    def test_keys_md_loaded_and_enumerated(self):
        kd = self.root / "bootup-系统启动" / "07-用户会话阶段" / "XDG自启动"
        kd.mkdir(parents=True)
        (kd / "README.md").write_text("# XDG", encoding="utf-8")
        (kd / "keys.md").write_text(
            "subject: 输入法\n"
            "intent: 清单\n"
            "alias: 自启动项\n"
            "keys: fcitx5, ibus\n"
            "route: 键盘鼠标（→ 硬件/输入）\n"
            "scope: 回答自启动清单\n"
            "not: 键盘/鼠标（→ 硬件/输入）\n",
            encoding="utf-8",
        )
        idx = TreeIndex(self.root)
        # v2 词类分字段：人话词优先、工具词殿后（证据口径）
        self.assertEqual(idx.key_terms("bootup-系统启动/07-用户会话阶段/XDG自启动"),
                         ["输入法", "清单", "自启动项", "fcitx5", "ibus"])
        # listing（直选段）工具词退出
        self.assertIn("【输入法/清单/自启动项】", idx.listing_for_llm())
        self.assertEqual(idx.key_terms("net-网络/通达检查"), [])

    def test_v2_terms_by_class_and_fallback_v1(self):
        kd = self.root / "p-测试" / "旧节点"
        kd.mkdir(parents=True)
        (kd / "README.md").write_text("# 旧", encoding="utf-8")
        (kd / "keys.md").write_text(
            "keys: 大小与归属, equery size\nalias: 占多大空间\n", encoding="utf-8"
        )
        idx = TreeIndex(self.root)
        tc = idx.terms_by_class("p-测试/旧节点")
        self.assertEqual(tc["subject"], [])
        self.assertEqual(tc["keys"], ["大小与归属", "equery size"])
        self.assertEqual(tc["alias"], ["占多大空间"])

    def test_route_entries_and_errors(self):
        kd = self.root / "p-甲" / "节点"
        kd.mkdir(parents=True)
        (kd / "README.md").write_text("# 甲", encoding="utf-8")
        (kd / "keys.md").write_text(
            "route: 服务运行态→net-网络/通达检查; 失败排查→OS-基础信息; 坏箭头→不存在/路径\n",
            encoding="utf-8",
        )
        idx = TreeIndex(self.root)
        entries = idx.route_entries("p-甲/节点")
        self.assertEqual(entries, [("服务运行态", "net-网络/通达检查"),
                                    ("失败排查", "OS-基础信息"),
                                    ("坏箭头", "不存在/路径")])
        self.assertEqual(idx.route_errors, [("p-甲/节点", "坏箭头", "不存在/路径")])

    def test_candidate_brief_full_scope_not(self):
        kd = self.root / "p-乙" / "节点"
        kd.mkdir(parents=True)
        (kd / "README.md").write_text("# 乙", encoding="utf-8")
        long_scope = "本节点回答：" + "很长的范围描述" * 12 + "。"
        (kd / "keys.md").write_text(
            f"subject: 服务\nintent: 运行态\nscope: {long_scope}\nnot: 失败排查（→ health-系统健康）\n",
            encoding="utf-8",
        )
        idx = TreeIndex(self.root)
        brief = idx.candidate_brief("p-乙/节点")
        self.assertIn("【服务/运行态】", brief)
        self.assertIn(long_scope, brief)  # 全文无截断
        self.assertIn("✗失败排查（→ health-系统健康）", brief)

    def test_listing_hits_reorder_subject_first(self):
        kd = self.root / "bootup-系统启动" / "07-用户会话阶段" / "XDG自启动"
        kd.mkdir(parents=True)
        (kd / "README.md").write_text("# XDG", encoding="utf-8")
        (kd / "keys.md").write_text(
            "subject: 输入法\nintent: 清单\nalias: 自启动项\nkeys: fcitx5\n"
            "scope: 回答自启动清单\nnot: 键盘（→ 硬件/输入）\n",
            encoding="utf-8",
        )
        idx = TreeIndex(self.root)
        line = next(l for l in idx.listing_for_llm("哪些输入法自启动").splitlines() if "XDG自启动" in l)
        self.assertIn("【输入法/", line)  # 命中词置顶
        self.assertIn("◇回答自启动清单", line)
        self.assertIn("✗键盘（→ 硬件/输入）", line)  # 短 not 完整保留

    def test_clip_sentence_no_mid_word_cut(self):
        from mysysinfo.treeindex import clip_sentence
        text = "本节点回答：哪些程序随桌面会话自启动（系统级+用户级清单）；指定组件（fcitx）细看"
        cut = clip_sentence(text, 40)
        self.assertTrue(cut.endswith(("；", "。", "，", "…")))
        self.assertNotIn("（fcit", cut.rstrip("…"))

    def test_listing_for_llm(self):
        listing = self.idx.listing_for_llm()
        self.assertIn("[一级/二级节点]", listing)
        self.assertIn("[叶子路径（含README，可通过工具命令查证）]", listing)
        self.assertIn("1. OS-基础信息", listing)
        self.assertIn("net-网络/基础配置", listing)

    def test_missing_root_empty(self):
        idx = TreeIndex(self.root / "nope")
        self.assertEqual(idx.paths, set())
        self.assertEqual(idx.leaves, set())


if __name__ == "__main__":
    unittest.main()
