import json
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace

from mysysinfo.treeindex import TreeIndex

from treebuilder.contract import NodeFinding, ProbeResult
from treebuilder.draft import DraftError, DraftOutcome, build_user, check_model, draft_all

LEAF_README = """# 测试叶

路径：X/leaf
定位：测试
来源：实测 TOOL:cat；FILE:/etc/passwd；FILE:/gone/path
验证：2026-01-01

## 历史实测（快照，勿作现状）

快照日期：2026-01-01

| 项 | 值 |
|---|---|
| 计数 | 214 |

## 正文

```
cat /etc/passwd
```
"""

GOOD_DRAFT = LEAF_README.replace("FILE:/gone/path；", "").replace(
    "验证：2026-01-01", "验证：2026-12-10")
BAD_DRAFT = LEAF_README.replace("定位：测试", "定位：被改写")


def _batch(new_text):
    return json.dumps({"edits": [{
        "path": "X/leaf", "file": "README.md",
        "new_text": new_text, "rationale": "修正失效", "claims": [],
    }]}, ensure_ascii=False)


class FakeClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = 0
        self.users = []

    def list(self):
        return {"models": [{"model": "qwen3:14b"}]}

    def chat(self, **kwargs):
        self.calls += 1
        self.users.append(kwargs["messages"][1]["content"])
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return SimpleNamespace(message=SimpleNamespace(content=item))


class DraftFixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        root = self.dir / "tree"
        (root / "X/leaf").mkdir(parents=True)
        (root / "X/leaf/README.md").write_text(LEAF_README, encoding="utf-8")
        self.index = TreeIndex(root)
        out = self.dir / "p.out"
        out.write_text("root:x:0:0\n214 files\n", encoding="utf-8")
        self.probes = [ProbeResult(path="X/leaf", cmd="cat /etc/passwd", exit=0,
                                   status="ok", out_path=str(out),
                                   ran_at=datetime(2026, 12, 10))]
        self.findings = [NodeFinding(path="X/leaf", kind="file_gone",
                                     evidence="声明源路径不存在：/gone/path")]

    def tearDown(self):
        self.tmp.cleanup()

    def _draft_all(self, responses, **kw):
        client = FakeClient(responses)
        outcome = draft_all(self.index, self.probes, self.findings,
                            client=client, **kw)
        return outcome, client

    def test_check_model_missing(self):
        class NoListModel:
            def list(self):
                return {"models": [{"model": "qwen2.5-3B"}]}
        with self.assertRaises(DraftError):
            check_model(NoListModel(), "qwen3:14b")

    def test_build_user_contents(self):
        user = build_user("X/leaf", LEAF_README, None, "", self.findings,
                          self.probes, date(2026, 12, 10))
        for needle in ("今日日期：2026-12-10", "目标节点：X/leaf", LEAF_README,
                       "file_gone", "/gone/path", "cat /etc/passwd", "可用命令清单"):
            self.assertIn(needle, user)

    def test_build_user_feedback(self):
        user = build_user("X/leaf", LEAF_README, None, "", self.findings,
                          self.probes, date(2026, 12, 10),
                          feedback=["W3 未点名段落被改动：xx"])
        self.assertIn("上一轮草稿被机械校验拒绝", user)
        self.assertIn("W3 未点名段落被改动：xx", user)

    def test_happy_path_one_call(self):
        outcome, client = self._draft_all([_batch(GOOD_DRAFT)])
        self.assertEqual(client.calls, 1)
        self.assertEqual(len(outcome.drafts), 1)
        self.assertEqual(outcome.drafts[0].new_text, GOOD_DRAFT)
        self.assertEqual(outcome.needs_human, [])
        self.assertTrue(all(r.passed for r in outcome.reports))

    def test_retry_after_rejection(self):
        outcome, client = self._draft_all([_batch(BAD_DRAFT), _batch(GOOD_DRAFT)])
        self.assertEqual(client.calls, 2)
        self.assertIn("上一轮草稿被机械校验拒绝", client.users[1])
        self.assertEqual(len(outcome.drafts), 1)
        self.assertEqual(outcome.needs_human, [])

    def test_retry_exhausted_needs_human(self):
        outcome, client = self._draft_all([_batch(BAD_DRAFT)] * 3)
        self.assertEqual(client.calls, 3)
        self.assertEqual(outcome.drafts, [])
        self.assertEqual(len(outcome.needs_human), 1)
        self.assertIn("打回重试耗尽", outcome.needs_human[0].reasons[0])
        self.assertTrue(any("未点名段落" in x for x in outcome.needs_human[0].reasons))

    def test_llm_error_needs_human(self):
        outcome, client = self._draft_all([RuntimeError("ollama down")])
        self.assertEqual(outcome.drafts, [])
        self.assertEqual(len(outcome.needs_human), 1)
        self.assertIn("LLM 调用失败", outcome.needs_human[0].reasons[0])

    def test_empty_edits_needs_human(self):
        outcome, _ = self._draft_all([json.dumps({"edits": []})])
        self.assertEqual(outcome.drafts, [])
        self.assertIn("edits 为空", outcome.needs_human[0].reasons[0])

    def test_outcome_contract(self):
        outcome, _ = self._draft_all([_batch(GOOD_DRAFT)])
        DraftOutcome.model_validate(outcome.model_dump(mode="json"))

    def test_path_filter_skips_other_nodes(self):
        self.findings.append(NodeFinding(path="X/other", kind="snapshot_stale",
                                         evidence="快照日期 2026-01-01，距今 343 天 > 90"))
        outcome, client = self._draft_all([_batch(GOOD_DRAFT)], path_filter="X/leaf")
        self.assertEqual(client.calls, 1)
        self.assertEqual([d.path for d in outcome.drafts], ["X/leaf"])


