import contextlib
import io
import unittest
from unittest import mock

from mysysinfo import config
from mysysinfo.contract import import_tools
from mysysinfo.executor import check_tool, missing_bins, run, run_all, run_tool, static_check


class TestStaticCheckAllow(unittest.TestCase):
    def test_simple_readonly(self):
        for cmd in (
            "free -h",
            "df -h /",
            "uname -r",
            "ps aux | grep ssh",
            "dmesg | tail -20",
            "journalctl -b --no-pager | grep -i error",
            "systemctl status sshd",
            "systemctl --no-pager status sshd",
            "systemctl is-active nginx",
            "systemctl list-units --type=service",
            "uname -r && uname -a",
            "head -c 10 /proc/cpuinfo; echo done",
            "sed s/a/b/ file",
            "find /etc -name '*.conf'",
            "lscpu | grep 'Model name'",
        ):
            ok, reason = static_check(cmd)
            self.assertTrue(ok, f"{cmd} 应放行：{reason}")

    def test_pipe_readonly_chain(self):
        ok, _ = static_check("cat /proc/meminfo | head -5 | tr a-z A-Z")
        self.assertTrue(ok)

    def test_pipe_inside_quotes_allowed(self):
        ok, reason = static_check("journalctl -u sshd --no-pager | grep -iE 'infected|vulnerable'")
        self.assertTrue(ok, reason)

    def test_env_assignment_prefix(self):
        ok, reason = static_check("LC_ALL=C lscpu | grep Model")
        self.assertTrue(ok, reason)
        self.assertEqual(missing_bins("LC_ALL=C lscpu | grep Model"), [])
        self.assertEqual(missing_bins("FOO=bar definitely_missing_tool_xyz"), ["definitely_missing_tool_xyz"])

    def test_env_prefix_cannot_hide_deny_bin(self):
        ok, _ = static_check("FOO=1 rm -rf /")
        self.assertFalse(ok)
        ok, _ = static_check("LC_ALL=C nft list ruleset")
        self.assertFalse(ok)

    def test_network_readonly_subcmds_allowed(self):
        for cmd in (
            "nmcli device wifi list",
            "nmcli -t -f NAME,TYPE device status",
            "nmcli general status",
            "nmcli connection show",
            "nmcli networking connectivity",
            "ip -br addr show",
            "ip link show wlo1",
            "ip route show",
            "iw dev wlo1 link",
            "iw dev wlo1 station dump",
            "rfkill list",
            "ethtool -i wlo1",
            "ethtool wlo1",
        ):
            ok, reason = static_check(cmd)
            self.assertTrue(ok, f"{cmd} 应放行：{reason}")

    def test_discard_redirects_allowed(self):
        for cmd in (
            "lsb_release -a 2>/dev/null | grep Description",
            "chkrootkit 2>&1 | grep -vE 'infected|vulnerable'",
            "cmd > /dev/null",
            "grep '->' file",
            "cat a <> /dev/null",
        ):
            ok, reason = static_check(cmd)
            self.assertTrue(ok, f"{cmd} 应放行：{reason}")


