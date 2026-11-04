import tempfile
import unittest
from pathlib import Path

from test_llm import FakeClient
from test_treeindex import build_tree

from mysysinfo.understanding import UOut, keyword_fallback, understand
from mysysinfo.treeindex import TreeIndex


def ujson(restated="r", domain="in", paths=(), kids=()):
    items = ",".join(
        f'{{"path":"{p}","conformity":{c},"leaf":{str(l).lower()}}}' for p, c, l in paths
    )
    kids_s = ",".join(f'"{k}"' for k in kids)
    return (
        f'{{"restated":"{restated}","domain":"{domain}","paths":[{items}],"expected_kids":[{kids_s}]}}'
    )


class TestUnderstand(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        build_tree(self.root)
        self.idx = TreeIndex(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_valid_path_kept_and_clamped(self):
        c = FakeClient([ujson(paths=[("net-网络/通达检查", 150, True)])])
        out = understand("网络通不通？", self.idx, client=c)
        self.assertEqual(out.domain, "in")
        self.assertEqual(len(out.paths), 1)
        self.assertEqual(out.paths[0].path, "net-网络/通达检查")
        self.assertEqual(out.paths[0].conformity, 100)

    def test_correction_applied(self):
        c = FakeClient([ujson(paths=[("bootup-系统启动/图形登录", 80, True)])])
        out = understand("图形登录怎么配置", self.idx, client=c)
        self.assertEqual(out.paths[0].path, "bootup-系统启动/06-login阶段/图形登录")

    def test_invalid_path_dropped(self):
        c = FakeClient([ujson(paths=[("不存在路径", 90, True), ("OS-基础信息", 70, False)])])
        out = understand("系统信息", self.idx, client=c)
        self.assertEqual([p.path for p in out.paths], ["OS-基础信息"])

    def test_in_domain_no_valid_path_falls_back_to_keyword(self):
        c = FakeClient([ujson(paths=[("不存在路径", 90, True)])])
        out = understand("无线网络基础配置在哪里看", self.idx, client=c)
        self.assertEqual(out.domain, "in")
        self.assertEqual(out.paths[0].path, "net-网络/基础配置/无线")

    def test_in_domain_no_valid_path_no_keyword_flips_out(self):
        c = FakeClient([ujson(paths=[("不存在路径", 90, True)])])
        out = understand("今天天气怎么样", self.idx, client=c)
        self.assertEqual(out.domain, "out")
        self.assertEqual(out.paths, [])

    def test_llm_error_keyword_hit(self):
        c = FakeClient([RuntimeError("x"), RuntimeError("x"), RuntimeError("x")])
        out = understand("无线网络配置", self.idx, client=c)
        self.assertEqual(out.domain, "in")
        self.assertEqual(out.paths[0].path, "net-网络/基础配置/无线")
        self.assertEqual(out.paths[0].conformity, 60)

    def test_llm_error_keyword_miss_out(self):
        c = FakeClient([RuntimeError("x"), RuntimeError("x"), RuntimeError("x")])
        out = understand("讲个笑话", self.idx, client=c)
        self.assertEqual(out.domain, "out")
        self.assertEqual(out.paths, [])

    def test_out_of_domain_passthrough(self):
        c = FakeClient([ujson(domain="out", kids=("net-网络",))])
        out = understand("推荐一部电影", self.idx, client=c)
        self.assertEqual(out.domain, "out")
        self.assertEqual(out.paths, [])
        self.assertEqual(out.expected_kids, ["net-网络"])

    def test_empty_paths_in_domain_triggers_feedback_retry(self):
        c = FakeClient(
            [
                ujson(paths=[]),
                ujson(paths=[("net-网络/通达检查", 88, True)]),
            ]
        )
        out = understand("网络通不通？", self.idx, client=c)
        self.assertEqual(c.calls, 2)
        self.assertEqual(out.paths[0].path, "net-网络/通达检查")
        self.assertEqual(out.paths[0].conformity, 88)

    def test_empty_paths_after_retry_falls_back_to_keyword(self):
        c = FakeClient([ujson(paths=[]), ujson(paths=[])])
        out = understand("无线网络基础配置在哪里看", self.idx, client=c)
        self.assertEqual(c.calls, 2)
        self.assertEqual(out.domain, "in")
        self.assertEqual(out.paths[0].path, "net-网络/基础配置/无线")
        self.assertEqual(out.paths[0].conformity, 60)

    def test_leaf_heuristic_rules(self):
        c = FakeClient([ujson(paths=[("net-网络/通达检查", 90, False)])])
        out = understand("网络延迟是多少", self.idx, client=c)
        self.assertTrue(out.paths[0].leaf)

        c = FakeClient([ujson(paths=[("net-网络/通达检查", 90, True)])])
        out = understand("什么是通达检查的原理", self.idx, client=c)
        self.assertFalse(out.paths[0].leaf)

        c = FakeClient([ujson(paths=[("net-网络/通达检查", 90, True)])])
        out = understand("网络相关的概况", self.idx, client=c)
        self.assertTrue(out.paths[0].leaf)

    def test_duplicate_paths_deduped_and_capped(self):
        c = FakeClient(
            [
                ujson(
                    paths=[
                        ("OS-基础信息", 90, False),
                        ("OS-基础信息", 80, False),
                        ("net-网络", 70, False),
                        ("bootup-系统启动", 60, False),
                    ]
                )
            ]
        )
        out = understand("系统和网络概况", self.idx, client=c)
        self.assertEqual(len(out.paths), 3)
        self.assertEqual(len({p.path for p in out.paths}), 3)


class TestKeywordFallback(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        build_tree(self.root)
        self.idx = TreeIndex(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_prefers_longer_segment_match(self):
        hits = keyword_fallback("基础配置和无线网络", self.idx)
        self.assertEqual(hits[0].path, "net-网络/基础配置/无线")

    def test_no_overlap_picks(self):
        hits = keyword_fallback("无线网络 系统启动 通达检查", self.idx)
        got = [p.path for p in hits]
        self.assertIn("net-网络/基础配置/无线", got)
        self.assertIn("bootup-系统启动", got)
        self.assertIn("net-网络/通达检查", got)

    def test_no_hit_empty(self):
        self.assertEqual(keyword_fallback("随便聊聊", self.idx), [])

    def test_keyword_match_ignores_whitespace(self):
        (self.root / "bootup-系统启动" / "07-用户会话阶段" / "XDG自启动").mkdir(parents=True)
        (self.root / "bootup-系统启动" / "07-用户会话阶段" / "XDG自启动" / "README.md").write_text("# XDG", encoding="utf-8")
        idx = TreeIndex(self.root)
        hits = keyword_fallback("XDG 自启动有哪些项？", idx)
        self.assertEqual(hits[0].path, "bootup-系统启动/07-用户会话阶段/XDG自启动")

    def test_keys_md_rescues_out_of_domain(self):
        kd = self.root / "bootup-系统启动" / "07-用户会话阶段" / "XDG自启动"
        kd.mkdir(parents=True)
        (kd / "README.md").write_text("# XDG", encoding="utf-8")
        (kd / "keys.md").write_text("keys: 输入法, fcitx5\nalias: 输入服务\n", encoding="utf-8")
        idx = TreeIndex(self.root)
        c = FakeClient([ujson(domain="out")])
        out = understand("输入法状态正常吗？", idx, client=c)
        self.assertEqual(out.domain, "in")
        self.assertEqual(out.paths[0].path, "bootup-系统启动/07-用户会话阶段/XDG自启动")
        self.assertEqual(out.paths[0].conformity, 60)

    def test_out_of_domain_without_keys_stays_out(self):
        c = FakeClient([ujson(domain="out")])
        out = understand("帮我订一张机票", self.idx, client=c)
        self.assertEqual(out.domain, "out")
        self.assertEqual(out.paths, [])

    def test_keyword_crosscheck_replaces_zero_evidence_llm_path(self):
        c = FakeClient([ujson(paths=[("OS-基础信息", 88, True)])])
        out = understand("通达 检查怎么做", self.idx, client=c)
        self.assertEqual(out.paths[0].path, "net-网络/通达检查")

    def test_keyword_crosscheck_keeps_evidence_path(self):
        c = FakeClient([ujson(paths=[("net-网络/通达检查", 90, True)])])
        out = understand("通达检查怎么做", self.idx, client=c)
        self.assertEqual(out.paths[0].path, "net-网络/通达检查")
        self.assertEqual(out.paths[0].conformity, 90)


if __name__ == "__main__":
    unittest.main()
