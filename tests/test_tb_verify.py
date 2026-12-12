import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from mysysinfo.treeindex import TreeIndex

from treebuilder.contract import Claim, DraftEdit, NodeFinding, ProbeResult, VerifyReport
from treebuilder.verify import verify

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

OTHER_README = """# other

路径：X/other
定位：测试二
来源：实测 TOOL:cat
验证：2026-01-01

## 历史实测（快照，勿作现状）

快照日期：2026-01-01
再验证命令：bad_cmd

## 正文

```
cat /etc/passwd
```
"""

PARENT_README = """# X

路径：X
定位：测试一级

## 子节点

- [leaf/](leaf/) — 测试叶
"""

NEW_CHILD_README = """# 新叶

路径：X/新叶
定位：新增
来源：实测 TOOL:cat；FILE:/etc/passwd
验证：2026-12-10

## 历史实测（快照，勿作现状）

快照日期：2026-12-10

```
cat /etc/passwd
```
"""

NEW_CHILD_KEYS = """intent: 多大
alias: 占多大空间
keys: qsize
route: 磁盘空间→X/leaf
scope: 本节点回答：测试新增
not: 无
"""


class VerifyFixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        root = self.dir / "tree"
        for rel, text in [("X/leaf", LEAF_README), ("X/other", OTHER_README),
                          ("X", PARENT_README)]:
            (root / rel).mkdir(parents=True, exist_ok=True)
            (root / rel / "README.md").write_text(text, encoding="utf-8")
        self.index = TreeIndex(root)
        self.probes = self._probes()
        self.findings = [NodeFinding(path="X/leaf", kind="file_gone",
                                     evidence="声明源路径不存在：/gone/path")]

    def tearDown(self):
        self.tmp.cleanup()

    def _probes(self):
        def out(name, text):
            f = self.dir / name
            f.write_text(text, encoding="utf-8")
            return str(f)

        return [
            ProbeResult(path="X/leaf", cmd="cat /etc/passwd", exit=0, status="ok",
                        out_path=out("p1.out", "root:x:0:0\n214 files\n"),
                        ran_at=datetime(2026, 12, 10)),
            ProbeResult(path="X/leaf", cmd="bad_cmd", exit=1, status="ok",
                        out_path=out("p2.out", "boom"),
                        ran_at=datetime(2026, 12, 10)),
            ProbeResult(path="X/other", cmd="failing_probe_cmd", exit=1, status="ok",
                        out_path=out("p3.out", "fail"),
                        ran_at=datetime(2026, 12, 10)),
        ]

    def _draft(self, new_text, path="X/leaf", file="README.md", claims=()):
        return DraftEdit(path=path, file=file, new_text=new_text,
                         rationale="测试", claims=list(claims))

    def _run(self, drafts, probes_override=None, **kw):
        return verify(self.index, drafts, probes_override or self.probes,
                      self.findings, **kw)

    def _one(self, drafts, probes_override=None, **kw):
        reports = self._run(drafts, probes_override=probes_override, **kw)
        self.assertEqual(len(reports), len(drafts))
        return reports[0]


class TestW1(VerifyFixture):
    def test_invented_command_rejected(self):
        d = LEAF_README.replace("cat /etc/passwd\n", "cat /etc/passwd\nequery list --bogus\n")
        r = self._one([self._draft(d)])
        self.assertFalse(r.gates["W1"].passed)
        self.assertIn("命令无溯源", r.rejects[0])

    def test_probed_failing_command_rejected(self):
        d = OTHER_README.replace("```\ncat /etc/passwd\n```", "```\ncat /etc/passwd\nfailing_probe_cmd\n```")
        r = self._one([self._draft(d, path="X/other")])
        self.assertFalse(r.gates["W1"].passed)
        self.assertTrue(any("已探测但失败" in x for x in r.rejects))

    def test_original_and_probed_ok_pass(self):
        r = self._one([self._draft(LEAF_README)])
        self.assertTrue(r.gates["W1"].passed)


