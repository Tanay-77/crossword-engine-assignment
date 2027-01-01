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
ROW = dict(answer="MEDAL", clue="Prize", topic="sports", url=URL, is_name=False)


class CreatorTests(unittest.TestCase):
    def test_review_requires_varied_clues(self):
        words = [dict(ROW, id="1A", source=ARTICLE),
                 dict(ROW, answer="CUP", id="2D", source=ARTICLE)]
        replies = [{"1A": "A prize", "2D": "A prize"},
                   {"1A": "Podium prize", "2D": "Trophy with handles"},
                   {"1A": "Podium prize", "2D": "Which trophy has handles?"}]
        with patch.object(llm, "ask_json", side_effect=replies) as ask:
            creator.review_clues(words, {URL: ARTICLE}, creator.read_playbook())
            self.assertEqual(ask.call_count, 3)

    def test_no_blanks(self):
        for clue in ("The ___ winner", "Fill in the blank", "The ... winner", "Who won [ ]?"):
            self.assertFalse(creator.valid_clue("CUP", clue))
        words = [dict(ROW, id="1A", source=ARTICLE)]
        with patch.object(llm, "ask_json", side_effect=[{"1A":"Gold ___"}, {"1A":"Podium prize"}]):
            creator.review_clues(words, {URL: ARTICLE}, creator.read_playbook())
        self.assertEqual(words[0]["clue"], "Podium prize")

    def test_rejections(self):
        bad = [None, {}, dict(ROW, is_name="false"), dict(ROW, url=URL + "/fake"), dict(ROW, topic="other"),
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

    def test_name_limit_and_article_reuse(self):
        names = [dict(is_name=True, source={"url": URL + str(i)}) for i in range(4)]
        self.assertTrue(creator.can_add(names[2], names[:2], 3))
        self.assertFalse(creator.can_add(names[2], names[:2], 2))
        self.assertFalse(creator.can_add(names[3], names[:3], 3))
        self.assertTrue(creator.can_add(dict(names[3], is_name=False), names[:3], 3))
        self.assertFalse(creator.can_add(dict(names[0], is_name=False), names[:2], 3))

    def test_cached_news_to_checked_grid(self):
        book = dict(creator.read_playbook(), topic_quota=QUOTA, headline_share=0.5,
                    answer_familiarity=2, clue_directness=5)
        rows, articles = [], []
        for i, candidate in enumerate(CANDIDATES):
            url = URL + str(i)
            answer = candidate["answer"]
            rows.append(dict(candidate, url=url, clue="Fixture clue", is_name=i % 3 == 0))
            articles.append(dict(ARTICLE, url=url, topic=candidate["topic"],
                                 headline=answer if i % 2 else "Update", body=answer))
        articles.append(dict(ARTICLE, published_date="2026-12-29", url=URL + "/old"))
        def respond(model, prompt, schema):
            if schema["type"] == "array":
                return rows
            return {key: f"Reviewed fixture {key}" + ("?" if i % 2 else "")
                    for i, key in enumerate(schema["required"])}

        with patch.object(creator, "read_playbook", return_value=book), \
             patch.object(Path, "read_text", return_value=json.dumps(articles)), \
             patch.object(llm, "ask_json", side_effect=respond) as ask:
            puzzle, locations = creator.create_puzzle(DAY)
            prompt = ask.call_args_list[0].args[1]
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
        urls = [w["source"]["url"] for w in puzzle["words"]]
        self.assertEqual(len(set(urls)), 8)
        self.assertLessEqual(sum(r["is_name"] for r in rows if r["url"] in urls), 3)
        for w in puzzle["words"]:
            self.assertTrue(w["clue"].startswith("Reviewed fixture"))
            self.assertNotIn("is_name", w)
            self.assertNotIn("in_headline", w)
            i = int(w["source"]["url"][len(URL):])
            self.assertEqual(locations[w["id"]], "headline" if i % 2 else "body_only")
        self.assertEqual(puzzle["plays"], [])
        puzzle["plays"] = [dict(persona=p, attempts=[], gave_up=False, words_solved=0)
                           for p in LIMIT]
        self.assertEqual(check(puzzle), [])

    def test_review_rejects_answer_leaks_and_missing_clues(self):
        words = [dict(ROW, id="1A", source=ARTICLE)]
        for reply in ({}, {"1A": "Me dal winner"}):
            with patch.object(llm, "ask_json", return_value=reply), self.assertRaises(ValueError):
                creator.review_clues(words, {URL: ARTICLE}, creator.read_playbook())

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
