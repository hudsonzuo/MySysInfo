import unittest
from types import SimpleNamespace

from pydantic import BaseModel

from mysysinfo.llm import LLMError, chat_structured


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


if __name__ == "__main__":
    unittest.main()
