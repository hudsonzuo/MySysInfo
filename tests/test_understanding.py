import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from test_llm import FakeClient
from test_treeindex import build_tree

from mysysinfo.understanding import (
    UOut,
    _recall,
    keyword_fallback,
    understand,
)
from mysysinfo.treeindex import TreeIndex


def ujson(restated="r", domain="in", paths=(), kids=()):
    items = ",".join(
        f'{{"path":"{p}","conformity":{c},"leaf":{str(l).lower()}}}' for p, c, l in paths
    )
    kids_s = ",".join(f'"{k}"' for k in kids)
    return (
        f'{{"restated":"{restated}","domain":"{domain}","paths":[{items}],"expected_kids":[{kids_s}]}}'
    )


def rjson(paths=()):
    items = ",".join(f'{{"path":"{p}","conformity":{c},"leaf":{str(l).lower()}}}' for p, c, l in paths)
    return f'{{"paths":[{items}]}}'


class TestUnderstand(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        build_tree(self.root)
        self.idx = TreeIndex(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_valid_path_kept_and_clamped(self):
        c = FakeClient([ujson(paths=[("net-网络/通达检查", 150, True)]),
                        rjson(paths=[("net-网络/通达检查", 100, True)])])
        out = understand("网络通不通？", self.idx, client=c)
        self.assertEqual(out.domain, "in")
        self.assertEqual(len(out.paths), 1)
        self.assertEqual(out.paths[0].path, "net-网络/通达检查")
        self.assertEqual(out.paths[0].conformity, 100)

    def test_single_candidate_skips_rerank(self):
        c = FakeClient([ujson(paths=[("bootup-系统启动/06-login阶段/图形登录", 80, True)])])
        out = understand("图形登录怎么配置", self.idx, client=c)
        self.assertEqual(c.calls, 1)
        self.assertEqual(out.paths[0].path, "bootup-系统启动/06-login阶段/图形登录")

    def test_rerank_picks_candidate_over_direct_mistake(self):
        c = FakeClient([ujson(paths=[("bootup-系统启动/图形登录", 80, True)]),
                        rjson(paths=[("bootup-系统启动/06-login阶段/图形登录", 70, True)])])
        out = understand("图形登录怎么配置", self.idx, client=c)
        self.assertEqual(out.paths[0].path, "bootup-系统启动/06-login阶段/图形登录")

    def test_invalid_path_dropped(self):
        c = FakeClient([ujson(paths=[("不存在路径", 90, True), ("OS-基础信息", 70, False)])])
        out = understand("系统信息", self.idx, client=c)
        self.assertEqual([p.path for p in out.paths], ["OS-基础信息"])

    def test_in_domain_no_valid_path_rerank_rescues(self):
        c = FakeClient([ujson(paths=[("不存在路径", 90, True)]),
                        rjson(paths=[("net-网络/基础配置/无线", 60, True)])])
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
                rjson(paths=[("net-网络/通达检查", 88, True)]),
            ]
        )
        out = understand("网络通不通？", self.idx, client=c)
        self.assertEqual(c.calls, 3)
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
        c = FakeClient([ujson(paths=[("net-网络/通达检查", 90, False)]),
                        rjson(paths=[("net-网络/通达检查", 90, True)])])
        out = understand("网络延迟是多少", self.idx, client=c)
        self.assertTrue(out.paths[0].leaf)

        c = FakeClient([ujson(paths=[("net-网络/通达检查", 90, True)])])
        out = understand("什么是通达检查的原理", self.idx, client=c)
        self.assertFalse(out.paths[0].leaf)

        c = FakeClient([ujson(paths=[("net-网络/通达检查", 90, True)]),
                        rjson(paths=[("net-网络/通达检查", 90, True)])])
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
                ),
                rjson(paths=[("OS-基础信息", 90, True), ("net-网络", 70, True), ("bootup-系统启动", 60, True)]),
            ]
        )
        out = understand("系统和网络概况", self.idx, client=c)
        self.assertEqual(len(out.paths), 3)
        self.assertEqual(len({p.path for p in out.paths}), 3)

    def test_rerank_rejects_non_candidate_pick(self):
        c = FakeClient([ujson(paths=[("net-网络/通达检查", 90, True)]),
                        rjson(paths=[("不存在/路径", 99, True)])])
        out = understand("网络通不通？", self.idx, client=c)
        self.assertEqual(out.paths[0].path, "net-网络/通达检查")
        self.assertEqual(out.paths[0].conformity, 90)

    def test_rerank_llm_failure_falls_back_to_recall_order(self):
        c = FakeClient([ujson(paths=[("net-网络/通达检查", 90, True)]),
                        RuntimeError("x"), RuntimeError("x"), RuntimeError("x")])
        out = understand("网络通不通？", self.idx, client=c)
        self.assertEqual(out.paths[0].path, "net-网络/通达检查")
        self.assertEqual(out.paths[0].conformity, 90)

    def test_route_veto_redirects_wrong_pick(self):
        pkg = self.root / "p-软件"
        (pkg / "已装清单").mkdir(parents=True)
        (pkg / "已装清单" / "README.md").write_text("# 已装", encoding="utf-8")
        (pkg / "keys.md").write_text(
            "alias: 装了什么\nroute: 软件的服务运行态→p-系统/基础服务\n", encoding="utf-8"
        )
        svc = self.root / "p-系统" / "基础服务"
        svc.mkdir(parents=True)
        (svc / "README.md").write_text("# 基础服务", encoding="utf-8")
        (svc / "keys.md").write_text(
            "subject: 服务\nintent: 运行态\nalias: 在跑, 哪些服务\n", encoding="utf-8"
        )
        idx = TreeIndex(self.root)
        # 直选+精排双双选错已装清单 → route 否决改选基础服务
        c = FakeClient([ujson(paths=[("p-软件/已装清单", 95, True)]),
                        rjson(paths=[("p-软件/已装清单", 95, True)])])
        out = understand("现在哪些服务在跑", idx, client=c)
        self.assertEqual(out.paths[0].path, "p-系统/基础服务")
        self.assertLessEqual(out.paths[0].conformity, 80)

    def test_recall_union_direct_first(self):
        c = FakeClient([ujson(paths=[("net-网络/通达检查", 90, True)]),
                        rjson(paths=[("net-网络/通达检查", 90, True)])])
        understand("网络通不通", self.idx, client=c)
        # 直选路径首位 + 关键词路（net 域内多节点）入池
        c2 = FakeClient([ujson(paths=[("net-网络/通达检查", 90, True)])])
        cands = _recall("无线网络基础配置", self.idx, ["net-网络/通达检查"])
        self.assertEqual(cands[0], "net-网络/通达检查")
        self.assertIn("net-网络/基础配置/无线", cands)

    def test_recall_debug_on_prints_trace_to_stderr(self):
        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            _recall("无线网络基础配置", self.idx, ["net-网络/通达检查"], debug=True)
        s = buf.getvalue()
        self.assertIn("[understanding]", s)
        self.assertIn("maximal=", s)
        self.assertIn("路1 词证 top5:", s)
        self.assertIn("路2 直命中 top5:", s)
        self.assertIn("候选池:", s)
        self.assertIn("net-网络/基础配置/无线", s)

    def test_recall_debug_off_by_default(self):
        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            _recall("无线网络基础配置", self.idx, [])
        self.assertEqual(buf.getvalue(), "")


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


if __name__ == "__main__":
    unittest.main()
