import json
import os
import threading
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

from . import config

HEARTBEAT_TIMEOUT_S = 30
HEARTBEAT_INTERVAL_S = 10
CAN_HELP_DEADLINE_S = 10
TASK_TOTAL_TIMEOUT_S = 120
POLL_INTERVAL_S = 1
CHANNEL_LINE_MAX = 4096
CHANNEL_FILE_MAX = 1024 * 1024

MSG_TYPES = ("can_help", "can_help_ack", "reject", "task", "progress", "task_result", "end", "error")

CAPABILITIES = [
    "OS-基础信息", "bootup-系统启动", "floor-底层不变", "health-系统健康",
    "net-网络", "pam-授权管理", "pkg-软件信息", "safe-安全",
]


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


@dataclass
class AgentInfo:
    agent_id: str
    name: str
    capabilities: list
    summary: str = ""
    model: str = ""
    status: str = "idle"
    pid: int = 0
    started_at: str = ""
    heartbeat_at: str = ""


@dataclass
class CollabResult:
    peer_id: str
    task_id: str
    reply: str
    conformity: int
    records_brief: str = ""


@dataclass
class Request:
    kind: str
    peer_id: str
    payload: dict
    raw: dict


def resolve_agent_root() -> Path:
    preferred = Path("/run/agent")
    try:
        preferred.mkdir(parents=True, exist_ok=True)
        probe = preferred / ".probe"
        probe.write_text("", encoding="utf-8")
        probe.unlink()
        return preferred
    except OSError:
        fallback = Path(f"/run/user/{os.getuid()}") / "agent"
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(int(pid), 0)
        return True
    except (ProcessLookupError, ValueError, TypeError):
        return False
    except PermissionError:
        return True


class Registry:
    def __init__(self, name: str, root: Path | None = None, model: str | None = None):
        self.name = name
        self.root = root if root is not None else resolve_agent_root()
        self.channels_dir = self.root / "channels"
        self.channels_dir.mkdir(parents=True, exist_ok=True)
        self.agent_id = f"{name}-{os.getpid()}"
        self.info = AgentInfo(
            agent_id=self.agent_id, name=name, capabilities=list(CAPABILITIES),
            summary="Linux操作系统信息查询", model=model or config.MODEL,
            status="idle", pid=os.getpid(), started_at=_now(), heartbeat_at=_now(),
        )
        self._lock = threading.Lock()

    def register(self) -> Path:
        p = self.root / f"{self.agent_id}.json"
        p.write_text(json.dumps(self.info.__dict__, ensure_ascii=False), encoding="utf-8")
        os.chmod(p, 0o600)
        return p

    def unregister(self) -> None:
        (self.root / f"{self.agent_id}.json").unlink(missing_ok=True)

    def heartbeat(self) -> None:
        with self._lock:
            self.info.heartbeat_at = _now()
            self._rewrite()

    def set_status(self, status: str) -> None:
        with self._lock:
            self.info.status = status
            self._rewrite()

    def _rewrite(self) -> None:
        p = self.root / f"{self.agent_id}.json"
        try:
            p.write_text(json.dumps(self.info.__dict__, ensure_ascii=False), encoding="utf-8")
            os.chmod(p, 0o600)
        except OSError:
            pass

    def discover(self, expect_kids: list | None = None) -> list[AgentInfo]:
        out = []
        cutoff = datetime.now() - timedelta(seconds=HEARTBEAT_TIMEOUT_S)
        for f in sorted(self.root.glob("*.json")):
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
                info = AgentInfo(**{k: data.get(k, v) for k, v in AgentInfo(
                    agent_id="", name="", capabilities=[]).__dict__.items()})
            except (OSError, ValueError, json.JSONDecodeError, TypeError):
                continue
            if info.agent_id == self.agent_id or not info.agent_id:
                continue
            if not _pid_alive(info.pid):
                continue
            try:
                if datetime.fromisoformat(info.heartbeat_at) < cutoff:
                    continue
            except ValueError:
                continue
            if expect_kids:
                caps = set(info.capabilities)
                if not caps.intersection(expect_kids):
                    continue
            out.append(info)
        out.sort(key=lambda i: (i.started_at, i.agent_id))
        return out


