#!/usr/bin/env python3
"""S2 预算巡检（详设 §5.4 配套制度）：num_ctx=1 强制 400 读服务端权威计数。

对典型待适配命令装配真实 S2 提示词（含 man 材料），断言单发 ≤7500 tokens。
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mysysinfo import ksources
from mysysinfo.planner import SYSTEM_S2, build_user_s2, _s2_material
from mysysinfo.contract import import_tools
from mysysinfo.llm import make_client

CASES = [
    ("无线链路占位符", ["iw dev <接口> link", "nmcli -f SSID,SIGNAL dev wifi"]),
    ("systemctl 旗标", ["systemctl --failed --no-pager"]),
    ("交互命令批量参数", ["top -b -n 1", "slabtop -o once"]),
    ("满批4条", ["iw dev <接口> link", "ip -br addr show",
                  "systemctl --failed --no-pager", "journalctl -p 3 -b"]),
]


def main() -> int:
    client = make_client(timeout_s=30)
    rt = ksources.runtime_values()
    worst = 0
    for name, lines in CASES:
        tools = [import_tools(l)[0] for l in lines]
        materials = [_s2_material(t, 20000) for t in tools]
        user = build_user_s2(name, lines, materials, rt, [])
        try:
            client.chat(model="qwen2.5-3B",
                        messages=[{"role": "system", "content": SYSTEM_S2},
                                  {"role": "user", "content": user}],
                        options={"temperature": 0, "num_predict": 1, "num_ctx": 1})
            n = "?"
        except Exception as e:
            m = re.search(r"request \((\d+) tokens\)", str(e))
            n = int(m.group(1)) if m else -1
        worst = max(worst, n if isinstance(n, int) else 0)
        print(f"  {n!s:>5} tokens  材料{[len(m) // 4 for m in materials]}  {name}")
    print(f"最坏 {worst} tokens（帽 7500）：{'通过' if 0 < worst <= 7500 else '超限/不可测'}")
    return 0 if 0 < worst <= 7500 else 1


if __name__ == "__main__":
    sys.exit(main())