class TestW2(VerifyFixture):
    def test_claim_value_not_in_output_rejected(self):
        d = LEAF_README.replace("214", "777")
        draft = self._draft(d, claims=[Claim(value="777", source_cmd="cat /etc/passwd")])
        r = self._one([draft])
        self.assertFalse(r.gates["W2"].passed)
        self.assertTrue(any("Claim 值 777" in x for x in r.rejects))

    def test_claim_unknown_cmd_rejected(self):
        draft = self._draft(LEAF_README, claims=[Claim(value="214", source_cmd="nope_cmd")])
        r = self._one([draft])
        self.assertTrue(any("溯源命令未探测" in x for x in r.rejects))

    def test_unclaimed_number_rejected(self):
        d = LEAF_README.replace("| 计数 | 214 |", "| 计数 | 214 |\n| 新值 | 888 |")
        r = self._one([self._draft(d)])
        self.assertFalse(r.gates["W2"].passed)
        self.assertTrue(any("888 无溯源" in x for x in r.rejects))

    def test_new_number_in_output_without_claim_passes(self):
        out = self.dir / "ethtool.out"
        out.write_text("Speed: 2500Mb/s\n", encoding="utf-8")
        probes = [ProbeResult(path="X/leaf", cmd="ethtool enp2s0", exit=0, status="ok",
                              out_path=str(out), ran_at=datetime(2026, 12, 10))]
        d = LEAF_README.replace("| 计数 | 214 |", "| 计数 | 214 |\n| 速率 | 2500 |")
        r = self._one([self._draft(d)], probes_override=probes)
        self.assertTrue(r.gates["W2"].passed, r.rejects)

    def test_new_number_with_valid_claim_passes(self):
        d = LEAF_README.replace("| 计数 | 214 |", "| 计数 | 214 |\n| 新值 | 214 |")
        draft = self._draft(d, claims=[Claim(value="214", source_cmd="cat /etc/passwd")])
        r = self._one([draft])
        self.assertTrue(r.gates["W2"].passed, r.rejects)

    def test_substring_number_not_word_rejected(self):
        out = self.dir / "ver.out"
        out.write_text("app-doc/info-manual-30.2\n", encoding="utf-8")
        probes = [ProbeResult(path="X/leaf", cmd="pkg_probe", exit=0, status="ok",
                              out_path=str(out), ran_at=datetime(2026, 12, 10))]
        d = LEAF_README.replace("| 计数 | 214 |", "| 计数 | 214 |\n| 版本数 | 30 |")
        draft = self._draft(d, claims=[Claim(value="30", source_cmd="pkg_probe")])
        r = self._one([draft], probes_override=probes)
        self.assertFalse(r.gates["W2"].passed)
        self.assertTrue(any("Claim 值 30" in x for x in r.rejects))

    def test_probed_backed_number_passes(self):
        d = LEAF_README.replace("| 计数 | 214 |", "| 计数 | 214 |\n| 文件数 | 214 |")
        r = self._one([self._draft(d)])
        self.assertTrue(r.gates["W2"].passed)


class TestW3(VerifyFixture):
    def test_prose_drift_rejected(self):
        d = LEAF_README.replace("定位：测试", "定位：被改写")
        r = self._one([self._draft(d)])
        self.assertFalse(r.gates["W3"].passed)
        self.assertTrue(any("未点名段落被改动" in x for x in r.rejects))

    def test_snapshot_update_passes(self):
        d = LEAF_README.replace("快照日期：2026-01-01", "快照日期：2026-12-10") \
                       .replace("验证：2026-01-01", "验证：2026-12-10")
        r = self._one([self._draft(d)])
        self.assertTrue(r.passed, r.rejects)

    def test_anchored_source_line_change_passes(self):
        d = LEAF_README.replace("FILE:/gone/path", "")
        r = self._one([self._draft(d)])
        self.assertTrue(r.passed, r.rejects)

    def test_snapshot_block_missing_markers_rejected(self):
        d = LEAF_README.replace("## 历史实测（快照，勿作现状）\n\n快照日期：2026-01-01",
                                "## 历史实测（快照）\n")
        r = self._one([self._draft(d)])
        self.assertFalse(r.gates["W3"].passed)
        self.assertTrue(any("快照日期" in x for x in r.rejects))

    def test_insert_in_protected_zone_rejected(self):
        d = LEAF_README.replace("## 正文\n", "## 正文\n\n插入的散文段落。\n")
        r = self._one([self._draft(d)])
        self.assertFalse(r.gates["W3"].passed)
        self.assertTrue(any("非白名单区插入" in x for x in r.rejects))

    def test_keys_draft_on_existing_rejected(self):
        r = self._one([self._draft("keys: x\n", file="keys.md")])
        self.assertFalse(r.passed)
        self.assertTrue(any("keys.md 不产草稿" in x for x in r.rejects))

    def test_bad_verify_line_rejected(self):
        d = LEAF_README.replace("验证：2026-01-01", "验证：不合法")
        r = self._one([self._draft(d)])
        self.assertFalse(r.passed)
        self.assertTrue(any("验证行格式非法" in x for x in r.rejects))

    def test_snap_rows_append_only(self):
        d = LEAF_README.replace("| 计数 | 214 |", "| 计数 | 214 |\n| 复测 | 214 |")
        r = self._one([self._draft(d)])
        self.assertTrue(r.passed, r.rejects)

    def test_snap_row_rewrite_rejected(self):
        d = LEAF_README.replace("| 计数 | 214 |", "| 计数 | 214（旧） |")
        r = self._one([self._draft(d)])
        self.assertFalse(r.passed)
        self.assertTrue(any("快照旧行须逐字保留" in x for x in r.rejects))

    def test_new_snap_section_header_rejected(self):
        d = LEAF_README + "\n## 快照（2026-12-12 复测）\n\n- 复测：计数 214\n"
        r = self._one([self._draft(d)])
        self.assertFalse(r.passed)
        self.assertTrue(any("新增快照节头" in x for x in r.rejects))

    def test_same_header_continuation_passes(self):
        d = LEAF_README.replace(
            "| 计数 | 214 |",
            "| 计数 | 214 |\n\n## 历史实测（快照，勿作现状）\n\n快照日期：2026-12-10\n| 复测 | 214 |")
        r = self._one([self._draft(d)])
        self.assertTrue(r.passed, r.rejects)

    def test_report_contract_roundtrip(self):
        r = self._one([self._draft(LEAF_README.replace("定位：测试", "定位：改"))])
        VerifyReport.model_validate(r.model_dump(mode="json"))


