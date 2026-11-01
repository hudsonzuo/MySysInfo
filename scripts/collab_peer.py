import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from types import SimpleNamespace

from pydantic import BaseModel

from mysysinfo.collab import CollaborationServer, Registry
from mysysinfo.composer import ComposeResult
from mysysinfo.llm import chat_structured
from mysysinfo.treeindex import TreeIndex


class Ping(BaseModel):
    ok: bool


def warmup() -> None:
    try:
        chat_structured(Ping, "应答ok=true", "ping", retries=0)
    except Exception:
        pass


class DemoAgent:
    def __init__(self):
        self.index = TreeIndex()
        self.client = None
        self.last = SimpleNamespace(u=None, plan=None, exec=[], collab=None)

    def chat(self, question: str) -> ComposeResult:
        reply = (
            f"【问题】{question}\n"
            "【分析与工具调用】DemoAgent 模拟查证（未真正执行工具）\n"
            "【回答】演示回答：目标服务运行正常，磁盘剩余 40%。\n"
            "【符合度】80%（演示值）"
        )
        return ComposeResult(reply=reply, conformity=80, path_score=0, tool_score=0,
                             self_score=80, tool_mode=False, capability_notes=[],
                             answer="演示回答", analysis="DemoAgent 模拟")


def main(duration_s: float = 60.0):
    registry = Registry("DemoInfo")
    registry.register()
    print("预热模型…", flush=True)
    warmup()
    server = CollaborationServer(registry, DemoAgent())
    print(f"DemoInfo 已注册：{registry.agent_id} @ {registry.root}，存活 {duration_s}s", flush=True)
    t0 = time.monotonic()
    ticks = 0
    try:
        while time.monotonic() - t0 < duration_s:
            server.poll_channels()
            server.process_pending()
            ticks += 1
            if ticks % 10 == 0:
                registry.heartbeat()
            time.sleep(1.0)
    finally:
        registry.unregister()
        print("DemoInfo 已注销", flush=True)


if __name__ == "__main__":
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 60.0)
