import json
import os
import tempfile
import threading
import time
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from mysysinfo.collab import (
    AgentInfo,
    Channel,
    CollaborationClient,
    CollaborationServer,
    LineTooLong,
    Registry,
)
from mysysinfo.composer import ComposeResult


def write_peer(root: Path, agent_id: str, pid: int | None = None, heartbeat_age_s: int = 0,
               capabilities: list | None = None, status: str = "idle"):
    info = {
        "agent_id": agent_id, "name": agent_id.split("-")[0],
        "capabilities": capabilities or ["OS-基础信息", "net-网络"],
        "summary": "demo", "model": "x", "status": status,
        "pid": pid if pid is not None else os.getpid(),
        "started_at": datetime.now().isoformat(timespec="seconds"),
        "heartbeat_at": (datetime.now() - timedelta(seconds=heartbeat_age_s)).isoformat(timespec="seconds"),
    }
    (root / f"{agent_id}.json").write_text(json.dumps(info), encoding="utf-8")


class TestRegistry(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.reg = Registry("MySysInfo", root=self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_register_and_discover(self):
        p = self.reg.register()
        self.assertTrue(p.exists())
        write_peer(self.root, "Peer-100")
        found = self.reg.discover()
        self.assertEqual([i.agent_id for i in found], ["Peer-100"])

    def test_discover_filters(self):
        write_peer(self.root, "Dead-1", pid=2 ** 24 - 7)
        write_peer(self.root, "Stale-2", heartbeat_age_s=120)
        (self.root / "Broken-3.json").write_text("{bad", encoding="utf-8")
        write_peer(self.root, "Ok-4", capabilities=["net-网络"])
        write_peer(self.root, "Ok-5", capabilities=["safe-安全"])
        found = self.reg.discover()
        self.assertEqual({i.agent_id for i in found}, {"Ok-4", "Ok-5"})
        found2 = self.reg.discover(expect_kids=["safe-安全"])
        self.assertEqual([i.agent_id for i in found2], ["Ok-5"])

    def test_status_and_heartbeat(self):
        self.reg.register()
        self.reg.set_status("collaborating")
        data = json.loads((self.root / f"{self.reg.agent_id}.json").read_text(encoding="utf-8"))
        self.assertEqual(data["status"], "collaborating")
        old = data["heartbeat_at"]
        time.sleep(1.1)
        self.reg.heartbeat()
        data2 = json.loads((self.root / f"{self.reg.agent_id}.json").read_text(encoding="utf-8"))
        self.assertGreater(data2["heartbeat_at"], old)
        self.reg.unregister()
        self.assertFalse((self.root / f"{self.reg.agent_id}.json").exists())


class TestChannel(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "channels").mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_send_poll_incremental(self):
        a = Channel("A-1", "B-1", root=self.root)
        b = Channel("B-1", "A-1", root=self.root)
        a.send("can_help", {"task": "q"})
        a.send("task", {"q": 1})
        msgs = b.poll()
        self.assertEqual([m["type"] for m in msgs], ["can_help", "task"])
        self.assertEqual(b.poll(), [])
        self.assertEqual(msgs[0]["to"], "B-1")
        self.assertEqual(msgs[0]["seq"], 1)

    def test_receiver_filters_and_dedup(self):
        a = Channel("A-1", "B-1", root=self.root)
        b = Channel("B-1", "A-1", root=self.root)
        a.send("can_help", {})
        self.assertEqual(a.poll(), [])
        b2 = Channel("B-1", "A-1", root=self.root)
        self.assertEqual(len(b2.poll()), 1)

    def test_bad_line_tolerated(self):
        ch_file = self.root / "channels" / "A-1__B-1.jsonl"
        ch_file.write_text("{broken\n", encoding="utf-8")
        a = Channel("A-1", "B-1", root=self.root)
        b = Channel("B-1", "A-1", root=self.root)
        a.send("can_help", {})
        msgs = b.poll()
        self.assertEqual([m["type"] for m in msgs], ["can_help"])

    def test_line_too_long(self):
        a = Channel("A-1", "B-1", root=self.root)
        with self.assertRaises(LineTooLong):
            a.send("task", {"q": "x" * 5000})


class Responder(threading.Thread):
    def __init__(self, root: Path, my_id: str, peer_id: str, accept: bool = True,
                 reply_text: str = "【回答】来自对端的结果", conformity: int = 88):
        super().__init__(daemon=True)
        self.ch = Channel(my_id, peer_id, root=root)
        self.accept = accept
        self.reply_text = reply_text
        self.conformity = conformity
        self.stop_flag = threading.Event()

    def run(self):
        while not self.stop_flag.is_set():
            for m in self.ch.poll():
                if m["type"] == "can_help":
                    self.ch.send("can_help_ack", {"accept": self.accept, "reason": "", "est_s": 5})
                elif m["type"] == "task":
                    self.ch.send("task_result", {
                        "task_id": m["payload"].get("task_id"),
                        "reply": self.reply_text, "conformity": self.conformity,
                        "records_brief": "demo",
                    })
            time.sleep(0.05)


class TestClientServer(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.reg = Registry("MySysInfo", root=self.root)
        self.reg.register()

    def tearDown(self):
        self.tmp.cleanup()

    def test_ask_around_success(self):
        write_peer(self.root, "Peer-100")
        resp = Responder(self.root, "Peer-100", self.reg.agent_id)
        resp.start()
        client = CollaborationClient(self.reg, root=self.root)
        res = client.ask_around("磁盘空间", deadline_s=5, total_s=10)
        resp.stop_flag.set()
        self.assertIsNotNone(res)
        self.assertEqual(res.peer_id, "Peer-100")
        self.assertEqual(res.conformity, 88)
        self.assertIn("来自对端", res.reply)
        self.assertFalse((self.root / "channels" / "MySysInfo-__Peer-100.jsonl").exists()
                         or self._ch_file_exists())

    def _ch_file_exists(self):
        return any((self.root / "channels").glob("*.jsonl"))

    def test_ask_around_rejected_then_none(self):
        write_peer(self.root, "Peer-100")
        resp = Responder(self.root, "Peer-100", self.reg.agent_id, accept=False)
        resp.start()
        client = CollaborationClient(self.reg, root=self.root)
        res = client.ask_around("磁盘空间", deadline_s=5)
        resp.stop_flag.set()
        self.assertIsNone(res)

    def test_ask_around_no_peer(self):
        client = CollaborationClient(self.reg, root=self.root)
        self.assertIsNone(client.ask_around("任何问题"))

    def test_ask_around_timeout(self):
        write_peer(self.root, "Peer-100")
        client = CollaborationClient(self.reg, root=self.root)
        res = client.ask_around("磁盘空间", deadline_s=0.8)
        self.assertIsNone(res)

    def test_server_can_help_and_task(self):
        from test_llm import FakeClient
        from test_treeindex import build_tree
        from mysysinfo.treeindex import TreeIndex

        tmp = tempfile.TemporaryDirectory()
        root = Path(tmp.name)
        build_tree(root)
        idx = TreeIndex(root)

        class FakeAgent:
            def __init__(self):
                self.last = type("L", (), {"u": None, "plan": None, "exec": [], "collab": None})()
                self.index = idx
                self.client = FakeClient([
                    '{"restated":"r","domain":"in","paths":[{"path":"net-网络/通达检查","conformity":90,"leaf":false}],"expected_kids":[]}'
                ])

            def chat(self, question):
                return ComposeResult(reply=f"【回答】处理了{question}", conformity=76,
                                     path_score=0, tool_score=0, self_score=76, tool_mode=False,
                                     capability_notes=[], answer="答", analysis="析")

        server = CollaborationServer(self.reg, FakeAgent(), root=self.root)
        peer = Channel("Peer-100", self.reg.agent_id, root=self.root)
        peer.send("can_help", {"task": "能帮忙做：查磁盘", "question": "查磁盘"})
        server.poll_channels()
        self.assertEqual(server.pending(), 1)
        server.process_pending()
        ack = peer.poll()
        self.assertEqual(ack[0]["type"], "can_help_ack")
        self.assertTrue(ack[0]["payload"]["accept"])

        peer.send("task", {"task_id": "t42", "question": "磁盘还剩多少"})
        server.poll_channels()
        server.process_pending()
        result = [m for m in peer.poll() if m["type"] == "task_result"]
        self.assertEqual(result[0]["payload"]["task_id"], "t42")
        self.assertEqual(result[0]["payload"]["conformity"], 76)
        self.assertIn("处理了", result[0]["payload"]["reply"])
        self.assertEqual(self.reg.info.status, "idle")
        tmp.cleanup()

    def test_server_seen_dedup(self):
        class FakeAgent:
            def __init__(self):
                self.last = type("L", (), {"u": None, "plan": None, "exec": [], "collab": None})()

            def chat(self, q):
                raise AssertionError("不应执行")

        server = CollaborationServer(self.reg, FakeAgent(), root=self.root)
        peer = Channel("Peer-100", self.reg.agent_id, root=self.root)
        peer.send("can_help", {"task": "q"})
        server.poll_channels()
        again = CollaborationServer(self.reg, FakeAgent(), root=self.root)
        again._seen = server._seen
        again.poll_channels()
        self.assertEqual(again.pending(), 0)


if __name__ == "__main__":
    unittest.main()
