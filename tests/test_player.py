import hashlib
import json
import os
import unittest
from pathlib import Path
from unittest.mock import mock_open, patch

import player
from check_puzzle import LIMIT, check


def state(call):
    return json.loads(call.args[1].removeprefix(player.PROMPT))


class PlayerTests(unittest.TestCase):
    def setUp(self):
        self.puzzle = json.loads(Path(__file__).with_name("sample_puzzle.json").read_text(encoding="utf-8"))
        self.articles = [dict(headline=f"H{i}", body=f"BODY{i}", url="hidden",
                              topic=topic, published_date=self.puzzle["news_date"])
                         for i, topic in enumerate(["sports", "entertainment", "current_affairs",
                                                    "other", "sports"])]
        self.articles.append(dict(self.articles[0], headline="OLD", published_date="2026-12-29"))
        self.log = self.enterContext(patch.object(Path, "open", new=mock_open()))
        self.enterContext(patch.object(Path, "read_bytes", return_value=b"player code"))
        self.original_ask = player.llm.ask_json
        self.ask = self.enterContext(patch.object(player.llm, "ask_json"))

    def test_context_limits_and_fingerprints(self):
        self.ask.side_effect = lambda m, p, s, **kw: dict(
            word=s["properties"]["word"]["enum"][-1], guess="")
        result = player.play(self.puzzle, self.articles)
        self.assertEqual(check(result), [])
        self.assertEqual(self.ask.call_count, sum(LIMIT.values()))
        offset = 0
        for run in result["plays"]:
            persona = run["persona"]
            self.assertTrue(run["gave_up"])
            self.assertEqual(run["words_solved"], 0)
            self.assertEqual(len(run["attempts"]), LIMIT[persona])
            for i in range(LIMIT[persona]):
                call = self.ask.call_args_list[offset + i]
                view = state(call)
                self.assertEqual(call.args[0], player.MODEL)
                self.assertEqual(call.kwargs["temperature"], 0.0)
                self.assertEqual(len(view["remaining"]), 8-i)
                self.assertEqual(view["grid"], ["".join("#" if c == "#" else "." for c in row)
                                                for row in self.puzzle["grid"]])
                self.assertEqual(view["news"], [
                    {k: a[k] for k in (["headline", "body"] if a["topic"] + "_fan" == persona
                                       else ["headline"])} for a in self.articles[:-1]])
                self.assertEqual(set(view), {"grid", "news", "clues", "remaining"})
                for w in self.puzzle["words"]:
                    clue = view["clues"][w["id"]]
                    self.assertEqual(set(clue), {"clue", "length", "row", "col", "direction"})
                    self.assertEqual(clue["length"], len(w["answer"]))
                self.assertNotIn("example.com", call.args[1])
            offset += LIMIT[persona]
        entry = json.loads(self.log().write.call_args.args[0])
        self.assertEqual(entry["code_sha256"], hashlib.sha256(b"player code").hexdigest())
        self.assertEqual(entry["prompt_sha256"], hashlib.sha256(player.PROMPT.encode()).hexdigest())

    def test_misses_reset_and_grid_crossings(self):
        self.ask.side_effect = [dict(word=k, guess=g) for k, g in [
            ("2D", "WRONG"), ("4D", ""), ("3A", "album"), ("1D", "TRAILER"),
            ("5D", ""), ("6D", "X"), ("7A", "")]]
        run = player.play_persona("sports_fan", self.puzzle, self.articles[:-1])
        calls = self.ask.call_args_list
        self.assertEqual(state(calls[0])["grid"], state(calls[2])["grid"])
        self.assertEqual(state(calls[3])["grid"][2], "ALBUM#.##")
        self.assertEqual("".join(r[0] for r in state(calls[4])["grid"]), "TRAILER##")
        self.assertEqual(run["words_solved"], 2)
        self.assertTrue(run["gave_up"])
        self.assertEqual(len(run["attempts"]), 7)
        self.assertNotIn("8A", [a["word"] for a in run["attempts"]])

    def test_all_attempted_and_no_memory(self):
        self.ask.side_effect = [dict(word=w["id"], guess=w["answer"])
                                for w in self.puzzle["words"]] * 6
        for _ in range(2):
            result = player.play(self.puzzle, self.articles)
            for run in result["plays"]:
                self.assertEqual(run["words_solved"], 8)
                self.assertFalse(run["gave_up"])
        calls = self.ask.call_args_list
        self.assertEqual(state(calls[0]), state(calls[24]))
        self.assertEqual(self.log().write.call_count, 2)

    def test_repeated_word_rejected(self):
        self.ask.return_value = dict(word="1D", guess="")
        with self.assertRaisesRegex(ValueError, "remaining"):
            player.play(self.puzzle, self.articles)

    def test_wrapper_sends_zero_temperature(self):
        response = {"candidates": [{"content": {"parts": [{"text": "{}"}]}}]}
        with patch.dict(os.environ, GEMINI_API_KEY="test-key"), \
             patch.object(player.llm, "load_dotenv"), patch.object(player.llm, "urlopen") as send:
            send.return_value.__enter__.return_value.read.return_value = json.dumps(response).encode()
            self.original_ask(player.MODEL, "prompt", {}, temperature=player.TEMPERATURE)
            payload = json.loads(send.call_args.args[0].data)
            self.assertEqual(payload["generationConfig"]["temperature"], 0.0)
