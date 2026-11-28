import tempfile
import unittest
from pathlib import Path

from mysysinfo.composer import ComposeResult
from mysysinfo.repl import Repl
from mysysinfo.session import Session, SessionStore


class FakeAgent:
    def __init__(self):
        self.last = type("L", (), {"u": None, "plan": None, "exec": [], "collab": None})()
        self.questions = []
        self.collab_client = None

    def chat(self, question):
        self.questions.append(question)
        return ComposeResult(
            reply=f"【问题】{question}\n【分析与工具调用】析\n【回答】答\n【符合度】80%",
            conformity=80, path_score=80, tool_score=80, self_score=80,
            tool_mode=True, capability_notes=["工具未安装：dig（已终端求助）"],
            answer="答", analysis="析",
        )


class TestRepl(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = SessionStore(base_dir=Path(self.tmp.name))
        self.agent = FakeAgent()
        self.repl = Repl(agent=self.agent, store=self.store)

    def tearDown(self):
        self.tmp.cleanup()

    def test_question_recorded_and_reply_appended(self):
        out = self.repl.handle("内存占用高吗")
        self.assertIn("【回答】答", out)
        self.assertIn("【工具能力拓展】", out)
        self.assertEqual(len(self.repl.session.turns), 1)
        self.assertTrue(self.repl.session.dirty)
        self.assertEqual(self.repl.session.topic, "内存占用高吗")

    def test_save_and_history(self):
        self.repl.handle("磁盘空间还剩多少")
        out = self.repl.handle("/save")
        self.assertIn("会话已保存：", out)
        self.assertIn("-01", out)
        hist = self.repl.handle("/history")
        self.assertIn("-01", hist)
        self.assertIn("磁盘空间还剩多少", hist)
        hist2 = self.repl.handle("/history 无匹配关键词")
        self.assertIn("（无缓存会话）", hist2)

    def test_ttl_command(self):
        out = self.repl.handle("/ttl 60")
        self.assertIn("60 天", out)
        self.assertEqual(self.store.ttl_days(), 60)
        bad = self.repl.handle("/ttl abc")
        self.assertIn("用法", bad)

    def test_load(self):
        s = Session()
        from test_session import fake_parts

        s.add_turn("内存占用？", *fake_parts())
        sid = self.store.save(s)
        out = self.repl.handle(f"/load {sid}")
        self.assertIn("已加载", out)
        self.assertEqual(self.repl.session.id, sid)
        self.repl.handle("再来一问")
        self.assertEqual(len(self.repl.session.turns), 2)
        miss = self.repl.handle("/load 20990101-01")
        self.assertIn("未找到", miss)

    def test_quit_flow_with_dirty_hint(self):
        self.repl.handle("先问一句")
        out = self.repl.handle("/quit")
        self.assertIn("未保存", out)
        self.assertFalse(self.repl.should_quit)
        out2 = self.repl.handle("/quit")
        self.assertTrue(self.repl.should_quit)

    def test_quit_clean_exits_directly(self):
        out = self.repl.handle("/quit")
        self.assertTrue(self.repl.should_quit)

    def test_collab_stub_degrades_to_ask(self):
        out = self.repl.handle("/collab 帮我查天气")
        self.assertIn("协作模块未启用", out)
        self.assertIn("【回答】答", out)

    def test_unknown_command_falls_back_to_question(self):
        # U2 伴生（第六轮检查）：未知 /xx 回退为提问（防 "/var/log 最大文件？"被误路由）
        out = self.repl.handle("/whatever 是什么")
        self.assertIn("【回答】", out)  # 走了问答路径而非命令路径

    def test_help(self):
        out = self.repl.handle("/help")
        for c in ("/save", "/history", "/ttl", "/load", "/collab", "/quit"):
            self.assertIn(c, out)


if __name__ == "__main__":
    unittest.main()
