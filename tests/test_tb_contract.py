import unittest
from datetime import datetime

from pydantic import ValidationError

from treebuilder.contract import (
    Claim,
    DraftEdit,
    GateResult,
    NodeFinding,
    ProbeResult,
    VerifyReport,
)


def probe(**kw):
    base = dict(
        path="pkg-软件信息/已装清单",
        cmd="equery list '*'",
        exit=0,
        status="ok",
        out_path="/home/x/probes/pkg.out",
        ran_at=datetime(2026, 12, 10, 8, 0, 0),
    )
    base.update(kw)
    return ProbeResult(**base)


class TestProbeResult(unittest.TestCase):
    def test_happy_path(self):
        p = probe()
        self.assertEqual(p.status, "ok")
        self.assertEqual(p.ran_at.year, 2026)

    def test_missing_requires_exit_none(self):
        with self.assertRaises(ValidationError):
            probe(status="missing", exit=127)

    def test_timeout_requires_exit_none(self):
        with self.assertRaises(ValidationError):
            probe(status="timeout", exit=1)

    def test_ok_requires_exit_int(self):
        with self.assertRaises(ValidationError):
            probe(status="ok", exit=None)

    def test_denied_requires_exit_int(self):
        with self.assertRaises(ValidationError):
            probe(status="denied", exit=None)

    def test_bad_status_literal(self):
        with self.assertRaises(ValidationError):
            probe(status="crashed")

    def test_empty_path_rejected(self):
        with self.assertRaises(ValidationError):
            probe(path="  ")


class TestNodeFinding(unittest.TestCase):
    def test_kinds(self):
        for kind in ("cmd_failed", "output_drift", "tool_missing", "file_gone", "snapshot_stale"):
            f = NodeFinding(path="net-网络/基础配置", kind=kind, evidence="old=1587 new=1602")
            self.assertEqual(f.kind, kind)

    def test_bad_kind_rejected(self):
        with self.assertRaises(ValidationError):
            NodeFinding(path="a", kind="drift", evidence="e")

    def test_empty_evidence_rejected(self):
        with self.assertRaises(ValidationError):
            NodeFinding(path="a", kind="file_gone", evidence=" ")


class TestDraftEdit(unittest.TestCase):
    def test_happy_path_with_claims(self):
        d = DraftEdit(
            path="pkg-软件信息/已装清单",
            file="README.md",
            new_text="# 已装清单\n",
            rationale="快照值 1587 漂移为 1602（probes 证据行 3）",
            claims=[Claim(value="1602", source_cmd="equery list '*' | wc -l")],
        )
        self.assertEqual(d.claims[0].value, "1602")
        self.assertEqual(d.claims[0].source_cmd, "equery list '*' | wc -l")

    def test_keys_file_allowed(self):
        d = DraftEdit(path="floor-底层不变/硬件/新节点", file="keys.md",
                      new_text="keys: x\n", rationale="新建节点配套词表")
        self.assertEqual(d.file, "keys.md")

    def test_bad_file_rejected(self):
        with self.assertRaises(ValidationError):
            DraftEdit(path="a", file="README.txt", new_text="x", rationale="r")

    def test_empty_rationale_rejected(self):
        with self.assertRaises(ValidationError):
            DraftEdit(path="a", file="README.md", new_text="x", rationale="")

    def test_claims_default_empty(self):
        d = DraftEdit(path="a", file="README.md", new_text="x", rationale="r")
        self.assertEqual(d.claims, [])


class TestVerifyReport(unittest.TestCase):
    def _gates(self, w1=True, w2=True, w3=True):
        def g(ok):
            return GateResult(passed=ok, rejects=[] if ok else ["证据行"])
        return {"W1": g(w1), "W2": g(w2), "W3": g(w3)}

    def test_all_pass(self):
        r = VerifyReport(path="a", passed=True, gates=self._gates())
        self.assertTrue(r.passed)
        self.assertEqual(set(r.gates), {"W1", "W2", "W3"})

    def test_missing_gate_rejected(self):
        gates = {"W1": GateResult(passed=True), "W2": GateResult(passed=True)}
        with self.assertRaises(ValidationError):
            VerifyReport(path="a", passed=False, gates=gates)

    def test_w2_fail_blocks_pass(self):
        r = VerifyReport(path="a", passed=False, gates=self._gates(w2=False))
        self.assertFalse(r.gates["W2"].passed)

    def test_passed_true_with_failed_gate_rejected(self):
        with self.assertRaises(ValidationError):
            VerifyReport(path="a", passed=True, gates=self._gates(w1=False))

    def test_rejects_collected(self):
        gates = {"W1": GateResult(passed=True), "W2": GateResult(passed=False, rejects=["数值 18 无溯源"]),
                 "W3": GateResult(passed=True)}
        r = VerifyReport(path="a", passed=False, gates=gates)
        self.assertEqual(r.gates["W2"].rejects, ["数值 18 无溯源"])


if __name__ == "__main__":
    unittest.main()