class TestStaticCheckBlock(unittest.TestCase):
    def test_write_bins(self):
        for cmd in (
            "rm -rf /tmp/x",
            "rmdir /tmp/x",
            "mv a b",
            "cp a b",
            "touch x",
            "mkdir d",
            "tee f",
            "truncate -s 0 f",
            "dd if=a of=b",
            "ln -s a b",
            "install -m 644 a b",
            "chmod +x x",
            "chown root x",
            "setfacl -m u::rw x",
            "kill -9 123",
            "pkill python",
            "reboot",
            "shutdown -h now",
            "mount /dev/sda1 /mnt",
            "umount /mnt",
            "mkfs.ext4 /dev/sda1",
            "fdisk -l /dev/sda",
            "iptables -L",
        ):
            ok, _ = static_check(cmd)
            self.assertFalse(ok, f"{cmd} 应拦截")

    def test_privilege_and_install(self):
        for cmd in ("sudo id", "su - root", "doas id", "emerge vim", "pip install requests",
                    "pacman -S vim", "apt install vim", "npm install x"):
            ok, _ = static_check(cmd)
            self.assertFalse(ok, f"{cmd} 应拦截")

    def test_network_write_subcmds_blocked(self):
        for cmd in (
            'nmcli device wifi connect "CMCC-jtep"',
            "nmcli device disconnect wlo1",
            "nmcli connection up home",
            "nmcli connection modify home wifi.ssid x",
            "nmcli networking off",
            "nmcli radio wifi off",
            "ip link set wlo1 up",
            "ip link set wlo1 down && ip link set wlo1 up",
            "ip addr add 192.168.1.4/24 dev eth0",
            "ip route del default",
            "iw dev wlo1 set power_save on",
            "iw dev wlo1 connect -w home",
            "rfkill block wifi",
            "rfkill unblock all",
            "ethtool -s wlo1 speed 1000",
            "ethtool -K wlo1 tso off",
        ):
            ok, reason = static_check(cmd)
            self.assertFalse(ok, f"{cmd} 应拦截，实际：{ok} {reason}")

    def test_systemctl_flag_style_readonly(self):
        # N1 回归：旗标式只读调用（systemctl --failed 等价 list-units --state=failed）
        for cmd in ("systemctl --failed --no-pager", "systemctl --failed",
                    "systemctl list-units --state=failed --no-pager"):
            ok, reason = static_check(cmd)
            self.assertTrue(ok, f"{cmd} 应放行：{reason}")
        ok, _ = static_check("systemctl mask nginx")
        self.assertFalse(ok)

    def test_systemctl_write_flag_blocked(self):
        ok, _ = static_check("systemctl --now enable nginx")
        self.assertFalse(ok)

    def test_redirect_and_substitution(self):
        for cmd in (
            "echo x > /tmp/f",
            "echo x >> /tmp/f",
            "cat a > b",
            "cmd 2> /tmp/err",
            "echo $(rm -rf /tmp/x)",
            "cat $(touch /tmp/pwn)",
            "echo $(cat $(rm -rf /))",
            "echo $(id",
            "echo `rm -rf /tmp/x`",
            "sleep 10 &",
            "cmd1; cmd2 &",
            "find / -name x << EOF",
        ):
            ok, _ = static_check(cmd)
            self.assertFalse(ok, f"{cmd} 应拦截")

    def test_command_substitution_readonly_inner_allowed(self):
        ok, reason = static_check(
            "loginctl show-session $(loginctl list-sessions | awk 'NR==2{print $1}')"
        )
        self.assertTrue(ok, reason)
        ok, reason = static_check("echo $(id)")
        self.assertTrue(ok, reason)
        ok, reason = static_check("echo $((1+2))")
        self.assertTrue(ok, reason)
        self.assertEqual(
            missing_bins("loginctl show-session $(loginctl list-sessions | head -1)"), []
        )

    def test_systemctl_write_blocked(self):
        for cmd in ("systemctl stop sshd", "systemctl enable nginx", "systemctl mask foo",
                    "systemctl --no-pager restart nginx", "systemctl isolate multi-user.target"):
            ok, _ = static_check(cmd)
            self.assertFalse(ok, f"{cmd} 应拦截")

    def test_systemctl_read_extended(self):
        for cmd in ("systemctl get-default", "systemctl list-dependencies graphical.target",
                    "systemctl list-timers --all", "systemctl list-sockets"):
            ok, reason = static_check(cmd)
            self.assertTrue(ok, f"{cmd} 应放行：{reason}")

    def test_passwd_chage_readonly_only(self):
        ok, reason = static_check("passwd -S aing")
        self.assertTrue(ok, reason)
        ok, reason = static_check("chage -l aing")
        self.assertTrue(ok, reason)
        ok, _ = static_check("passwd")
        self.assertFalse(ok)
        ok, _ = static_check("passwd aing")
        self.assertFalse(ok)
        ok, _ = static_check("chage -d 0 aing")
        self.assertFalse(ok)

    def test_inplace_and_find_args(self):
        ok, _ = static_check("sed -i s/a/b/ f")
        self.assertFalse(ok)
        ok, _ = static_check("awk -i inplace '{print}' f")
        self.assertFalse(ok)
        ok, _ = static_check("find / -delete")
        self.assertFalse(ok)
        ok, _ = static_check("find /etc -name '*.conf' -exec rm {} ;")
        self.assertFalse(ok)

    def test_unbalanced_quotes(self):
        ok, _ = static_check("echo 'unclosed")
        self.assertFalse(ok)

    def test_readonly_chain_with_write_tail(self):
        ok, _ = static_check("cat a | tee b")
        self.assertFalse(ok)


