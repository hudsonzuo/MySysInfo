import os
from pathlib import Path

MODEL = "qwen2.5-3B"
OLLAMA_HOST = "http://localhost:11434"
DEBUG = os.environ.get("MYSYSINFO_DEBUG", "").strip()
EMBED_MODEL = "bge-m3"
EMBED_TOPK = 5
PIPE_EXEC = os.environ.get("MYSYSINFO_PIPE_EXEC", "") == "1"


def debug_on(name: str) -> bool:
    return DEBUG == name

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
LLM_NUM_CTX = 8192

CMD_TIMEOUT_S = 10
CMD_OUTPUT_CAP = 8192
MAX_COMMANDS_PER_TURN = 5
COMPOSER_CMD_OUT_CAP = 2048
REF_README_CAP = 3072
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
# A2 缺陷（1122）：裸调用必然 usage 报错/无信息量的命令——S2 补参失败则拦截执行
REQUIRES_ARGS_BINS = frozenset({
    "ip", "ethtool", "sysctl", "equery", "getent", "findmnt", "smartctl",
    "eselect", "qfile", "udevadm", "sshd",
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
