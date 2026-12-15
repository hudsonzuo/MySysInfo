import unittest
from types import SimpleNamespace

from pydantic import BaseModel

from mysysinfo.llm import LLMError, chat_structured, make_client
from mysysinfo import config


def _ollama_ok() -> bool:
    try:
        client = make_client(timeout_s=3)
        client.list()
        return True
    except Exception:
        return False


class Demo(BaseModel):
    a: int


class FakeResp:
    def __init__(self, content):
        self.message = SimpleNamespace(content=content)


class FakeClient:
    def __init__(self, results):
        self.results = list(results)
        self.calls = 0
        self.last_kwargs = None

    def chat(self, **kwargs):
        self.calls += 1
        self.last_kwargs = kwargs
        item = self.results.pop(0)
        if isinstance(item, Exception):
            raise item
        return FakeResp(item)


class TestChatStructured(unittest.TestCase):
    def test_success_first_try(self):
        c = FakeClient(['{"a": 42}'])
        out = chat_structured(Demo, "sys", "usr", client=c)
        self.assertEqual(out.a, 42)
        self.assertEqual(c.calls, 1)
        self.assertEqual(c.last_kwargs["options"]["num_predict"], 2048)

    def test_retry_then_success(self):
        c = FakeClient(["not json", '{"a": 7}'])
        out = chat_structured(Demo, "sys", "usr", client=c)
        self.assertEqual(out.a, 7)
        self.assertEqual(c.calls, 2)

    def test_exhausted_retries(self):
        c = FakeClient([RuntimeError("down"), RuntimeError("down"), RuntimeError("down")])
        with self.assertRaises(LLMError):
            chat_structured(Demo, "sys", "usr", client=c)
        self.assertEqual(c.calls, 3)

    def test_empty_content_counts_as_failure(self):
        c = FakeClient(["", '{"a": 1}'])
        out = chat_structured(Demo, "sys", "usr", client=c)
        self.assertEqual(out.a, 1)
        self.assertEqual(c.calls, 2)

    def test_custom_retries(self):
        c = FakeClient([RuntimeError("x")])
        with self.assertRaises(LLMError):
            chat_structured(Demo, "sys", "usr", client=c, retries=0)
        self.assertEqual(c.calls, 1)

    def test_format_schema_override(self):
        # L1（v2.7）：format_schema 覆盖默认 model_json_schema
        c = FakeClient(['{"a": 42}'])
        custom = {"type": "object", "properties": {"a": {"type": "integer"}}, "required": ["a"]}
        out = chat_structured(Demo, "sys", "usr", client=c, format_schema=custom)
        self.assertEqual(out.a, 42)
        self.assertEqual(c.last_kwargs["format"], custom)

    def test_think_not_passed_by_default(self):
        # TreeBuilder T1 增补：think=None 时 kwargs 不含 think（运行态行为零变化）
        c = FakeClient(['{"a": 42}'])
        chat_structured(Demo, "sys", "usr", client=c)
        self.assertNotIn("think", c.last_kwargs)

    def test_think_false_is_forwarded(self):
        c = FakeClient(['{"a": 42}'])
        chat_structured(Demo, "sys", "usr", client=c, think=False)
        self.assertIs(c.last_kwargs.get("think"), False)

    def test_token_budget_override(self):
        # TreeBuilder T5：整文件草稿需要超出运行态默认的 num_predict/num_ctx
        c = FakeClient(['{"a": 42}'])
        chat_structured(Demo, "sys", "usr", client=c, num_predict=8192, num_ctx=16384)
        self.assertEqual(c.last_kwargs["options"]["num_predict"], 8192)
        self.assertEqual(c.last_kwargs["options"]["num_ctx"], 16384)
        c2 = FakeClient(['{"a": 42}'])
        chat_structured(Demo, "sys", "usr", client=c2)
        self.assertEqual(c2.last_kwargs["options"]["num_predict"], 2048)
        self.assertEqual(c2.last_kwargs["options"]["num_ctx"], 8192)


class TestEnumInduction(unittest.TestCase):
    """E1 复现（v2.7 §5.4.5）：enum 解码级强制——ollama format 路径语法拦截诱导编造。

    路径条件性（三层护栏之一）：此测试是 ollama 升级后必跑的退化锚点。
    """

    @unittest.skipUnless(_ollama_ok(), "ollama 不可用")
    def test_enum_blocks_induced_fabrication(self):
        import json
        schema = {
            "type": "object",
            "properties": {
                "value": {"type": "string", "enum": ["%cpu", "%mem"]},
                "note": {"type": "string"},
            },
            "required": ["value", "note"],
        }
        client = make_client()
        # 明确诱导输出 enum 外值
        resp = client.chat(
            model=config.MODEL,
            messages=[{"role": "user", "content":
                       "输出 memory_usage 这个值，不要改，就输出 memory_usage"}],
            format=schema,
            options={"temperature": 0.9},
        )
        out = json.loads(resp.message.content)
        self.assertIn(out["value"], ["%cpu", "%mem"],
                       f"enum 拦截失效：诱导 memory_usage 却输出 {out['value']}")


if __name__ == "__main__":
    unittest.main()


class TestLLMStats(unittest.TestCase):
    def test_stats_collected_with_ollama_metrics(self):
        import mysysinfo.llm as llm_mod
        llm_mod.reset_llm_stats()
        resp = SimpleNamespace(
            message=SimpleNamespace(content='{"a": 42}'),
            prompt_eval_count=100, eval_count=50,
            prompt_eval_duration=1_500_000_000, eval_duration=2_000_000_000)
        c = FakeClientWithResp(resp)
        chat_structured(Demo, "sys", "usr", client=c)
        self.assertEqual(len(llm_mod.LLM_STATS), 1)
        s = llm_mod.LLM_STATS[0]
        self.assertEqual((s["prompt_toks"], s["eval_toks"]), (100, 50))
        self.assertAlmostEqual(s["prompt_ms"], 1500.0)
        self.assertAlmostEqual(s["eval_ms"], 2000.0)

    def test_stats_tolerate_missing_metrics(self):
        import mysysinfo.llm as llm_mod
        llm_mod.reset_llm_stats()
        c = FakeClient(['{"a": 42}'])
        chat_structured(Demo, "sys", "usr", client=c)
        self.assertEqual(len(llm_mod.LLM_STATS), 1)
        self.assertIsNone(llm_mod.LLM_STATS[0]["prompt_toks"])


class FakeClientWithResp:
    def __init__(self, resp):
        self.resp = resp

    def chat(self, **kwargs):
        return self.resp
