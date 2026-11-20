import unittest

from pydantic import ValidationError

from mysysinfo.contract import CmdSeg, S1Out, StagedTool, Tool, import_tools
from mysysinfo.treeindex import TreeIndex


def tool(name, args=(), env=None, discard="", more_segs=()):
    segs = [CmdSeg(name=name, args=list(args))]
    segs += [CmdSeg(**s) for s in more_segs]
    return Tool(segs=segs, env=env or {}, discard=discard)


class TestValidators(unittest.TestCase):
    def test_name_rejects_path_space_dash(self):
        for bad in ("/bin/rm", "./x", "a b", "", "-x", "$CMD"):
            with self.assertRaises(ValidationError, msg=bad):
                CmdSeg(name=bad)

    def test_segs_depth_bounds(self):
        with self.assertRaises(ValidationError):
            Tool(segs=[])
        segs = [CmdSeg(name="a", args=[])] * 5
        with self.assertRaises(ValidationError):
            Tool(segs=segs)

    def test_discard_whitelist_is_type(self):
        with self.assertRaises(ValidationError):
            Tool(segs=[CmdSeg(name="a")], discard="> /tmp/f")

    def test_env_key_and_newline(self):
        with self.assertRaises(ValidationError):
            Tool(segs=[CmdSeg(name="a")], env={"1A": "x"})
        with self.assertRaises(ValidationError):
            CmdSeg(name="a", args=["x\ny"])

    def test_needs_adapt_mechanical(self):
        self.assertTrue(tool("lscpu", ["<iface>"]).needs_adapt())
        self.assertTrue(tool("top").needs_adapt())
        self.assertFalse(tool("lscpu", ["-h"]).needs_adapt())

    def test_needs_adapt_bare_placeholder_forms(self):
        self.assertTrue(tool("equery", ["size", "PKG"]).needs_adapt())
        self.assertTrue(tool("smartctl", ["-a", "/dev/sdX"]).needs_adapt())
        self.assertFalse(tool("nmcli", ["-f", "SSID,SIGNAL,SECURITY", "dev", "wifi"]).needs_adapt())

    def test_glob_not_quoted_in_canonical(self):
        ts = import_tools("grep -l Categories= /usr/share/applications/*.desktop")
        self.assertIn("*.desktop", ts[0].cmd)
        self.assertNotIn("'*.desktop'", ts[0].cmd)
        ts2 = import_tools("ls /etc/systemd/system/*.wants/")
        self.assertNotIn("'*.wants", ts2[0].cmd)

    def test_glob_arg_without_slash_quoted(self):
        # F3：equery list * 的 * 不含 / → 加引号（命令参数字面传递，防 shell 展开）
        t = Tool(segs=[CmdSeg(name="equery", args=["list", "*"])])
        self.assertIn("'*'", t.cmd)

    def test_glob_path_with_slash_not_quoted(self):
        # F3：/etc/systemd/system/*.wants/ 的 * 含 / → 不加引号（文件路径 glob 展开）
        t = Tool(segs=[CmdSeg(name="ls", args=["/etc/systemd/system/*.wants/"])])
        self.assertNotIn("'*", t.cmd)

    def test_glob_with_injection_still_quoted(self):
        t = Tool(segs=[CmdSeg(name="echo", args=["a*;rm"])])
        self.assertIn("'a*;rm'", t.cmd)


class TestSerialization(unittest.TestCase):
    def test_canonical_forms(self):
        cases = [
            (tool("lscpu"), "lscpu"),
            (tool("lscpu", ["-h"]), "lscpu -h"),
            (tool("lscpu", env={"LC_ALL": "C"}, more_segs=({"name": "grep", "args": ["Model"]},)),
             "LC_ALL=C lscpu | grep Model"),
            (tool("du", ["-sh", "/var"], discard="2>&1"), "du -sh /var 2>&1"),
        ]
        for t, want in cases:
            self.assertEqual(t.cmd, want)

    def test_roundtrip_via_importer(self):
        for line in ("lscpu", "LC_ALL=C lscpu | grep Model", "du -sh /var 2>&1",
                     "systemctl --failed --no-pager",
                     "cat a 2>/dev/null | grep x"):
            tools = import_tools(line)
            self.assertEqual(len(tools), 1, line)
            canonical = tools[0].cmd
            again = import_tools(canonical)
            self.assertEqual(again[0].cmd, canonical, line)


