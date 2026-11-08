"""embedding 召回族（第三族）：叶子稠密向量 + 余弦 top-K。

模型由管理员安装（纪律3）：ollama pull bge-m3。
模型缺失/ollama 不可用时本族整体跳过（单路失效不致命），缓存建于 /tmp（不新增持久写点）。
"""
import json
import math
import re
import sys
import tempfile
from pathlib import Path

from . import config

_PUNCT = re.compile(r"[（）()；;，。、:：]")


def _nospace(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def leaf_text(path: str, index) -> str:
    """叶子向量化文本：路径 + 人话词元（subject/intent/alias） + scope。"""
    info = index.key_info.get(path, {})
    parts = [path.replace("/", " / ")]
    words = index.listing_terms(path)
    if words:
        parts.append(" ".join(words))
    scope = info.get("scope", "")
    if scope:
        parts.append(_PUNCT.sub(" ", scope))
    return _nospace(" ".join(parts))


def _cache_file(index) -> Path:
    latest = 0.0
    for p in index.key_info:
        try:
            latest = max(latest, (index.root / p / "keys.md").stat().st_mtime)
        except OSError:
            pass
    return Path(tempfile.gettempdir()) / f"mysysinfo-embed-{len(index.paths)}-{int(latest)}.json"


def leaf_vectors(index, client, *, debug: bool = False) -> dict[str, list[float]] | None:
    try:
        cache = _cache_file(index)
        if cache.is_file():
            data = json.loads(cache.read_text(encoding="utf-8"))
            if data.get("model") == config.EMBED_MODEL:
                return data["vectors"]
        paths = sorted(index.leaves)
        texts = [leaf_text(p, index) for p in paths]
        if not texts:
            return None
        resp = client.embed(model=config.EMBED_MODEL, input=texts)
        vectors = {p: [round(x, 5) for x in v] for p, v in zip(paths, resp["embeddings"])}
        try:
            cache.write_text(
                json.dumps({"model": config.EMBED_MODEL, "vectors": vectors}, ensure_ascii=False),
                encoding="utf-8",
            )
        except OSError:
            pass
        return vectors
    except Exception as exc:
        if debug:
            print(f"[embedding] 建库失败（跳过本族）：{exc!r}", file=sys.stderr, flush=True)
        return None


def topk_paths(question: str, index, client, *, k: int | None = None,
               debug: bool = False) -> list[tuple[str, float]] | None:
    """提问与叶子余弦相似 top-K；本族不可用返回 None。"""
    if not config.EMBED_MODEL:
        return None
    k = k or config.EMBED_TOPK
    vectors = leaf_vectors(index, client, debug=debug)
    if not vectors:
        return None
    try:
        qv = client.embed(model=config.EMBED_MODEL, input=[question])["embeddings"][0]
    except Exception as exc:
        if debug:
            print(f"[embedding] 提问向量失败（跳过本族）：{exc!r}", file=sys.stderr, flush=True)
        return None
    qn = math.sqrt(sum(x * x for x in qv)) or 1.0
    scored: list[tuple[float, str]] = []
    for p, v in vectors.items():
        n = math.sqrt(sum(x * x for x in v)) or 1.0
        scored.append((-sum(a * b for a, b in zip(qv, v)) / (qn * n), p))
    scored.sort()
    return [(p, round(-s, 3)) for s, p in scored[:k]]
