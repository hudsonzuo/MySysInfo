from pathlib import Path

from . import config


class TreeIndex:
    def __init__(self, root: Path | str | None = None):
        self.root = Path(root) if root else config.TREE_ROOT
        self.paths: set[str] = set()
        self.leaves: set[str] = set()
        self.load()

    def load(self) -> None:
        self.paths.clear()
        self.leaves.clear()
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

    def listing_for_llm(self) -> str:
        lines = ["[一级/二级节点]"]
        for p in sorted(self.paths):
            if p.count("/") <= 1:
                lines.append(p)
        lines.append("")
        lines.append("[叶子路径（含README，可通过工具命令查证）]")
        for i, p in enumerate(sorted(self.leaves), 1):
            lines.append(f"{i}. {p}")
        return "\n".join(lines)