class TestNewNode(VerifyFixture):
    def _new_child_drafts(self, name="新叶"):
        readme = NEW_CHILD_README.replace("X/新叶", f"X/{name}").replace("# 新叶", f"# {name}")
        return [self._draft(readme, path=f"X/{name}"),
                self._draft(NEW_CHILD_KEYS, path=f"X/{name}", file="keys.md")]

    def _parent_draft_with(self, name="新叶"):
        d = PARENT_README + f"- [{name}/]({name}/) — 新增\n"
        return self._draft(d, path="X")

    def test_n1_level1_frozen(self):
        r = self._one([self._draft(NEW_CHILD_README, path="newtop")])
        self.assertTrue(any("N1 一级节点冻结" in x for x in r.rejects))

    def test_n1_parent_missing(self):
        r = self._one([self._draft(NEW_CHILD_README, path="X/nope/child")])
        self.assertTrue(any("N1 父节点不在索引" in x for x in r.rejects))

    def test_n2_missing_field_rejected(self):
        bad = NEW_CHILD_README.replace("定位：新增\n", "")
        r = self._one([self._draft(bad, path="X/新叶")])
        self.assertTrue(any("N2" in x for x in r.rejects))

    def test_n2_keys_missing_field_rejected(self):
        bad_keys = NEW_CHILD_KEYS.replace("not: 无\n", "")
        r = self._one([self._draft(bad_keys, path="X/新叶", file="keys.md")])
        self.assertTrue(any("not" in x and "N2" in x for x in r.rejects))

    def test_n3_duplicate_sibling_rejected(self):
        r = self._one([self._draft(NEW_CHILD_README, path="X/le af")])
        self.assertTrue(any("N3 与既有兄弟重名" in x for x in r.rejects))

    def test_n5_missing_parent_draft_rejected(self):
        reports = self._run(self._new_child_drafts())
        self.assertFalse(all(r.passed for r in reports))
        self.assertTrue(any("N5" in x for r in reports for x in r.rejects))

    def test_full_new_node_batch_passes(self):
        drafts = self._new_child_drafts() + [self._parent_draft_with()]
        reports = self._run(drafts)
        for r, d in zip(reports, drafts):
            self.assertTrue(r.passed, f"{d.path}/{d.file}: {r.rejects}")

    def test_n6_over_quota_downgraded(self):
        drafts = (self._new_child_drafts("新叶") + self._new_child_drafts("新叶乙")
                  + [self._parent_draft_with("新叶"), self._parent_draft_with("新叶乙")])
        reports = self._run(drafts, new_node_quota=1)
        quota_rejected = [r for r in reports if any("N6" in x for x in r.rejects)]
        self.assertEqual(len(quota_rejected), 2)
        self.assertTrue(all(not r.passed for r in quota_rejected))
        ok = [r for r in reports if r.passed]
        self.assertEqual(len(ok), 4)
        self.assertEqual({r.path for r in ok}, {"X/新叶", "X"})

    def test_new_node_invented_command_rejected(self):
        bad = NEW_CHILD_README.replace("cat /etc/passwd\n", "wc -l /etc/hostname\n")
        r = self._one([self._draft(bad, path="X/新叶")])
        self.assertFalse(r.gates["W1"].passed)


if __name__ == "__main__":
    unittest.main()
