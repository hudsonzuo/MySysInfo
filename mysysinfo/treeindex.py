from pathlib import Path
import re

from . import config

KEY_FIELDS = ("keys", "alias", "scope", "not")


def _nospace(s: str) -> str:
    return re.sub(r"\s+", "", s)


def _parse_keys(text: str) -> dict:
    info: dict = {"keys": [], "alias": [], "scope": "", "not": ""}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        for f in KEY_FIELDS:
            if line.startswith(f + ":"):
                val = line.split(":", 1)[1].strip()
                if f in ("keys", "alias"):
                    info[f] = [v.strip() for v in val.split(",") if v.strip()]
                else:
                    info[f] = val
                break
    return info


class TreeIndex:
    def __init__(self, root: Path | str | None = None):
        self.root = Path(root) if root else config.TREE_ROOT
        self.paths: set[str] = set()
        self.leaves: set[str] = set()
        self.key_info: dict[str, dict] = {}
        self.load()

    def load(self) -> None:
        self.paths.clear()
        self.leaves.clear()
        self.key_info.clear()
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
                    self.key_info[rel] = _parse_keys(kf.read_text(encoding="utf-8"))
                except OSError:
                    pass

    def key_terms(self, path: str) -> list[str]:
        info = self.key_info.get(path, {})
        return list(info.get("keys", [])) + list(info.get("alias", []))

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

    def listing_for_llm(self, question: str | None = None) -> str:
        lines = ["[一级/二级节点]"]
        for p in sorted(self.paths):
            if p.count("/") <= 1:
                lines.append(p)
        lines.append("")
        lines.append("[叶子路径（含README，可通过工具命令查证）]")
        q_ns = _nospace(question) if question else None
        for i, p in enumerate(sorted(self.leaves), 1):
            terms = self.key_terms(p)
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
                    suffix += f" ◇{scope[:40]}"
                if not_:
                    suffix += f" ✗{not_[:30]}"
            lines.append(f"{i}. {p}{suffix}")
        return "\n".join(lines)
