import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from test_llm import FakeClient
from test_treeindex import build_tree

from mysysinfo.understanding import (
    CONCEPT_PAT,
    UOut,
    PathScore,
    _recall,
    _route_veto,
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
        self.assertTrue(60 <= out.paths[0].conformity <= 85)

    def test_llm_error_keyword_miss_out(self):
        c = FakeClient([RuntimeError("x"), RuntimeError("x"), RuntimeError("x")])
        out = understand("讲个笑话", self.idx, client=c)
        self.assertEqual(out.domain, "out")
        self.assertEqual(out.paths, [])

    def test_direct_fail_rerank_rescues(self):
        # 直选挂、精排活：降级链应尝试 LLM②（单次）而非直接词法定案
        c = FakeClient([RuntimeError("x"), RuntimeError("x"), RuntimeError("x"),
                        rjson(paths=[("net-网络/基础配置/无线", 75, True)])])
        out = understand("无线网络基础配置在哪里看", self.idx, client=c)
        self.assertEqual(out.domain, "in")
        self.assertEqual(out.paths[0].path, "net-网络/基础配置/无线")
        self.assertEqual(out.paths[0].conformity, 75)

    def test_direct_fail_rerank_also_down_uses_keyword_gradient(self):
        c = FakeClient([RuntimeError("x")] * 6)
        out = understand("无线网络配置", self.idx, client=c)
        self.assertEqual(out.domain, "in")
        self.assertEqual(out.paths[0].path, "net-网络/基础配置/无线")
        self.assertTrue(60 <= out.paths[0].conformity <= 85)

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
        self.assertEqual(c.calls, 3)
        self.assertEqual(out.domain, "in")
        self.assertEqual(out.paths[0].path, "net-网络/基础配置/无线")
        self.assertTrue(60 <= out.paths[0].conformity <= 85)

    def test_subject_backstop_appends_missed_owner(self):
        im = self.root / "p-输入" / "输入法"
        im.mkdir(parents=True)
        (im / "README.md").write_text("# 输入法", encoding="utf-8")
        (im / "keys.md").write_text("subject: 输入法\nintent: 状态\n", encoding="utf-8")
        idx = TreeIndex(self.root)
        c = FakeClient([ujson(paths=[("net-网络/通达检查", 90, True)]),
                        rjson(paths=[("net-网络/通达检查", 90, True)])])
        out = understand("输入法状态正常吗", idx, client=c)
        got = [p.path for p in out.paths]
        self.assertIn("p-输入/输入法", got)

    def test_safe_restated_rejects_dropped_subject(self):
        from mysysinfo.understanding import _safe_restated
        im = self.root / "p-输入" / "输入法"
        im.mkdir(parents=True)
        (im / "keys.md").write_text("subject: 输入法\nintent: 状态\n", encoding="utf-8")
        idx = TreeIndex(self.root)
        self.assertEqual(_safe_restated("键盘输入状态是否正常", "输入法状态正常吗", idx),
                         "输入法状态正常吗")
        self.assertEqual(_safe_restated("磁盘剩余空间还有多少", "磁盘剩多少？", idx),
                         "磁盘剩余空间还有多少")

    def test_leaf_heuristic_support_pattern(self):
        c = FakeClient([ujson(paths=[("net-网络/通达检查", 85, False)]),
                        rjson(paths=[("net-网络/通达检查", 85, False)])])
        out = understand("这个系统支持打印机吗", self.idx, client=c)
        self.assertTrue(out.paths[0].leaf)
        self.assertFalse(CONCEPT_PAT.search("这个系统支持打印机吗"))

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

    def test_route_veto_own_alias_grants_immunity(self):
        # 事故复现①（2026-11-08）：候选无 subject 字段，祖先 route"网卡硬件"的碎片"网卡"
        # 被自有 alias"无线网卡"吸收 → 豁免保留，不改道
        wl = self.root / "net-网络" / "基础配置" / "无线"
        wl.mkdir(parents=True, exist_ok=True)
        (wl / "README.md").write_text("# 无线", encoding="utf-8")
        (wl / "keys.md").write_text(
            "intent: 状态, 排查\nalias: 无线网卡, wifi配置\n", encoding="utf-8"
        )
        hw = self.root / "floor-底层不变" / "硬件" / "网络"
        hw.mkdir(parents=True, exist_ok=True)
        (hw / "README.md").write_text("# 硬件网络", encoding="utf-8")
        (hw / "keys.md").write_text(
            "subject: 网卡\nintent: 配置\nalias: 无线网卡, 网卡型号\n", encoding="utf-8"
        )
        (self.root / "net-网络" / "keys.md").write_text(
            "subject: 网络\nalias: 修改方法\nroute: 网卡硬件→floor-底层不变/硬件/网络\n", encoding="utf-8"
        )
        idx = TreeIndex(self.root)
        picks = [PathScore(path="net-网络/基础配置/无线", conformity=90, leaf=True)]
        out = _route_veto(picks, "说一下无线网卡配置的修改方法？", idx)
        self.assertEqual([(p.path, p.conformity) for p in out],
                         [("net-网络/基础配置/无线", 90)])

    def test_route_veto_own_route_overrides_own_alias(self):
        # 事故复现②（2026-11-07）：自身 route"无线配置与信号"命中 maximal"配置"
        # → KB 显式排除优先于自有 alias，改道 net/无线
        wl = self.root / "net-网络" / "基础配置" / "无线"
        wl.mkdir(parents=True, exist_ok=True)
        (wl / "README.md").write_text("# 无线", encoding="utf-8")
        (wl / "keys.md").write_text(
            "intent: 状态, 排查\nalias: 无线网卡, wifi配置\n", encoding="utf-8"
        )
        hw = self.root / "floor-底层不变" / "硬件" / "网络"
        hw.mkdir(parents=True)
        (hw / "README.md").write_text("# 硬件网络", encoding="utf-8")
        (hw / "keys.md").write_text(
            "subject: 网卡\nintent: 配置\nalias: 无线网卡, 网卡型号\n", encoding="utf-8"
        )
        nic = hw / "无线网卡"
        nic.mkdir()
        (nic / "README.md").write_text("# 无线网卡", encoding="utf-8")
        (nic / "keys.md").write_text(
            "intent: 型号, 状态\nroute: 无线配置与信号→net-网络/基础配置/无线\n", encoding="utf-8"
        )
        idx = TreeIndex(self.root)
        picks = [PathScore(path="floor-底层不变/硬件/网络/无线网卡", conformity=85, leaf=True)]
        out = _route_veto(picks, "无线网卡怎么配置？", idx)
        self.assertEqual(out[0].path, "net-网络/基础配置/无线")
        self.assertLessEqual(out[0].conformity, 80)

    def test_route_veto_debug_trace(self):
        wl = self.root / "net-网络" / "基础配置" / "无线"
        wl.mkdir(parents=True, exist_ok=True)
        (wl / "README.md").write_text("# 无线", encoding="utf-8")
        (wl / "keys.md").write_text(
            "intent: 状态\nalias: 无线网卡\nroute: 无线网卡配置→bootup-系统启动\n", encoding="utf-8"
        )
        hw = self.root / "floor-底层不变" / "硬件" / "网络"
        hw.mkdir(parents=True)
        (hw / "README.md").write_text("# 硬件网络", encoding="utf-8")
        (hw / "keys.md").write_text("intent: 配置\nalias: 无线网卡\n", encoding="utf-8")
        idx = TreeIndex(self.root)
        picks = [PathScore(path="net-网络/基础配置/无线", conformity=90, leaf=True),
                 PathScore(path="floor-底层不变/硬件/网络", conformity=70, leaf=True)]
        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            _route_veto(picks, "无线网卡怎么配置？", idx, debug=True)
        s = buf.getvalue()
        self.assertIn("[understanding]", s)
        self.assertIn("_route_veto: question=", s)
        self.assertIn("present=", s)
        self.assertIn("maximal=", s)
        self.assertIn("① 自身route命中", s)
        self.assertIn("② 豁免", s)
        self.assertIn("→ 改道", s)
        self.assertIn("veto后", s)

    def test_route_veto_debug_off_by_default(self):
        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            _route_veto([PathScore(path="net-网络/通达检查", conformity=90, leaf=True)],
                        "网络通不通", self.idx)
        self.assertEqual(buf.getvalue(), "")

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
        self.assertIn("词证 top8:", s)
        self.assertIn("候选池:", s)
        self.assertIn("net-网络/基础配置/无线", s)

    def test_recall_debug_off_by_default(self):
        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            _recall("无线网络基础配置", self.idx, [])
        self.assertEqual(buf.getvalue(), "")

    def test_recall_embed_route_union(self):
        cands = _recall("完全无关字面无命中", self.idx, [],
                        embedder=lambda q, i: [("net-网络/通达检查", 0.7)])
        self.assertEqual(cands, ["net-网络/通达检查"])

    def test_recall_embedder_failure_skipped(self):
        def boom(q, i):
            raise RuntimeError("embed down")
        cands = _recall("无线网络基础配置", self.idx, [], embedder=boom)
        self.assertIn("net-网络/基础配置/无线", cands)

    def test_recall_embedder_none_ok(self):
        cands = _recall("无线网络基础配置", self.idx, [], embedder=lambda q, i: None)
        self.assertIn("net-网络/基础配置/无线", cands)

    def test_understand_debug_on_prints_stage_trace_to_stderr(self):
        c = FakeClient([ujson(paths=[("net-网络/通达检查", 90, True)]),
                        rjson(paths=[("net-网络/通达检查", 90, True)])])
        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            understand("网络通不通？", self.idx, client=c, debug=True)
        s = buf.getvalue()
        self.assertIn("[understanding]", s)
        self.assertIn("understand: question=", s)
        self.assertIn("直选(LLM①)成功", s)
        self.assertIn("耗时=", s)
        self.assertIn("直选纠偏", s)
        self.assertIn("词证 top", s)
        self.assertIn("候选池:", s)
        self.assertIn("精排(LLM②):", s)
        self.assertIn("veto后:", s)
        self.assertIn("输出: domain=in", s)
        self.assertIn("总耗时=", s)

    def test_understand_debug_off_by_default(self):
        c = FakeClient([ujson(paths=[("net-网络/通达检查", 90, True)]),
                        rjson(paths=[("net-网络/通达检查", 90, True)])])
        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            understand("网络通不通？", self.idx, client=c)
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
        self.assertTrue(60 <= out.paths[0].conformity <= 85)

    def test_out_of_domain_without_keys_stays_out(self):
        c = FakeClient([ujson(domain="out")])
        out = understand("帮我订一张机票", self.idx, client=c)
        self.assertEqual(out.domain, "out")
        self.assertEqual(out.paths, [])


if __name__ == "__main__":
    unittest.main()


class TestLeafHeuristicEffectWords(unittest.TestCase):
    def test_effect_words_force_leaf(self):
        from mysysinfo.understanding import LEAF_PAT, CONCEPT_PAT
        for q in ("pam生效了吗", "sshd 启用了吗", "加密激活了吗？"):
            self.assertTrue(LEAF_PAT.search(q), q)
            self.assertFalse(CONCEPT_PAT.search(q), q)

    def test_methodology_with_effect_word_not_forced(self):
        from mysysinfo.understanding import CONCEPT_PAT, LEAF_PAT
        q = "怎么配置才能生效"
        self.assertTrue(LEAF_PAT.search(q))
        self.assertTrue(CONCEPT_PAT.search(q))