PARENT_README = """# X

路径：X
定位：测试一级

## 子节点

- [leaf/](leaf/) — 测试叶
"""


class V6NewNodeFixture(DraftFixture):
    def setUp(self):
        super().setUp()
        (self.dir / "tree/X/README.md").write_text(PARENT_README, encoding="utf-8")
        self.index = TreeIndex(self.dir / "tree")

    def _new_node_batch(self, name="新叶"):
        readme = (f"# {name}\n\n路径：X/{name}\n定位：新增节点\n"
                  f"来源：实测 TOOL:cat；FILE:/etc/passwd\n验证：2026-12-10\n\n"
                  f"## 历史实测（快照，勿作现状）\n\n快照日期：2026-12-10\n\n"
                  f"```\ncat /etc/passwd\n```\n")
        keys = ("intent: 多大\nalias: 占多大空间\nkeys: qsize\n"
                "route: 测试→X/leaf\nscope: 本节点回答：测试\nnot: 无\n")
        parent = PARENT_README + f"- [{name}/]({name}/) — 新增\n"
        return json.dumps({"edits": [
            {"path": f"X/{name}", "file": "README.md", "new_text": readme,
             "rationale": "内容无法归入现有节点，新建", "claims": []},
            {"path": f"X/{name}", "file": "keys.md", "new_text": keys,
             "rationale": "新节点配套词表", "claims": []},
            {"path": "X", "file": "README.md", "new_text": parent,
             "rationale": "子节点清单登记新节点", "claims": []},
        ]}, ensure_ascii=False)


    def test_new_section_normalized_to_pass(self):
        bad = GOOD_DRAFT.replace(
            "## 正文",
            "## 快照（2026-12-10 复测）\n\n- 复测：计数 214\n\n## 正文")
        client = FakeClient([_batch(bad)])
        outcome = draft_all(self.index, self.probes, self.findings, client=client,
                            today=date(2026, 12, 10))
        self.assertEqual(len(outcome.drafts), 1)
        self.assertTrue(all(r.passed for r in outcome.reports),
                        [r.rejects for r in outcome.reports if not r.passed])
        text = outcome.drafts[0].new_text
        self.assertNotIn("## 快照（2026-12-10 复测）", text)
        self.assertIn("- 复测：计数 214", text)
        self.assertLess(text.index("- 复测：计数 214"),
                        text.index("## 正文"), "复测行应移至既有快照节内")


class TestNormalizeSnapSections(DraftFixture):
    def test_no_new_section_untouched(self):
        from treebuilder.draft import normalize_snap_sections
        out = normalize_snap_sections(LEAF_README, GOOD_DRAFT, date(2026, 12, 10))
        self.assertEqual(out, GOOD_DRAFT)

    def test_no_orig_snapshot_untouched(self):
        from treebuilder.draft import normalize_snap_sections
        orig = "# 无快照节\n\n## 正文\n\n```\ncat x\n```\n"
        new = orig + "\n## 快照（复测）\n- x\n"
        self.assertEqual(normalize_snap_sections(orig, new, date(2026, 12, 10)), new)


class TestV6NewNode(V6NewNodeFixture):
    def test_new_node_batch_accepted_end_to_end(self):
        client = FakeClient([self._new_node_batch()])
        outcome = draft_all(self.index, self.probes, self.findings, client=client)
        self.assertEqual(len(outcome.drafts), 3)
        self.assertTrue(all(r.passed for r in outcome.reports),
                        [r.rejects for r in outcome.reports if not r.passed])
        self.assertEqual(outcome.needs_human, [])
        self.assertEqual(sorted(d.path for d in outcome.drafts), ["X", "X/新叶", "X/新叶"])

    def test_new_node_quota_excess_downgraded(self):
        client = FakeClient([self._new_node_batch()] * 3)
        outcome = draft_all(self.index, self.probes, self.findings,
                            client=client, new_node_quota=0)
        self.assertEqual(outcome.drafts, [])
        self.assertEqual(len(outcome.needs_human), 1)
        self.assertTrue(any("N6" in x for x in outcome.needs_human[0].reasons))


if __name__ == "__main__":
    unittest.main()