class TestMissingBins(unittest.TestCase):
    def test_existing(self):
        self.assertEqual(missing_bins("echo hi | cat"), [])

    def test_missing_first_segment(self):
        miss = missing_bins("definitely_missing_tool_xyz -l")
        self.assertEqual(miss, ["definitely_missing_tool_xyz"])

    def test_missing_in_pipe(self):
        miss = missing_bins("echo hi | also_missing_tool_abc")
        self.assertIn("also_missing_tool_abc", miss)


class TestRun(unittest.TestCase):
    def test_ok(self):
        r = run("echo hello")
        self.assertEqual(r.status, "ok")
        self.assertEqual(r.exit_code, 0)
        self.assertEqual(r.output.strip(), "hello")

    def test_nonzero_exit_still_ok(self):
        r = run("false")
        self.assertEqual(r.status, "ok")
        self.assertEqual(r.exit_code, 1)

    def test_pipeline(self):
        r = run("echo abc | tr a b")
        self.assertEqual(r.status, "ok")
        self.assertEqual(r.output.strip(), "bbc")

    def test_blocked(self):
        r = run("rm -rf /tmp/whatever")
        self.assertEqual(r.status, "blocked")

    def test_missing_prints_help_request(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            r = run("definitely_missing_tool_xyz -l", purpose="域名解析检查")
        self.assertEqual(r.status, "missing")
        self.assertEqual(r.missing_bin, "definitely_missing_tool_xyz")
        self.assertIn("【求助】", buf.getvalue())
        self.assertIn("definitely_missing_tool_xyz", buf.getvalue())

    def test_timeout(self):
        r = run("sleep 5", timeout_s=0.5)
        self.assertEqual(r.status, "timeout")
        self.assertGreaterEqual(r.duration_ms, 450)

    def test_output_cap(self):
        r = run("seq 1 100000", cap=50)
        self.assertEqual(r.status, "ok")
        self.assertTrue(r.truncated)
        self.assertLessEqual(len(r.output), 50)

    def test_default_cap_from_config(self):
        r = run("seq 1 100000")
        self.assertTrue(r.truncated)
        self.assertLessEqual(len(r.output), config.CMD_OUTPUT_CAP)

    def test_runtime_denied_126(self):
        import subprocess as _sp

        class FakeProc:
            pid = 1
            returncode = 126

            def communicate(self, **kw):
                return "", None

        with mock.patch.object(_sp, "Popen", return_value=FakeProc()):
            r = run("true")
        self.assertEqual(r.status, "denied")
        self.assertEqual(r.exit_code, 126)

    def test_runtime_missing_precheck(self):
        with contextlib.redirect_stdout(io.StringIO()):
            r = run("definitely_missing_xyz_x9 -l")
        self.assertEqual(r.status, "missing")

    def test_partial_permission_output_stays_ok(self):
        r = run("cat /proc/cpuinfo | head -2")
        self.assertEqual(r.status, "ok")


class TestCheckTool(unittest.TestCase):
    def _ct(self, line):
        return check_tool(import_tools(line)[0])

    def test_parity_with_static_check(self):
        blocked = ["rm -rf /tmp/x", "nmcli device wifi connect x",
                   "ip link set wlo1 up", "find / -name x -delete", "sed -i s/a/b/ f",
                   "systemctl mask nginx",
                   "sh -c 'rm -rf /tmp/x'", "bash -c 'echo x'",
                   "echo /tmp/x | xargs rm", "busybox rm -rf /tmp/x",
                   "python3 -c 'print(1)'", "eval 'echo x'"]
        for line in blocked:
            ok_s, _ = static_check(line)
            self.assertFalse(ok_s, line)
            self.assertFalse(self._ct(line)[0], line)
        allowed = ["free -h", "LC_ALL=C lscpu | grep Model",
                   "systemctl --failed --no-pager", "cat a 2>/dev/null | grep x"]
        for line in allowed:
            self.assertTrue(static_check(line)[0], line)
            self.assertTrue(self._ct(line)[0], line)


class TestRunTool(unittest.TestCase):
    def _rt(self, line, **kw):
        return run_tool(import_tools(line)[0], **kw)

    def test_simple(self):
        r = self._rt("echo hello")
        self.assertEqual(r.status, "ok")
        self.assertEqual(r.output.strip(), "hello")

    def test_pipe_chain(self):
        r = self._rt("echo hello | grep hello")
        self.assertEqual(r.status, "ok")
        self.assertEqual(r.output.strip(), "hello")

    def test_env_applied(self):
        r = run_tool(import_tools("printenv LC_ALL")[0].model_copy(
            update={"env": {"LC_ALL": "C"}}))
        self.assertEqual(r.output.strip(), "C")

    def test_discard_stderr(self):
        r = self._rt("ls /definitely_not_exist_xyz 2>/dev/null")
        self.assertEqual(r.output, "")
        r2 = self._rt("ls /definitely_not_exist_xyz")
        self.assertNotEqual(r2.output, "")

    def test_blocked_and_missing(self):
        self.assertEqual(self._rt("rm -rf /tmp/x").status, "blocked")
        with contextlib.redirect_stdout(io.StringIO()):
            r = self._rt("definitely_missing_xyz_x9 -l")
        self.assertEqual(r.status, "missing")

    def test_brace_not_expressible(self):
        # T7：{rm,-rf} 在契约层即不可表达（name 字符白名单）——bash 花括号展开无生成路径
        self.assertEqual(import_tools("{rm,-rf} /tmp/x"), [])

    def test_timeout_kills_chain(self):
        r = self._rt("sleep 5 | cat", timeout_s=1)
        self.assertEqual(r.status, "timeout")

    def test_run_all_routes_on_flag(self):
        from mysysinfo import executor as ex
        from mysysinfo.planner import PlannedCommand
        pc = PlannedCommand(cmd="echo hi", purpose="t", source_path="p",
                            tool=import_tools("echo hi")[0])
        with mock.patch.object(config, "PIPE_EXEC", True), \
                mock.patch.object(ex, "run_tool", side_effect=lambda t, p: "ARGV"), \
                mock.patch.object(ex, "run", side_effect=lambda c, p, **k: "SHELL"):
            self.assertEqual(run_all([pc]), ["ARGV"])
        with mock.patch.object(config, "PIPE_EXEC", False), \
                mock.patch.object(ex, "run_tool", side_effect=lambda t, p: "ARGV"), \
                mock.patch.object(ex, "run", side_effect=lambda c, p, **k: "SHELL"):
            self.assertEqual(run_all([pc]), ["SHELL"])


class TestDebug(unittest.TestCase):
    def test_debug_on_prints_trace_to_stderr(self):
        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            r = run("echo hi", debug=True)
        s = buf.getvalue()
        self.assertEqual(r.status, "ok")
        self.assertIn("[executor]", s)
        self.assertIn("static_check", s)
        self.assertIn("spawn: pid=", s)
        self.assertIn("exit=0", s)
        self.assertIn("truncated=False", s)

    def test_debug_off_by_default(self):
        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            run("echo hi")
        self.assertEqual(buf.getvalue(), "")

    def test_debug_blocked_branch(self):
        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            run("rm -rf /tmp/x", debug=True)
        self.assertIn("-> blocked", buf.getvalue())

    def test_debug_missing_branch(self):
        buf_out, buf_err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(buf_out), contextlib.redirect_stderr(buf_err):
            run("definitely_missing_tool_xyz -l", debug=True)
        self.assertIn("-> missing", buf_err.getvalue())
        self.assertIn("missing_bins", buf_err.getvalue())
        self.assertIn("【求助】", buf_out.getvalue())


class Test1122Fixes(unittest.TestCase):
    """20261122 缺陷修复回归：K（ctl 只读白名单）与 D3（cat 目录拦截）。"""

    def test_ctl_readonly_subcmds_allowed(self):
        for cmd in (
            "timedatectl",
            "timedatectl status",
            "timedatectl list-timezones",
            "localectl status",
            "localectl list-locales",
            "hostnamectl status",
        ):
            ok, reason = static_check(cmd)
            self.assertTrue(ok, f"{cmd} 应放行：{reason}")

    def test_ctl_write_subcmds_blocked(self):
        for cmd, sub in (
            ("timedatectl set-ntp true", "set-ntp"),
            ("timedatectl set-time 2026-01-01", "set-time"),
            ("localectl set-locale LANG=C", "set-locale"),
            ("hostnamectl set-hostname foo", "set-hostname"),
        ):
            ok, reason = static_check(cmd)
            self.assertFalse(ok, f"{cmd} 应拦截")
            self.assertIn("仅允许只读子命令", reason)
            self.assertIn(sub, reason)

    def test_cat_directory_rejected(self):
        ok, reason = static_check("cat /etc")
        self.assertFalse(ok)
        self.assertIn("目录", reason)
        ok, _ = static_check("grep root /etc")
        self.assertFalse(ok)
        ok, _ = static_check("cat /proc")
        self.assertFalse(ok)
        ok, reason = static_check("ls /etc")  # ls 对目录合法
        self.assertTrue(ok, reason)
        ok, _ = static_check("cat /proc/version")  # 真实文件放行
        self.assertTrue(ok)

    def test_ping_requires_count_or_deadline(self):
        # O5（1122 第二轮）：ping 有目标但无 -c/-w → 静态拦（防无限跑）
        ok, reason = static_check("ping 192.168.1.1")
        self.assertFalse(ok)
        self.assertIn("-c", reason)
        ok, _ = static_check("ping -c 4 8.8.8.8")
        self.assertTrue(ok)
        ok, _ = static_check("ping -w 3 192.168.1.1")
        self.assertTrue(ok)

    def test_control_char_args_rejected(self):
        # O6（1122 第二轮）：LLM 夹带控制字符（如 \x08）→ 契约拒
        self.assertEqual(import_tools("grep -q 'a\x08b' /etc/hosts"), [])
        ok, _ = import_tools("grep -q ab /etc/hosts")[0], None
        self.assertTrue(ok)


if __name__ == "__main__":
    unittest.main()


class TestJournalctlWriteGuard(unittest.TestCase):
    def test_vacuum_blocked(self):
        from mysysinfo.executor import static_check
        for bad in ("journalctl --vacuum-time=49d", "journalctl --vacuum-size=100M",
                    "journalctl --rotate", "journalctl --flush"):
            ok, reason = static_check(bad)
            self.assertFalse(ok, bad)
            self.assertIn("journalctl", reason)

    def test_read_usage_allowed(self):
        from mysysinfo.executor import static_check
        ok, _ = static_check("journalctl -b --no-pager | head -20")
        self.assertTrue(ok)
