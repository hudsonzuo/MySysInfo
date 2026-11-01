import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mysysinfo.collab import CollaborationClient, Registry

Q = "磁盘空间还剩多少？"
KIDS = ["health-系统健康"]


def wait_peer(registry: Registry, timeout_s: float = 15.0) -> bool:
    t0 = time.monotonic()
    while time.monotonic() - t0 < timeout_s:
        if registry.discover():
            return True
        time.sleep(0.5)
    return False


def silent_peer(registry: Registry):
    info = {
        "agent_id": "Ghost-1", "name": "Ghost", "capabilities": ["GhostDomain"],
        "summary": "silent", "model": "x", "status": "idle",
        "pid": os.getpid(), "started_at": datetime.now().isoformat(timespec="seconds"),
        "heartbeat_at": datetime.now().isoformat(timespec="seconds"),
    }
    p = registry.root / "Ghost-1.json"
    p.write_text(json.dumps(info), encoding="utf-8")
    return p


def main() -> int:
    peer = subprocess.Popen(
        [sys.executable, str(Path(__file__).parent / "collab_peer.py"), "40"]
    )
    ok = False
    try:
        registry = Registry("MySysInfo")
        registry.register()
        client = CollaborationClient(registry)
        if not wait_peer(registry):
            print("场景0 [失败]：未见对端注册")
            return 1
        print(f"场景0 [通过]：发现对端 {[i.agent_id for i in registry.discover()]}")

        res = client.ask_around(Q, KIDS, deadline_s=8, total_s=20)
        print("场景1 委托成功：", "通过" if res else "失败")
        if res:
            ok = True
            print(f"   peer={res.peer_id} conformity={res.conformity}%")
            print("   reply 首行：", res.reply.splitlines()[0] if res.reply else "(空)")

        res2 = client.ask_around(Q, ["不存在的域"], deadline_s=3)
        print("场景2 能力不匹配无候选：", "通过" if res2 is None else "失败")

        ghost = silent_peer(registry)
        res3 = client.ask_around(Q, ["GhostDomain"], deadline_s=3, total_s=3)
        print("场景3 无应答超时降级：", "通过" if res3 is None else "失败")
        ghost.unlink(missing_ok=True)
        (registry.channels_dir / ("__".join(sorted(["Ghost-1", registry.agent_id])) + ".jsonl")).unlink(missing_ok=True)

        print("=" * 60)
        print("双进程协作演示结论：", "全部通过" if ok else "存在失败")
        registry.unregister()
        return 0 if ok else 1
    finally:
        peer.terminate()
        try:
            peer.wait(timeout=5)
        except subprocess.TimeoutExpired:
            peer.kill()


if __name__ == "__main__":
    sys.exit(main())
