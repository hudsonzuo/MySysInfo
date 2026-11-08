from pathlib import Path
import re

from . import config

KEY_FIELDS = ("subject", "intent", "keys", "alias", "route", "scope", "not")
LIST_FIELDS = ("subject", "intent", "keys", "alias")
_SENT_BREAK = "。；;，,"


def _nospace(s: str) -> str:
    return re.sub(r"\s+", "", s)


def seg_variants(seg: str) -> list[str]:
    vars_ = [seg]
    if "-" in seg:
        tail = seg.split("-", 1)[1]
        if len(tail) >= 2:
            vars_.append(tail)
    return vars_


def _split_list(val: str) -> list[str]:
    if not val:
        return []
    return [v.strip() for v in val.replace("，", ",").split(",") if v.strip()]


def _parse_keys(text: str) -> dict:
    info: dict = {f: ([] if f in LIST_FIELDS else "") for f in KEY_FIELDS}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        for f in KEY_FIELDS:
            if line.startswith(f + ":"):
                val = line.split(":", 1)[1].strip()
                info[f] = _split_list(val) if f in LIST_FIELDS else val
                break
    return info


def parse_route_field(route: str) -> list[tuple[str, str]]:
    """route: 短语→绝对路径; 短语2→路径2 → [(短语, 路径), ...]。"""
    out: list[tuple[str, str]] = []
    for part in route.split(";"):
        part = part.strip()
        if not part or "→" not in part:
            continue
        phrase, target = part.rsplit("→", 1)
        phrase, target = phrase.strip(), target.strip()
        if phrase and target:
            out.append((phrase, target))
    return out


def clip_sentence(text: str, limit: int) -> str:
    """按完整句边界截断（D6-K1：不再拦腰截断；无句界时省略号收尾）。"""
    if len(text) <= limit:
        return text
    cut = text[:limit]
    pos = max(cut.rfind(ch) for ch in _SENT_BREAK)
    if pos >= limit // 2:
        return cut[: pos + 1]
    return cut + "…"


class TreeIndex:
    def __init__(self, root: Path | str | None = None):
        self.root = Path(root) if root else config.TREE_ROOT
        self.paths: set[str] = set()
        self.leaves: set[str] = set()
        self.key_info: dict[str, dict] = {}
        self.routes: dict[str, list[tuple[str, str]]] = {}
        self.route_errors: list[tuple[str, str, str]] = []
        self._term_df: dict[str, int] | None = None
        self.load()

    def load(self) -> None:
        self.paths.clear()
        self.leaves.clear()
        self.key_info.clear()
        self.routes.clear()
        self.route_errors.clear()
        self._term_df = None
        if not self.root.is_dir():
            return
        for p in self.root.rglob("*"):
            if not p.is_dir():
                continue
            rel = p.relative_to(self.root).as_posix()
            if rel == ".":
                continue
            if rel.count("/") + 1 > config.MAX_TREE_DEPTH:
                continue
            self.paths.add(rel)
            if (p / "README.md").is_file():
                self.leaves.add(rel)
            kf = p / "keys.md"
            if kf.is_file():
                try:
                    self.key_info[rel] = _parse_keys(kf.read_text(encoding="utf-8", errors="replace"))
                except OSError:
                    pass
        for rel, info in self.key_info.items():
            entries = parse_route_field(info.get("route", ""))
            self.routes[rel] = entries
            for phrase, target in entries:
                if target not in self.paths:
                    self.route_errors.append((rel, phrase, target))

    def has(self, path: str) -> bool:
        return path in self.paths

    def is_leaf(self, path: str) -> bool:
        return path in self.leaves

    def correct(self, path: str) -> str | None:
        path = path.strip().strip("/")
        if not path:
            return None
        if path in self.paths:
            return path
        deeper = [x for x in self.paths if x.startswith(path + "/")]
        if deeper:
            return min(deeper, key=len)
        parts = path.split("/")
        for i in range(len(parts) - 1, 0, -1):
            anc = "/".join(parts[:i])
            if anc in self.paths:
                return anc
        return None

    def read_leaf(self, path: str) -> str | None:
        if not self.is_leaf(path):
            return None
        f = self.root / path / "README.md"
        try:
            return f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return None

    def terms_by_class(self, path: str) -> dict[str, list[str]]:
        info = self.key_info.get(path, {})
        return {f: list(info.get(f, [])) for f in LIST_FIELDS}

    def key_terms(self, path: str) -> list[str]:
        """全部词表词元（证据用）：subject+intent+alias+keys（人话词优先，工具词殿后）。"""
        tc = self.terms_by_class(path)
        return tc["subject"] + tc["intent"] + tc["alias"] + tc["keys"]

    def owned_terms(self, path: str) -> set[str]:
        """节点拥有词元：路径段变体 + 四类词表（≥2字）。"""
        owned = set()
        for seg in path.split("/"):
            for v in seg_variants(seg):
                v_ns = _nospace(v)
                if len(v_ns) >= 2:
                    owned.add(v_ns)
        for t in self.key_terms(path):
            t_ns = _nospace(t)
            if len(t_ns) >= 2:
                owned.add(t_ns)
        return owned

    def term_df(self) -> dict[str, int]:
        """词元文档频率（P1 IDF 用），load 后惰性缓存。"""
        if self._term_df is None:
            df: dict[str, int] = {}
            for p in self.paths:
                for t in self.owned_terms(p):
                    df[t] = df.get(t, 0) + 1
            self._term_df = df
        return self._term_df

    def listing_terms(self, path: str) -> list[str]:
        """listing（直选段）词元：工具词退出（D6-K3），人话词优先。"""
        tc = self.terms_by_class(path)
        return tc["subject"] + tc["intent"] + tc["alias"]

    def route_entries(self, path: str) -> list[tuple[str, str]]:
        return list(self.routes.get(path, []))

    def candidate_brief(self, path: str) -> str:
        """精排段候选卡片：路径独占首行（防 LLM 整行照抄），scope/not 全文（无截断，D4'/D5）。"""
        info = self.key_info.get(path, {})
        words = self.listing_terms(path)
        lines = [f"路径：{path}"]
        if words:
            lines.append(f"词元：【{'/'.join(words[:4])}】")
        if info.get("scope"):
            lines.append(f"◇{info['scope']}")
        if info.get("not"):
            lines.append(f"✗{info['not']}")
        return "\n".join(lines)

    def listing_for_llm(self, question: str | None = None) -> str:
        lines = ["[一级/二级节点]"]
        for p in sorted(self.paths):
            if p.count("/") <= 1:
                lines.append(p)
        lines.append("")
        lines.append("[叶子路径（含README，可通过工具命令查证）]")
        q_ns = _nospace(question) if question else None
        for i, p in enumerate(sorted(self.leaves), 1):
            terms = self.listing_terms(p)
            hits: list[str] = []
            if q_ns and terms:
                hits = [t for t in terms if len(_nospace(t)) >= 2 and _nospace(t) in q_ns]
                rest = [t for t in terms if t not in hits]
                terms = hits + rest
            suffix = f" 【{'/'.join(terms[:4])}】" if terms else ""
            if hits:
                info = self.key_info.get(p, {})
                scope = info.get("scope", "")
                not_ = info.get("not", "")
                if scope:
                    suffix += f" ◇{clip_sentence(scope, 40)}"
                if not_:
                    suffix += f" ✗{clip_sentence(not_, 30)}"
            lines.append(f"{i}. {p}{suffix}")
        return "\n".join(lines)
