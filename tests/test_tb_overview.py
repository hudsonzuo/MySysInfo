import unittest
from pathlib import Path
import tempfile

from mysysinfo.treeindex import TreeIndex

from mysysinfo.composer import _has_curated_commands, _overview_hint, build_user_c
from mysysinfo.understanding import PathScore, UOut

AGG_NO_FENCE = """# 聚合

路径：X/聚合
定位：概览

## 子节点

- [leaf/](leaf/) — 实测叶
"""

AGG_WITH_FENCE = """# 聚合

路径：X/聚合2
定位：概览

## 子节点

- [leaf/](leaf/) — 实测叶

```
df -h
```
"""


def _u(path, leaf=True):
    return UOut(restated="r", domain="in",
                paths=[PathScore(path=path, conformity=95, leaf=leaf)],
                expected_kids=[])


class TestOverviewHint(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name) / "tree"
        for rel, text in [("X/聚合", AGG_NO_FENCE), ("X/聚合2", AGG_WITH_FENCE),
                          ("X/聚合/leaf", "# 实测叶\n\n```\ncat x\n```\n")]:
            (root / rel).mkdir(parents=True, exist_ok=True)
            (root / rel / "README.md").write_text(text, encoding="utf-8")
        self.index = TreeIndex(root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_has_curated_commands(self):
        self.assertFalse(_has_curated_commands(AGG_NO_FENCE))
        self.assertTrue(_has_curated_commands(AGG_WITH_FENCE))

    def test_aggregating_no_fence_gets_hint(self):
        self.assertIn("概览级探测声明", _overview_hint(_u("X/聚合"), self.index))

    def test_aggregating_with_fence_no_hint(self):
        self.assertEqual(_overview_hint(_u("X/聚合2"), self.index), "")

    def test_plain_leaf_no_hint(self):
        self.assertEqual(_overview_hint(_u("X/聚合/leaf"), self.index), "")

    def test_nonleaf_path_no_hint(self):
        self.assertEqual(_overview_hint(_u("X/不存在", leaf=False), self.index), "")

    def test_prompt_injection(self):
        msg = build_user_c("系统健康吗", _u("X/聚合"), None, [], self.index)
        self.assertIn("概览级探测声明", msg)
        self.assertIn("细化建议", msg)
        msg2 = build_user_c("系统健康吗", _u("X/聚合2"), None, [], self.index)
        self.assertNotIn("概览级探测声明", msg2)


if __name__ == "__main__":
    unittest.main()
