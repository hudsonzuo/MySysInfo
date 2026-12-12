"""TreeBuilder gaps 模式（详设-MySysInfo §17.5 / 本文档 T9）。

man 资源差集工具：本机 man 页清单（目录直读，whatis 库实测为空不可用）→
与树 TOOL 声明/正文提及求差 → 分域草表（机械关键词粗分，建议域仅供人审）→
建议收录清单（"建议清单+人裁决"路径，D-T1 a 案同构——不写树，纯报告）。
"""
import bz2
import gzip
import json
import re
from datetime import datetime
from pathlib import Path

from mysysinfo.treeindex import TreeIndex

from .compare import _declared_tools

MAN_SECTIONS = ("man1", "man8", "man5")


def _version_junk(base: str) -> bool:
    if re.search(r"\d{4,}", base):
        return True
    return base[-1].isdigit() and "." not in base

BUCKETS = (
    ("net-网络", r"net|ssh|ssl|cert|firewall|nft|dns|dhcp|route|packet|socket|curl|wget|ftp|smtp|wireless|wifi|ethtool|mail"),
    ("health-系统健康", r"disk|part|mount|raid|lvm|mdadm|backup|archive|compress|tar|zstd|xz|fsck|fstab|smart|dd |df |iotop|iostat|sar|stat |log|journal|dmesg"),
    ("OS-基础信息", r"process|systemd|service|cgroup|sched|kill|uptime|proc|sysctl|kernel|module|timer|locale|time|date|hwclock|uname|env|info"),
    ("pam-授权管理", r"user|passwd|group|sudo|pam|login|shadow|auth|chage|fail"),
    ("pkg-软件信息", r"portage|emerge|ebuild|package|repo|qfile|equery|eix|qlist"),
    ("floor-底层不变", r"hardware|cpu|memory|lscpu|pci|usb|bios|dmi|sensor|firmware|drm|gpu|nvidia|hw"),
    ("bootup-系统启动", r"boot|grub|efi|init|dracut|mkinit"),
    ("safe-安全", r"security|audit|rootkit|virus|selinux|apparmor|caps|seccomp|crypt|luks|aide|clam"),
)


def _open_man(f: Path):
    if f.suffix == ".bz2":
        return bz2.open(f, "rt", errors="ignore")
    if f.suffix == ".gz":
        return gzip.open(f, "rt", errors="ignore")
    return open(f, "rt", errors="ignore")


def list_man_pages(man_root: Path | None = None) -> dict[str, tuple[str, str]]:
    """man 页清单：name -> (节, NAME 行描述)。版本号残页过滤；同名跨节取首见。"""
    man_root = Path(man_root) if man_root else Path("/usr/share/man")
    out: dict[str, tuple[str, str]] = {}
    for sec in MAN_SECTIONS:
        d = man_root / sec
        if not d.is_dir():
            continue
        for f in sorted(d.iterdir()):
            base = f.name
            for suf in (".gz", ".bz2"):
                base = base.removesuffix(suf)
            base = base.rsplit(".", 1)[0]
            if not base or _version_junk(base):
                continue
            if base in out:
                continue
            desc = ""
            try:
                with _open_man(f) as fh:
                    for _ in range(60):
                        ln = fh.readline()
                        if not ln:
                            break
                        if re.match(r"^(?:\.SH|\.\.SH) ?[\"']?NAME", ln):
                            desc = re.sub(r"\\f[BIRP]|\\&", "", fh.readline()).strip()
                            break
            except OSError:
                pass
            out[base] = (sec, desc[:100])
    return out


def _index_tools(index: TreeIndex) -> tuple[set[str], set[str]]:
    declared: set[str] = set()
    mentioned: set[str] = set()
    for leaf in index.leaves:
        try:
            readme = (index.root / leaf / "README.md").read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        declared.update(_declared_tools(readme))
        for w in re.findall(r"[A-Za-z][\w.-]{2,}", readme):
            mentioned.add(w)
    return declared, mentioned


def bucketize(name: str, desc: str) -> str:
    text = f"{name} {desc}".lower()
    for bucket, pat in BUCKETS:
        if re.search(pat, text):
            return bucket
    return "未定（人工判域）"


def collect_gaps(index: TreeIndex, man_root: Path | None = None) -> dict:
    pages = list_man_pages(man_root)
    declared, mentioned = _index_tools(index)
    decl_hit = {t for t in pages if t in declared}
    mentioned_only = {t for t in pages if t not in declared and t in mentioned}
    untouched = {t for t in pages if t not in declared and t not in mentioned}
    rows = []
    for t in sorted(untouched | mentioned_only):
        sec, desc = pages[t]
        rows.append({
            "tool": t, "section": sec, "desc": desc,
            "status": "已提及未声明" if t in mentioned_only else "完全无涉",
            "suggest_domain": bucketize(t, desc),
        })
    rows.sort(key=lambda r: (r["section"] != "man8", r["suggest_domain"], r["tool"]))
    return {
        "total": len(pages), "declared": len(decl_hit),
        "mentioned_only": len(mentioned_only), "untouched": len(untouched),
        "rows": rows,
    }


def run_gaps(args, index: TreeIndex | None = None, man_root: Path | None = None) -> int:
    from .patch import REPORTS_ROOT
    index = index or TreeIndex()
    data = collect_gaps(index, man_root)
    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    report_path = REPORTS_ROOT / f"{ts}-gaps.md"
    json_path = REPORTS_ROOT / f"{ts}-gaps.json"

    lines = [
        f"# TreeBuilder gaps 报告 {datetime.now().isoformat(timespec='seconds')}",
        "",
        f"- man 主题 {data['total']}（man1/man8/man5，版本残页已滤）；"
        f"树 TOOL 声明命中 {data['declared']}；正文提及未声明 {data['mentioned_only']}；"
        f"完全无涉 {data['untouched']}",
        "- 建议域为机械关键词粗分（仅供人审参考，非裁决）；完整清单见同名 .json",
        "",
    ]
    by_domain: dict[str, list] = {}
    for r in data["rows"]:
        by_domain.setdefault(r["suggest_domain"], []).append(r)
    for dom in sorted(by_domain, key=lambda d: (d == "未定（人工判域）", -len(by_domain[d]))):
        group = by_domain[dom]
        m8 = sum(1 for r in group if r["section"] == "man8")
        lines.append(f"## {dom}（{len(group)} 项，其中 man8 {m8}）")
        for r in group[:20]:
            mark = "★" if r["section"] == "man8" else " "
            note = "〔正文已提及〕" if r["status"] == "已提及未声明" else ""
            lines.append(f"- {mark} {r['tool']} — {r['desc'][:70]}{note}")
        if len(group) > 20:
            lines.append(f"- …（其余 {len(group) - 20} 项见 JSON）")
        lines.append("")

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines), encoding="utf-8")
    json_path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[gaps] man {data['total']}｜声明 {data['declared']}｜提及未声明 {data['mentioned_only']}"
          f"｜无涉 {data['untouched']}")
    print(f"[gaps] 报告：{report_path}")
    print(f"[gaps] 完整清单：{json_path}")
    print("[gaps] 收录路径：人审勾选 → TOOL 声明并入现有叶（零 U 暴露档）")
    return 0