class TestImporter(unittest.TestCase):
    def test_env_and_pipe(self):
        ts = import_tools("LC_ALL=C lscpu | grep Model")
        self.assertEqual(ts[0].env, {"LC_ALL": "C"})
        self.assertEqual([s.name for s in ts[0].segs], ["lscpu", "grep"])

    def test_split_ops_make_multiple_tools(self):
        ts = import_tools("ip link show wlo1 && ip addr show wlo1")
        self.assertEqual(len(ts), 2)
        ts = import_tools("a; b")
        self.assertEqual(len(ts), 2)

    def test_discard_variants(self):
        for line, d in (("cat a 2>/dev/null", "2>/dev/null"),
                        ("cat a >/dev/null", ">/dev/null"),
                        ("cat a 2>&1", "2>&1")):
            ts = import_tools(line)
            self.assertEqual((len(ts), ts[0].discard), (1, d), line)

    def test_sudo_stripped(self):
        ts = import_tools("sudo lscpu")
        self.assertEqual(ts[0].segs[0].name, "lscpu")

    def test_sudo_flag_only_kept(self):
        ts = import_tools("sudo -l")
        self.assertEqual(ts[0].segs[0].name, "sudo")

    def test_variable_arg_quoted_not_expanded(self):
        ts = import_tools("echo $PATH")
        self.assertEqual(ts[0].cmd, "echo '$PATH'")

    def test_awk_field_syntax_imports(self):
        ts = import_tools("lshw -C memory | grep 'product' | awk '{print $3}'")
        self.assertEqual([sg.name for sg in ts[0].segs], ["lshw", "grep", "awk"])

    def test_contract_rejects(self):
        for line in ("echo x > /tmp/f",           # 文件重定向
                     "echo $(rm -rf /)",          # 替换体
                     "sleep 10 &",                # 后台
                     "echo 'unclosed",            # 引号不完整
                     "/bin/rm -rf x",             # 路径名
                     "cat a | grep x >| /tmp/f"):  # clobber
            self.assertEqual(import_tools(line), [], line)

    def test_multiple_distinct_discards_rejected(self):
        self.assertEqual(import_tools("cat a 2>/dev/null | grep x >/dev/null"), [])

    def test_stage_wrappers(self):
        s1 = S1Out(tools=[StagedTool(tool=tool("lscpu"), source="readme", needs_adapt=False)])
        self.assertEqual(s1.tools[0].tool.cmd, "lscpu")


class TestReadmeImportCoverage(unittest.TestCase):
    """141 份 README 全量导入验收：命令样行全部可解析或属已知契约外语法。"""

    def test_all_readmes_import(self):
        import re as _re
        idx = TreeIndex()
        span_re = _re.compile(r"`([^`\n]+)`")
        cmdish_re = _re.compile(r"^[A-Za-z][\w.-]*([ =]|$)")
        total = ok = 0
        unexpected: list[str] = []
        for path in sorted(idx.leaves):
            text = (idx.root / path / "README.md").read_text(encoding="utf-8", errors="replace")
            for m in span_re.finditer(text):
                span = m.group(1).strip()
                if (not span or not cmdish_re.match(span)
                        or _re.match(r"^[A-Za-z_][\w.\-]*=[^\s]*$", span)):
                    continue
                total += 1
                tools = import_tools(span)
                if tools:
                    ok += 1
                elif not any(k in span for k in (">", "$(", "&", "`", ";", ": ", "(", "$")):
                    unexpected.append(f"{path}: {span}")
        self.assertGreater(total, 100)
        self.assertEqual(unexpected, [], f"非已知契约外语法的解析失败：{unexpected[:10]}")
        self.assertGreaterEqual(ok / total, 0.8, f"可解析率过低：{ok}/{total}")


if __name__ == "__main__":
    unittest.main()
