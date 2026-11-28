import sys

from . import config
from .agent import Agent
from .llm import check_ollama
from .session import Session, SessionStore

HELP = """可用命令：
  /save              保存当前会话
  /history [关键词]   查询缓存会话（编号/主题/符合度，可按主题过滤）
  /ttl N             修改会话缓存期限（天）并立即清理过期
  /load 编号          加载历史会话为当前会话，如 /load 20261031-01
  /collab <问题>      强制走多agent协作委托（无可用对端时降级为本agent处理）
  /help              本帮助
  /quit              退出（未保存会话会提示）
其他输入按提问处理。上下箭头可复用历史输入。"""


class Repl:
    def __init__(self, agent: Agent, store: SessionStore, session: Session | None = None):
        self.agent = agent
        self.store = store
        self.session = session or Session()
        self.should_quit = False
        self._quit_hinted = False

    def ask(self, question: str) -> str:
        cr_chat = self.agent.chat(question)
        self.session.add_turn(question, self.agent.last.u, self.agent.last.plan,
                              self.agent.last.exec, cr_chat, collaboration=self.agent.last.collab)
        self._quit_hinted = False
        out = cr_chat.reply
        if cr_chat.capability_notes:
            out += "\n【工具能力拓展】" + "；".join(cr_chat.capability_notes)
        return out

    def cmd_save(self) -> str:
        sid = self.store.save(self.session)
        self._quit_hinted = False
        return f"会话已保存：{sid}（{len(self.session.turns)} 轮，主题：{self.session.topic or '（空）'}）"

    def cmd_history(self, keyword: str = "") -> str:
        rows = self.store.list_sessions()
        if keyword:
            rows = [r for r in rows if keyword in r["topic"]]
        if not rows:
            return "（无缓存会话）"
        lines = [f"{'编号':<12} {'轮':>2}  {'均值':>3} {'最高':>3}  主题 / 更新时间"]
        for r in rows:
            if r["corrupt"]:
                lines.append(f"{r['id']:<12}  -    -    -  [损坏，无法解析]")
                continue
            avg = "-" if r["avg_conformity"] is None else f"{r['avg_conformity']}%"
            mx = "-" if r["max_conformity"] is None else f"{r['max_conformity']}%"
            collab = f" 协作{r['collab_turns']}" if r.get("collab_turns") else ""
            lines.append(f"{r['id']:<12} {r['turns']:>2}  {avg:>4} {mx:>4}  {r['topic']}{collab} / {r['updated_at']}")
        return "\n".join(lines)

    def cmd_ttl(self, arg: str) -> str:
        try:
            days = int(arg)
            assert days > 0
        except (ValueError, AssertionError):
            return "用法：/ttl N（N 为正整数天数）"
        self.store.set_ttl(days)
        removed = self.store.purge_expired()
        return f"缓存期限已设为 {days} 天；本次清理过期会话 {removed} 个"

    def cmd_load(self, session_id: str) -> str:
        sid = session_id.strip()
        if not sid:
            return "用法：/load 编号，如 /load 20261031-01"
        s = self.store.load(sid)
        if s is None:
            return f"未找到会话 {sid}（或文件损坏）"
        self.session = s
        avg, mx = s.conformity_stats()
        stats = f"{len(s.turns)} 轮" + (f"，符合度均值 {avg}%/最高 {mx}%" if avg is not None else "")
        return f"已加载 {sid}：主题「{s.topic}」，{stats}。后续 /save 将覆盖该文件。"

    def cmd_collab(self, question: str) -> str:
        if not question.strip():
            return "用法：/collab <问题>"
        if not getattr(self.agent, "collab_client", None):
            return "协作模块未启用（注册目录不可用或未初始化），本次按普通提问处理。\n" + self.ask(question)
        cr = self.agent.chat(question, force_collab=True)
        self.session.add_turn(question, self.agent.last.u, self.agent.last.plan,
                              self.agent.last.exec, cr, collaboration=self.agent.last.collab)
        out = cr.reply
        if cr.capability_notes:
            out += "\n【工具能力拓展】" + "；".join(cr.capability_notes)
        return out

    def cmd_quit(self) -> str:
        if self.session.dirty and not self._quit_hinted:
            self._quit_hinted = True
            return "当前会话有未保存内容：/save 保存，或再次 /quit 直接退出。"
        self.should_quit = True
        return "再见。"

    def handle(self, line: str) -> str:
        line = line.strip()
        if not line:
            return ""
        if not line.startswith("/"):
            return self.ask(line)
        parts = line.split(maxsplit=1)
        cmd, arg = parts[0].lower(), (parts[1] if len(parts) > 1 else "")
        if cmd == "/save":
            return self.cmd_save()
        if cmd == "/history":
            return self.cmd_history(arg.strip())
        if cmd == "/ttl":
            return self.cmd_ttl(arg.strip())
        if cmd == "/load":
            return self.cmd_load(arg)
        if cmd == "/collab":
            return self.cmd_collab(arg)
        if cmd == "/help":
            return HELP
        if cmd == "/quit" or cmd == "/exit":
            return self.cmd_quit()
        # U2 伴生（第六轮检查）：未知 /xx 命令回退为提问（防 "/var/log 最大文件？"类被误路由）
        known = {"/save", "/history", "/ttl", "/load", "/collab", "/help", "/quit", "/exit"}
        if cmd in known:
            return f"未知命令 {cmd}，/help 查看可用命令。"
        return self.ask(line)


def _init_readline() -> None:
    try:
        import readline
        config.DATA_DIR.mkdir(parents=True, exist_ok=True)
        if config.INPUT_HISTORY.exists():
            readline.read_history_file(config.INPUT_HISTORY)
        readline.set_history_length(1000)
        import atexit
        atexit.register(lambda: readline.write_history_file(config.INPUT_HISTORY))
    except ImportError:
        pass


def _wire_collab():
    try:
        from .collab import CollaborationClient, CollaborationServer, Registry

        registry = Registry("MySysInfo")
        registry.register()
        client = CollaborationClient(registry)
        return registry, client
    except Exception:
        return None, None


def main() -> int:
    if not check_ollama():
        print("无法连接 ollama 服务（localhost:11434），请先启动：ollama serve")
        return 1
    _init_readline()
    store = SessionStore()
    removed = store.purge_expired()
    if removed:
        print(f"已清理过期会话缓存 {removed} 个（期限 {store.ttl_days()} 天，/ttl N 可修改）")

    registry, collab_client = _wire_collab()
    agent = Agent(collab_client=collab_client)
    server = None
    if registry is not None:
        from .collab import CollaborationServer

        server = CollaborationServer(registry, agent)
        server.start()
        print(f"协作信道已注册：{registry.agent_id}（发现目录 {registry.root}）")

    repl = Repl(agent=agent, store=store)
    print("MySysInfo 已就绪（Linux 系统信息查询）。/help 查看命令。")
    try:
        while not repl.should_quit:
            try:
                line = input("MySysInfo> ")
            except (EOFError, KeyboardInterrupt):
                print()
                break
            out = repl.handle(line)
            if out:
                print(out)
            if server is not None:
                server.process_pending()
    finally:
        if server is not None:
            server.stop()
        if registry is not None:
            registry.unregister()
    return 0


if __name__ == "__main__":
    sys.exit(main())