class LineTooLong(Exception):
    pass


class Channel:
    def __init__(self, my_id: str, peer_id: str, root: Path | None = None):
        self.my_id = my_id
        self.peer_id = peer_id
        self.root = root if root is not None else resolve_agent_root()
        self.channels_dir = self.root / "channels"
        self.channels_dir.mkdir(parents=True, exist_ok=True)
        a, b = sorted([my_id, peer_id])
        self.path = self.channels_dir / f"{a}__{b}.jsonl"
        self._seq = 0
        self._offset = 0
        self._last_seq: dict[str, int] = {}
        self._init_from_file()

    def _init_from_file(self) -> None:
        try:
            data = self.path.read_text(encoding="utf-8")
        except OSError:
            return
        for line in data.split("\n"):
            if not line.strip():
                continue
            try:
                m = json.loads(line)
            except json.JSONDecodeError:
                continue
            if m.get("from") == self.my_id:
                self._seq = max(self._seq, m.get("seq", 0))

    def send(self, msg_type: str, payload: dict | None = None) -> int:
        self._seq += 1
        line = json.dumps({
            "seq": self._seq, "ts": _now(), "from": self.my_id, "to": self.peer_id,
            "type": msg_type, "payload": payload or {},
        }, ensure_ascii=False)
        if len(line.encode("utf-8")) > CHANNEL_LINE_MAX:
            raise LineTooLong(f"消息超过{CHANNEL_LINE_MAX}字节：{msg_type}")
        if self.path.exists() and self.path.stat().st_size > CHANNEL_FILE_MAX:
            raise LineTooLong(f"信道文件超限（>{CHANNEL_FILE_MAX // 1024}KB）")
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(line + "\n")
            f.flush()
            os.fchmod(f.fileno(), 0o644)
        return self._seq

    def poll(self) -> list[dict]:
        try:
            data = self.path.read_text(encoding="utf-8")
        except OSError:
            return []
        if len(data) <= self._offset:
            return []
        chunk = data[self._offset:]
        cut = chunk.rfind("\n")
        if cut < 0:
            return []
        self._offset += cut + 1
        msgs = []
        for line in chunk[:cut].split("\n"):
            if not line.strip():
                continue
            try:
                m = json.loads(line)
            except json.JSONDecodeError:
                continue
            if m.get("to") != self.my_id:
                continue
            src = m.get("from", "")
            seq = m.get("seq", 0)
            if seq <= self._last_seq.get(src, 0):
                continue
            self._last_seq[src] = seq
            msgs.append(m)
        return msgs

    def cleanup(self) -> None:
        self.path.unlink(missing_ok=True)


class CollaborationClient:
    def __init__(self, registry: Registry, root: Path | None = None):
        self.registry = registry
        self.root = root

    def ask_around(self, question: str, expect_kids: list | None = None,
                   deadline_s: float = CAN_HELP_DEADLINE_S,
                   total_s: float = TASK_TOTAL_TIMEOUT_S) -> CollabResult | None:
        candidates = self.registry.discover(expect_kids)
        if not candidates:
            return None
        for cand in candidates:
            ch = Channel(self.registry.agent_id, cand.agent_id, root=self.root)
            try:
                ch.send("can_help", {"task": f"能帮忙做：{question}", "question": question,
                                      "deadline_s": deadline_s})
            except (LineTooLong, OSError):
                continue
            ack = self._wait(ch, {"can_help_ack"}, deadline_s)
            if not ack or not ack["payload"].get("accept"):
                continue
            task_id = uuid.uuid4().hex[:8]
            ch.send("task", {"task_id": task_id, "question": question,
                             "context": {"from": self.registry.agent_id}})
            print(f"已委托 {cand.agent_id} 查证，等待结果…", flush=True)
            result = self._wait(ch, {"task_result"}, total_s, refresh_on="progress")
            if result is None:
                ch.send("reject", {"task_id": task_id, "reason": "等待结果超时"})
                ch.cleanup()
                continue
            ch.send("end", {})
            ch.cleanup()
            return CollabResult(
                peer_id=cand.agent_id,
                task_id=task_id,
                reply=result["payload"].get("reply", ""),
                conformity=max(0, min(100, int(result["payload"].get("conformity", 0)))),
                records_brief=result["payload"].get("records_brief", ""),
            )
        return None

    def _wait(self, ch: Channel, types: set, timeout_s: float, refresh_on: str | None = None):
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            for m in ch.poll():
                if m["type"] in types:
                    return m
                if refresh_on and m["type"] == refresh_on:
                    deadline = time.monotonic() + timeout_s
                if m["type"] in ("end", "error"):
                    return None
            time.sleep(0.5)
        return None


