import io
import json
import unittest
from unittest.mock import Mock, patch

import sweep_sampler as sampler


def chat_body(turns):
    messages = [{"role": "system"}, {"role": "user"}]
    for _ in range(turns):
        messages.extend([{"role": "assistant"}, {"role": "tool"}])
    return json.dumps({"messages": messages, "stream": True}, indent=2).encode()


class SamplerTests(unittest.TestCase):
    def test_rp100_preserves_bytes(self):
        body = chat_body(5)
        self.assertEqual(sampler.apply_config("rp100", body), body)

    def test_narrow_window_preserves_other_fields(self):
        body = chat_body(0)
        expected = dict(json.loads(body), repeat_penalty=1.04, repeat_last_n=1024)
        self.assertEqual(json.loads(sampler.apply_config("rp104w1k", body)), expected)

    def test_adaptive_counts_assistant_messages_per_request(self):
        for turns in (0, 3, 2, 5):
            with self.subTest(turns=turns):
                body = chat_body(turns)
                result = sampler.apply_config("rpA3", body)
                if turns < 3:
                    self.assertEqual(result, body)
                else:
                    expected = dict(json.loads(body), repeat_penalty=1.04, repeat_last_n=4096)
                    self.assertEqual(json.loads(result), expected)

    def test_missing_or_invalid_messages(self):
        for body in (b'{ }', b'{"messages":null}', b'{"messages":{"role":"assistant"}}',
                     b'{"messages":[null, "assistant", {}, {"role":"Assistant"}]}'):
            with self.subTest(body=body):
                self.assertEqual(sampler.apply_config("rpA3", body), body)

    def test_bad_json_preserves_bytes(self):
        for name in ("rp104w1k", "rpA3"):
            with self.subTest(name=name):
                self.assertEqual(sampler.apply_config(name, b'{"messages":'), b'{"messages":')

    def test_report_description(self):
        description = sampler.describe_config("rpA3")
        for part in ("1.04", "4096", "≥3 lượt assistant", "mặc định"):
            self.assertIn(part, description)
        self.assertEqual(sampler.describe_config("rp100"), "mặc định")

    def test_forward_stats_without_network(self):
        with patch.dict(sampler.STATS, clear=True), patch("sweep_sampler.http.client.HTTPConnection") as connect:
            upstream = connect.return_value
            response = upstream.getresponse.return_value
            response.getheaders.return_value = []
            response.read1.return_value = b""
            for name, body in (("rp100", chat_body(3)), ("rp104w1k", chat_body(0)),
                               ("rpA3", chat_body(2)), ("rpA3", chat_body(3)), ("rpA3", b"{")):
                handler = Mock(path=f"/cfg/{name}/v1/chat/completions", upstream=sampler.Inject.upstream,
                               rfile=io.BytesIO(body), headers={"Content-Length": str(len(body))})
                sampler.Inject._forward(handler, "POST")
                sent = upstream.request.call_args.kwargs
                self.assertEqual(sent["body"], sampler.apply_config(name, body))
                self.assertEqual(sent["headers"]["Content-Length"], str(len(sent["body"])))
            self.assertEqual(dict(sampler.STATS), {
                "rp100": 1, "rp104w1k": 1, "rp104w1k:injected": 1,
                "rpA3": 3, "rpA3:early": 1, "rpA3:late": 1, "rpA3:injected": 1, "bad-json": 1,
            })
