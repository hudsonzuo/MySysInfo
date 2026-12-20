import os
from pathlib import Path

MODEL = "qwen2.5-3B"
OLLAMA_HOST = "http://localhost:11434"
DEBUG = os.environ.get("MYSYSINFO_DEBUG", "").strip()
EMBED_MODEL = "bge-m3"
EMBED_TOPK = 5
PIPE_EXEC = os.environ.get("MYSYSINFO_PIPE_EXEC", "") == "1"


def debug_on(name: str) -> bool:
    """MYSYSINFO_DEBUG 支持单值或逗号分隔多值（如 plan,timing 同开）。"""
    return name in [x.strip() for x in DEBUG.split(",") if x.strip()]

DATA_DIR = Path.home() / ".local" / "share" / "mysysinfo"
SESSIONS_DIR = DATA_DIR / "sessions"
CONFIG_JSON = DATA_DIR / "config.json"
INPUT_HISTORY = DATA_DIR / "input_history"

TREE_ROOT = Path(__file__).resolve().parent.parent / "tree"
MAX_TREE_DEPTH = 8

LLM_TEMPERATURE = 0.2
LLM_TIMEOUT_S = 60
LLM_RETRIES = 2
LLM_MAX_TOKENS = 2048
LLM_NUM_CTX = 16384

CMD_TIMEOUT_S = 10
CMD_OUTPUT_CAP = 8192
# v2.4（详设 §5.5，2026-11-23）：双层预算——执行总帽按有效执行记账（missing 不计，跨轮累计）
MAX_COMMANDS_PER_TURN = 5
PLAN_CAP = 3                # S1 首轮规划上限（压陪跑噪声与 S2 调用次数；实测截前3命中损失仅1~2/90）
MAX_ATTEMPTS_PER_TURN = 6   # 尝试帽（含 missing；当前单轮 D8 下防御性，D8 循环化前置条件）
COMPOSER_CMD_OUT_CAP = 2048
REF_README_CAP = 3072
SNAPSHOT_STALE_DAYS = 7     # T1-A：历史实测快照超龄天数——超过则注入时整段丢弃（仅保留再验证命令）
S2_MAT_TOK = 1500
S2_DOC_TOK = 1000
S2_TOTAL_TOK = 5000
S2_BATCH = 4
S2_BATCHES = 2

DEFAULT_TTL_DAYS = 30

DENY_TOKENS = ("\n",)
SYSTEMCTL_READ_SUBCMDS = (
    "status", "list-units", "list-unit-files", "list-dependencies", "list-timers",
    "list-sockets", "list-jobs", "get-default", "show", "cat", "is-", "help",
    "failed",
)
# K 缺陷（1122）：systemd 家族 ctl 工具只读子命令白名单（裸调用=status 视为只读）
CTL_READ_SUBCMDS = {
    "timedatectl": ("status", "list-timezones", "list-clocks", "show"),
    "localectl": ("status", "list-locales", "list-keymaps", "list-x11-keymap"),
    "hostnamectl": ("status",),
}
# A2/O1 缺陷（1122）：裸调用必然 usage 报错/读 stdin 挂起/无信息量的命令——S2 补参失败则拦截执行
REQUIRES_ARGS_BINS = frozenset({
    "ip", "ethtool", "sysctl", "equery", "getent", "findmnt", "smartctl",
    "eselect", "qfile", "udevadm", "sshd",
    # O1（1122 第二轮）：stdin 阻塞族——裸 grep exit=2、裸 tail/head 读 stdin 超时
    "grep", "egrep", "fgrep", "tail", "head", "sed", "awk", "wc", "cut", "sort", "tr",
})
# O3（1122 第二轮）：路径参数溯源检查只对"读文件内容族"生效；ls/stat/du 等探测型放行
READFILE_ARG_BINS = frozenset({
    "cat", "head", "tail", "zcat", "grep", "egrep", "fgrep", "file", "wc",
    "less", "more", "md5sum",
})
SUBCMD_READONLY = {
    "passwd": ("-S", "--status"),
    "chage": ("-l", "--list"),
}
NET_READONLY_BINS = frozenset({"nmcli", "ip", "iw", "rfkill", "ethtool"})
NET_WRITE_TOKENS = {
    "nmcli": ("connect", "disconnect", "up", "down", "add", "delete", "modify",
              "reload", "on", "off", "enable", "disable", "set"),
    "ip": ("set", "add", "del", "delete", "flush", "change", "replace", "exec"),
    "iw": ("connect", "disconnect", "set", "add", "del"),
    "rfkill": ("block", "unblock"),
    "ethtool": ("-s", "--change", "-A", "-K", "-G", "-L", "-X", "-E", "-U"),
}
DENY_BINS = frozenset({
    "rm", "rmdir", "mv", "cp", "ln", "touch", "mkdir", "tee", "truncate",
    "shred", "dd", "install", "split", "patch", "ed", "ex",
    "mkfs", "fdisk", "sfdisk", "parted", "wipefs", "mount", "umount",
    "swapoff", "swapon", "losetup", "cryptsetup",
    "chmod", "chown", "chgrp", "chattr", "setfacl", "usermod",
    "iptables", "nft", "tc", "ip6tables", "ebtables",
    "kill", "killall", "pkill", "killzone", "reboot", "shutdown",
    "poweroff", "halt", "init", "telinit",
    "sudo", "su", "doas", "runuser", "pkexec", "newgrp",
    "apt", "apt-get", "emerge", "pacman", "dnf", "yum", "zypper", "snap",
    "flatpak", "pip", "pip3", "npm", "yarn", "pnpm", "gem", "cargo",
    "make", "gmake", "gcc", "cc", "g++",
})
DENY_EXEC_BINS = frozenset({
    "sh", "bash", "dash", "zsh", "ksh", "ash", "csh", "tcsh",
    "python", "python3", "perl", "ruby", "lua",
    "xargs", "busybox", "eval", "exec",
})
DENY_BIN_PREFIXES = ("mkfs.",)
INPLACE_FLAGS = frozenset({"-i", "--in-place"})
FIND_DENY_ARGS = frozenset({"-delete", "-exec", "-execdir", "-ok", "-okdir"})
PERMISSION_HINTS = (
    "permission denied", "权限不够", "operation not permitted", "不允许",
    "should run this program as super-user", "must be run as root",
    "需要 root", "需要root", "access denied", "eacces",
)
