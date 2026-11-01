import json
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from mysysinfo.composer import ComposeResult
from mysysinfo.executor import ExecResult
from mysysinfo.planner import PlanResult, PlannedCommand
from mysysinfo.session import Session, SessionStore
from mysysinfo.understanding import PathScore, UOut


def fake_parts():
    u = UOut(restated="重述", domain="in",
             paths=[PathScore(path="net-网络/通达检查", conformity=90, leaf=True)],
             expected_kids=[])
    plan = PlanResult(
        commands=[PlannedCommand(cmd="free -h", purpose="内存", source_path="net-网络/通达检查")],
        blocked=[("rm -rf /", "禁用命令 rm")],
    )
    execs = [ExecResult(cmd="free -h", purpose="内存", status="ok", exit_code=0,
                        duration_ms=5, output="x" * 500)]
    cr = ComposeResult(reply="【问题】重述\n【回答】答", conformity=88, path_score=90,
                       tool_score=85, self_score=90, tool_mode=True,
                       capability_notes=["工具未安装：dig（已终端求助）"], answer="答", analysis="析")
    return u, plan, execs, cr


class TestSessionStore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = SessionStore(base_dir=Path(self.tmp.name))

    def tearDown(self):
        self.tmp.cleanup()

    def test_next_id_sequence(self):
        self.assertTrue(self.store.next_id().endswith("-01"))
        (self.store.sessions_dir / f"{self.store.next_id()}.json").write_text("{}", encoding="utf-8")
        nid = self.store.next_id()
        self.assertTrue(nid.endswith("-02"))

    def test_save_load_roundtrip(self):
        s = Session()
        u, plan, execs, cr = fake_parts()
        s.add_turn("内存占用？", u, plan, execs, cr)
        sid = self.store.save(s)
        self.assertTrue(sid.endswith("-01"))
        self.assertEqual(s.topic, "内存占用？")
        loaded = self.store.load(sid)
        self.assertEqual(loaded.id, sid)
        self.assertEqual(loaded.topic, "内存占用？")
        t = loaded.turns[0]
        self.assertEqual(t["commands"][0]["cmd"], "free -h")
        self.assertEqual(t["commands"][0]["status"], "ok")
        self.assertLessEqual(len(t["commands"][0]["output_brief"]), 200)
        self.assertEqual(t["conformity"], 88)
        self.assertEqual(t["capability_notes"], ["工具未安装：dig（已终端求助）"])
        self.assertEqual(t["tree_paths"][0]["path"], "net-网络/通达检查")
        self.assertFalse(loaded.dirty or s.dirty)

    def test_load_missing_and_corrupt(self):
        self.assertIsNone(self.store.load("20300101-99"))
        p = self.store.path_of("20300101-01")
        p.write_text("{broken json", encoding="utf-8")
        self.assertIsNone(self.store.load("20300101-01"))

    def test_list_sessions_marks_corrupt(self):
        s = Session()
        s.add_turn("内存占用？", *fake_parts())
        self.store.save(s)
        self.store.path_of("20300101-01").write_text("{bad", encoding="utf-8")
        rows = self.store.list_sessions()
        by_id = {r["id"]: r for r in rows}
        self.assertTrue(by_id["20300101-01"]["corrupt"])
        saved_id = [r["id"] for r in rows if not r["corrupt"] and r["turns"] == 1]
        self.assertEqual(len(saved_id), 1)
        row = by_id[saved_id[0]]
        self.assertEqual(row["avg_conformity"], 88)
        self.assertEqual(row["max_conformity"], 88)

    def test_ttl_persist_and_purge(self):
        self.assertEqual(self.store.ttl_days(), 30)
        self.store.set_ttl(7)
        self.assertEqual(self.store.ttl_days(), 7)

        s_old = Session()
        s_old.add_turn("内存占用？", *fake_parts())
        self.store.save(s_old)
        data = json.loads(self.store.path_of(s_old.id).read_text(encoding="utf-8"))
        data["updated_at"] = (datetime.now() - timedelta(days=10)).isoformat(timespec="seconds")
        self.store.path_of(s_old.id).write_text(json.dumps(data), encoding="utf-8")

        s_new = Session()
        s_new.add_turn("内存占用？", *fake_parts())
        self.store.save(s_new)

        removed = self.store.purge_expired()
        self.assertEqual(removed, 1)
        self.assertIsNone(self.store.load(s_old.id))
        self.assertIsNotNone(self.store.load(s_new.id))

    def test_overwrite_save_keeps_id(self):
        s = Session()
        s.add_turn("内存占用？", *fake_parts())
        sid = self.store.save(s)
        s.add_turn("内存占用？", *fake_parts())
        sid2 = self.store.save(s)
        self.assertEqual(sid, sid2)
        self.assertEqual(len(self.store.load(sid).turns), 2)


if __name__ == "__main__":
    unittest.main()