class CollaborationServer:
    def __init__(self, registry: Registry, agent, root: Path | None = None):
        self.registry = registry
        self.agent = agent
        self.root = root
        self._queue: list[Request] = []
        self._seen: set[str] = set()
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, daemon=True, name="collab-server")
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _run(self) -> None:
        ticks = 0
        while not self._stop.is_set():
            try:
                self.poll_channels()
                ticks += 1
                if ticks % HEARTBEAT_INTERVAL_S == 0:
                    self.registry.heartbeat()
            except Exception:
                pass
            self._stop.wait(POLL_INTERVAL_S)

    def my_channel_files(self) -> list[Path]:
        return [p for p in self.registry.channels_dir.glob("*.jsonl")
                if self.registry.agent_id in p.stem.split("__")]

    def poll_channels(self) -> list[Request]:
        reqs = []
        for f in self.my_channel_files():
            peer = [x for x in f.stem.split("__") if x != self.registry.agent_id]
            if not peer:
                continue
            ch = Channel(self.registry.agent_id, peer[0], root=self.root)
            for m in ch.poll():
                key = f"{m['from']}:{m['seq']}:{m['type']}"
                with self._lock:
                    if key in self._seen:
                        continue
                    self._seen.add(key)
                    req = Request(kind=m["type"], peer_id=m["from"], payload=m.get("payload", {}), raw=m)
                    self._queue.append(req)
                reqs.append(req)
        return reqs

    def pending(self) -> int:
        with self._lock:
            return len(self._queue)

    def process_pending(self) -> int:
        with self._lock:
            batch = self._queue[:]
            self._queue.clear()
        done = 0
        for req in batch:
            try:
                self.handle(req)
                done += 1
            except Exception:
                pass
        return done

    def handle(self, req: Request) -> None:
        ch = Channel(self.registry.agent_id, req.peer_id, root=self.root)
        if req.kind == "can_help":
            accept = self._can_help(req.payload.get("question") or req.payload.get("task", ""))
            reason = "" if accept else "非本agent功能域或当前忙"
            est = 30 if accept else 0
            ch.send("can_help_ack", {"accept": accept, "reason": reason, "est_s": est})
            return
        if req.kind == "task":
            if self.registry.info.status != "idle":
                ch.send("error", {"task_id": req.payload.get("task_id"), "code": "busy",
                                  "message": "busy"})
                return
            self.registry.set_status("collaborating")
            try:
                cr = self.agent.chat(req.payload.get("question", ""))
                brief = "; ".join(t.get("question", "") for t in []) or "（略）"
                ch.send("task_result", {
                    "task_id": req.payload.get("task_id"),
                    "reply": cr.reply,
                    "conformity": cr.conformity,
                    "records_brief": brief,
                })
            finally:
                self.registry.set_status("idle")
            return
        if req.kind == "end":
            ch.cleanup()
            return
        if req.kind == "reject" or req.kind == "error":
            ch.cleanup()

    def _can_help(self, task_text: str) -> bool:
        if self.registry.info.status != "idle":
            return False
        try:
            from .understanding import understand
            u = understand(task_text, self.agent.index, client=self.agent.client)
            return u.domain == "in"
        except Exception:
            return False
