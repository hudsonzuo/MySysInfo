import gzip
import tempfile
import unittest
from pathlib import Path

from mysysinfo.treeindex import TreeIndex

from treebuilder.gaps import bucketize, collect_gaps, list_man_pages

README = """# 测试叶

路径：X/leaf
定位：测试

来源：实测 TOOL:cat, ls

## 正文

```
cat /etc/passwd
```

- 检索可用 grep 配合过滤
"""


class TestListManPages(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.man = Path(self.tmp.name) / "man"
        d1 = self.man / "man1"
        d8 = self.man / "man8"
        d1.mkdir(parents=True)
        d8.mkdir()
        import bz2
        (d1 / "foo.1.gz").write_bytes(gzip.compress(b".TH FOO 1\n.SH NAME\nfoo \\- a foo tool\n"))
        with bz2.open(d8 / "bar.8.bz2", "wt") as f:
            f.write(".TH BAR 8\n.SH NAME\nbar \\- admin bar tool\n")
        (d1 / "perl5201x.1.gz").write_bytes(gzip.compress(b".TH X 1\n.SH NAME\njunk\n"))
        (d1 / "baz.1").write_text(".TH BAZ 1\n.SH NAME\nbaz \\- plain tool\n")

    def tearDown(self):
        self.tmp.cleanup()

    def test_sections_and_desc(self):
        pages = list_man_pages(self.man)
        self.assertEqual(pages["foo"], ("man1", "foo \\- a foo tool"))
        self.assertEqual(pages["bar"], ("man8", "bar \\- admin bar tool"))
        self.assertEqual(pages["baz"][0], "man1")

    def test_version_junk_filtered(self):
        pages = list_man_pages(self.man)
        self.assertNotIn("perl5201x", pages)


class TestCollectGaps(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        (root / "tree/X/leaf").mkdir(parents=True)
        (root / "tree/X/leaf/README.md").write_text(README, encoding="utf-8")
        self.index = TreeIndex(root / "tree")
        self.man = root / "man"
        (self.man / "man1").mkdir(parents=True)
        (self.man / "man8").mkdir()
        (self.man / "man1/cat.1.gz").write_bytes(
            gzip.compress(b".TH CAT 1\n.SH NAME\ncat \\- concatenate files\n"))
        (self.man / "man1/grep.1.gz").write_bytes(
            gzip.compress(b".TH GREP 1\n.SH NAME\ngrep \\- search a file for pattern\n"))
        (self.man / "man1/curl.1.gz").write_bytes(
            gzip.compress(b".TH CURL 1\n.SH NAME\ncurl \\- transfer a URL\n"))
        (self.man / "man8/arp.8.gz").write_bytes(
            gzip.compress(b".TH ARP 8\n.SH NAME\narp \\- arp daemon for network\n"))
        (self.man / "man1/frobnicate.1.gz").write_bytes(
            gzip.compress(b".TH F 1\n.SH NAME\nfrobnicate \\- frob the widget\n"))

    def tearDown(self):
        self.tmp.cleanup()

    def test_declared_and_mentioned(self):
        data = collect_gaps(self.index, self.man)
        self.assertEqual(data["total"], 5)
        self.assertEqual(data["declared"], 1)          # cat（ls 无 man 页不计）
        rows = {r["tool"]: r for r in data["rows"]}
        self.assertEqual(rows["grep"]["status"], "已提及未声明")  # README 正文提及
        self.assertEqual(rows["curl"]["status"], "完全无涉")
        self.assertEqual(rows["arp"]["suggest_domain"], "net-网络")
        self.assertEqual(rows["curl"]["suggest_domain"], "net-网络")
        self.assertEqual(rows["frobnicate"]["suggest_domain"], "未定（人工判域）")
        self.assertEqual(rows["arp"]["section"], "man8")

    def test_man8_sorted_first(self):
        data = collect_gaps(self.index, self.man)
        self.assertEqual(data["rows"][0]["tool"], "arp")


class TestBucketize(unittest.TestCase):
    def test_examples(self):
        self.assertEqual(bucketize("nft", "nft - packet filtering"), "net-网络")
        self.assertEqual(bucketize("sar", "sar - system activity report"), "health-系统健康")
        self.assertEqual(bucketize("systemd-run", "run programs in scope"), "OS-基础信息")
        self.assertEqual(bucketize("widgetfrob", "quantum gizmo"), "未定（人工判域）")

    def test_mkfs_ext4_survives_but_version_junk_filtered(self):
        from treebuilder.gaps import _version_junk
        self.assertFalse(_version_junk("mkfs.ext4"))
        self.assertFalse(_version_junk("sha256sum"))
        self.assertTrue(_version_junk("perl5201x"))
        self.assertTrue(_version_junk("foo2"))


if __name__ == "__main__":
    unittest.main()
