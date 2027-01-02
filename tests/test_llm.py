import io
import json
import os
import unittest
from unittest.mock import MagicMock, mock_open, patch
from urllib.error import HTTPError

import llm


def rate_limit(period="Minute"):
    details = [{"violations": [{"quotaId": "GeneratePer" + period}]}, {"retryDelay": "42s"}]
    body = json.dumps({"error": {"details": details}}).encode()
    return HTTPError("https://example.org", 429, "quota", {}, io.BytesIO(body))


class RetryTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, GEMINI_API_KEY="test-key"))
        self.enterContext(patch.object(llm, "load_dotenv"))
        self.enterContext(patch.object(llm, "LOG"))
        self.enterContext(patch.object(llm.sys, "stderr", io.StringIO()))
        self.sleep = self.enterContext(patch.object(llm.time, "sleep"))
        self.send = self.enterContext(patch.object(llm, "urlopen"))
        self.log = mock_open()
        llm.LOG.open = self.log

    def test_retries_same_request_and_logs_both(self):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = (
            b'{"candidates":[{"content":{"parts":[{"text":"{}"}]}}]}')
        self.send.side_effect = [rate_limit(), response]
        self.assertEqual(llm.ask_json("m", "prompt", {}, temperature=0), {})
        self.sleep.assert_called_once_with(43)
        self.assertEqual(self.send.call_args_list[0], self.send.call_args_list[1])
        self.assertEqual(self.log().write.call_count, 2)

    def test_zero_quota(self):
        exc = rate_limit()
        exc.read = lambda: b'{"error":{"details":[{"violations":[{"quotaValue":"0"}]}]}}'
        self.send.side_effect = exc
        with self.assertRaisesRegex(RuntimeError, "429"):
            llm.ask_json("m", "prompt", {})
        self.sleep.assert_not_called()

    def test_waits_beyond_three_retries(self):
        self.send.side_effect = [rate_limit() for _ in range(4)] + [rate_limit("Day"), TimeoutError()]
        with self.assertRaises(TimeoutError):
            llm.ask_json("m", "prompt", {})
        self.assertEqual(self.sleep.call_count, 5)
