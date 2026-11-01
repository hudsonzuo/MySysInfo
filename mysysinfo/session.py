import json
from datetime import datetime, timedelta
from pathlib import Path

from . import config

SCHEMA_VERSION = 1
TOPIC_MAX = 30
BRIEF_MAX = 200


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


class Session:
    def __init__(self, id: str | None = None, topic: str = "",
                 created_at: str | None = None, updated_at: str | None = None,
                 turns: list | None = None):
        self.id = id
        self.topic = topic
        self.created_at = created_at or _now()
        self.updated_at = updated_at or self.created_at
        self.turns = turns if turns is not None else []
        self.dirty = False

    def add_turn(self, question: str, u, plan_res, exec_results, cr, collaboration: dict | None = None) -> None:
        turn = {
            "question": question,
            "restated": (u.restated if u is not None else "") or question,
            "tree_paths": [
                {"path": p.path, "conformity": p.conformity, "leaf": p.leaf}
                for p in (u.paths if u is not None else [])
            ],
            "commands": [
                {
                    "cmd": r.cmd,
                    "purpose": r.purpose,
                    "status": r.status,
                    "exit_code": r.exit_code,
                    "duration_ms": r.duration_ms,
                    "output_brief": (r.output or "")[:BRIEF_MAX],
                }
                for r in exec_results
            ],
            "path_score": cr.path_score,
            "tool_score": cr.tool_score,
            "self_score": cr.self_score,
            "conformity": cr.conformity,
            "reply": cr.reply,
            "capability_notes": cr.capability_notes,
            "collaboration": collaboration,
        }
        if not self.turns and not self.topic:
            self.topic = question[:TOPIC_MAX]
        self.turns.append(turn)
        self.dirty = True

    def conformity_stats(self) -> tuple[int | None, int | None]:
        vals = [t.get("conformity", 0) for t in self.turns if t.get("conformity") is not None]
        if not vals:
            return None, None
        return round(sum(vals) / len(vals)), max(vals)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "topic": self.topic,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "schema_version": SCHEMA_VERSION,
            "turns": self.turns,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Session":
        return cls(
            id=data.get("id"),
            topic=data.get("topic", ""),
            created_at=data.get("created_at", ""),
            updated_at=data.get("updated_at", ""),
            turns=data.get("turns", []),
        )


class SessionStore:
    def __init__(self, base_dir: Path | str | None = None):
        self.base = Path(base_dir) if base_dir else config.DATA_DIR
        self.sessions_dir = self.base / "sessions"
        self.config_json = self.base / "config.json"
        self.sessions_dir.mkdir(parents=True, exist_ok=True)

    def ttl_days(self) -> int:
        try:
            data = json.loads(self.config_json.read_text(encoding="utf-8"))
            v = int(data.get("ttl_days", config.DEFAULT_TTL_DAYS))
            return v if v > 0 else config.DEFAULT_TTL_DAYS
        except (OSError, ValueError, json.JSONDecodeError):
            return config.DEFAULT_TTL_DAYS

    def set_ttl(self, days: int) -> None:
        self.config_json.write_text(
            json.dumps({"ttl_days": days}, ensure_ascii=False), encoding="utf-8"
        )

    def next_id(self) -> str:
        today = datetime.now().strftime("%Y%m%d")
        max_nn = 0
        for f in self.sessions_dir.glob(f"{today}-*.json"):
            try:
                nn = int(f.stem.split("-")[-1])
                max_nn = max(max_nn, nn)
            except ValueError:
                continue
        return f"{today}-{max_nn + 1:02d}"

    def path_of(self, session_id: str) -> Path:
        return self.sessions_dir / f"{session_id}.json"

    def save(self, session: Session) -> str:
        if not session.id:
            session.id = self.next_id()
        session.updated_at = _now()
        session.dirty = False
        self.path_of(session.id).write_text(
            json.dumps(session.to_dict(), ensure_ascii=False, indent=1), encoding="utf-8"
        )
        return session.id

    def load(self, session_id: str) -> Session | None:
        p = self.path_of(session_id)
        if not p.is_file():
            return None
        try:
            return Session.from_dict(json.loads(p.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError):
            return None

    def list_sessions(self) -> list[dict]:
        out = []
        for f in sorted(self.sessions_dir.glob("*.json")):
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
                s = Session.from_dict(data)
                avg, mx = s.conformity_stats()
                out.append({
                    "id": s.id or f.stem,
                    "topic": s.topic,
                    "turns": len(s.turns),
                    "collab_turns": sum(1 for t in s.turns if t.get("collaboration")),
                    "avg_conformity": avg,
                    "max_conformity": mx,
                    "updated_at": s.updated_at,
                    "corrupt": False,
                })
            except (OSError, json.JSONDecodeError):
                out.append({"id": f.stem, "topic": "", "turns": 0, "avg_conformity": None,
                            "max_conformity": None, "updated_at": "", "corrupt": True})
        out.sort(key=lambda x: x["id"], reverse=True)
        return out

    def purge_expired(self) -> int:
        ttl = self.ttl_days()
        cutoff = datetime.now() - timedelta(days=ttl)
        removed = 0
        for f in self.sessions_dir.glob("*.json"):
            keep = True
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
                ts = datetime.fromisoformat(data.get("updated_at", ""))
                keep = ts >= cutoff
            except (OSError, ValueError, json.JSONDecodeError):
                keep = f.stat().st_mtime >= cutoff.timestamp()
            if not keep:
                f.unlink(missing_ok=True)
                removed += 1
        return removed
