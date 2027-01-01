import json
import os
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import creator
import llm
from check_puzzle import LIMIT, check
from grid import GridError
from test_grid import CANDIDATES, QUOTA

DAY = "2026-12-30"
URL = "https://example.org/story"
ARTICLE = dict(title="Cup final", headline="Cup final", topic="sports", url=URL,
               body="The medal went to New York at the party.", published_date=DAY)
ROW = dict(answer="MEDAL", clue="Prize", topic="sports", url=URL)


class CreatorTests(unittest.TestCase):
    def test_rejections(self):
        bad = [None, {}, dict(ROW, url=URL + "/fake"), dict(ROW, topic="other"),
               dict(ROW, answer="ART"), dict(ROW, answer="OTHER"),
               dict(ROW, answer="medal"), dict(ROW, answer="NEW YORK"),
               dict(ROW, answer="TO"), dict(ROW, answer=None),
               dict(ROW, clue=" "), dict(ROW, clue="A me-d al!")]
        self.assertEqual(creator.validate(bad, {URL: ARTICLE}), [])

    def test_location_and_duplicate(self):
        rows = [ROW, ROW, dict(ROW, answer="CUP"), dict(ROW, answer="NEWYORK")]
        kept = creator.validate(rows, {URL: ARTICLE})
        self.assertEqual([(w["answer"], w["in_headline"]) for w in kept],
                         [("MEDAL", False), ("CUP", True), ("NEWYORK", False)])

    def test_cached_news_to_checked_grid(self):
        book = dict(creator.read_playbook(), topic_quota=QUOTA, headline_share=0.5,
                    answer_familiarity=2, clue_directness=5)
        rows, articles = [], []
        for i, candidate in enumerate(CANDIDATES):
            url = URL + str(i)
            answer = candidate["answer"]
            rows.append(dict(candidate, url=url, clue="Fixture clue"))
            articles.append(dict(ARTICLE, url=url, topic=candidate["topic"],
                                 headline=answer if i % 2 else "Update", body=answer))
        articles.append(dict(ARTICLE, published_date="2026-12-29", url=URL + "/old"))
        with patch.object(creator, "read_playbook", return_value=book), \
             patch.object(Path, "read_text", return_value=json.dumps(articles)), \
             patch.object(llm, "ask_json", return_value=rows) as ask:
            puzzle, locations = creator.create_puzzle(DAY)
            prompt = ask.call_args.args[1]
            self.assertIn("directness: 5/5", prompt)
            self.assertIn("familiarity: 2/5", prompt)
            self.assertNotIn(URL + "/old", prompt)
            book["headline_share"] = 1
            for a in articles:
                a["headline"] = "Update"
            Path.read_text.return_value = json.dumps(articles)
            with self.assertRaisesRegex(GridError, "headline"):
                creator.create_puzzle(DAY)

        self.assertEqual(Counter(locations.values()), {"headline": 4, "body_only": 4})
        self.assertEqual(Counter(w["topic"] for w in puzzle["words"]), QUOTA)
        for w in puzzle["words"]:
            self.assertNotIn("in_headline", w)
            i = int(w["source"]["url"][len(URL):])
            self.assertEqual(locations[w["id"]], "headline" if i % 2 else "body_only")
        self.assertEqual(puzzle["plays"], [])
        puzzle["plays"] = [dict(persona=p, attempts=[], gave_up=False, words_solved=0)
                           for p in LIMIT]
        self.assertEqual(check(puzzle), [])

    def test_wrapper_logs_both_sides_without_key(self):
        log = creator.ROOT / f"{uuid4()}.jsonl"
        self.addCleanup(log.unlink, missing_ok=True)
        reply = {"candidates": [{"content": {"parts": [{"text": json.dumps([ROW])}]}}]}
        with patch.object(llm, "LOG", log), patch.dict(os.environ, GEMINI_API_KEY="private-key"), \
             patch.object(llm, "urlopen") as send:
            send.return_value.__enter__.return_value.read.return_value = json.dumps(reply).encode()
            self.assertEqual(llm.ask_json("model", "test prompt", creator.SCHEMA), [ROW])
        data = log.read_text(encoding="utf-8")
        self.assertNotIn("private-key", data)
        self.assertIn("test prompt", json.dumps(json.loads(data)["input"]))
        self.assertEqual(json.loads(json.loads(data)["output"]), reply)
