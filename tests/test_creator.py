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
from tests.test_grid import CANDIDATES, QUOTA

DAY = "2026-12-30"
URL = "https://example.org/story"
ARTICLE = dict(title="Cup final", headline="Cup final", topic="sports", url=URL,
               body="The medal went to New York at the party.", published_date=DAY)
ROW = dict(answer="MEDAL", clue="Prize", topic="sports", url=URL, is_name=False)


def approval(answer="MEDAL", quote="Prize"):
    rival = {3:"MUG", 4:"TEAM", 5:"AWARD", 6:"TROPHY", 7:"RUNNERS", 8:"FOOTBALL", 9:"NEWSPAPER"}[len(answer)]
    return dict(vague=False, rivals=[dict(answer=rival, ruled_out_by=quote, conflict="Fixture contrast")],
                verdict="PASS", reason="", rewrite="")


class CreatorTests(unittest.TestCase):
    def setUp(self):
        self.reject = self.enterContext(patch.object(creator, "reject"))

    def test_competing_readings_from_training_puzzles(self):
        for answer, other, clue in [
            ("JAIL", "FINE", "Punishment for supply of doping substances"),
            ("SUIT", "VEST", "Tailored garment at a party"),
            ("LAW", "ACT", "Statute proposed for protecting geographical goods"),
            ("RIVER", "WATER", "Natural flow causing political disputes"),
            ("HAUL", "TAKE", "Total box office collection worldwide"),
        ]:
            with self.subTest(answer=answer):
                word = dict(answer=answer, clue=clue)
                rivals = [dict(answer=other.lower(), ruled_out_by="")]
                self.assertIn(other, creator.ambiguity_reason(word, rivals))

    def test_exclusions_must_be_in_the_clue(self):
        word = dict(answer="JAIL", clue="Punishment for supply of doping substances")
        for phrase in ("up to 10 yrs", "punish", word["clue"]):
            rivals = [dict(answer="FINE", ruled_out_by=phrase, conflict="Duration specified")]
            self.assertIn("FINE", creator.ambiguity_reason(word, rivals))

    def test_invalid_rivals_cannot_certify_a_clue(self):
        word = dict(answer="ELO", clue="System for a chess rating")
        rivals = [dict(answer=a, ruled_out_by="") for a in ("FIDE", "elo", "")]
        self.assertTrue(creator.ambiguity_reason(word, rivals))
        rivals.append(dict(answer="GDP", ruled_out_by="chess", conflict="Economic measure"))
        self.assertFalse(creator.ambiguity_reason(word, rivals))
        rivals.append(dict(answer="USC", ruled_out_by=""))
        self.assertIn("USC", creator.ambiguity_reason(word, rivals))

    def test_source_alone_cannot_rule_out_another_garment(self):
        word = dict(answer="SUIT", clue="Tailored garment at a party")
        rivals = [dict(answer="COAT", ruled_out_by="Tailored garment",
                       conflict="The article identifies the item as a full suit.")]
        self.assertIn("COAT", creator.ambiguity_reason(word, rivals))

    def test_only_rejected_clues_are_rewritten(self):
        words = [dict(ROW, id="1A", clue="Prize at the party", source=ARTICLE),
                 dict(ROW, id="2D", answer="CUP", clue="Trophy in the final", source=ARTICLE)]
        passed = dict(approval("CUP", "Trophy"), rewrite="Must not be applied")
        replies = [{"1A": dict(vague=False, verdict="REJECT", reason="Also fits award",
                               rewrite="New York's prize at the party"), "2D": passed},
                   {"1A": approval()}]
        with patch.object(llm, "ask_json", side_effect=replies) as ask:
            self.assertFalse(creator.review_clues(words, {URL: ARTICLE}, creator.read_playbook()))
        self.assertEqual(ask.call_args_list[0].args[1].count(ARTICLE["body"]), 2)
        self.assertEqual(ask.call_args.args[2]["required"], ["1A"])
        self.assertEqual(words[1]["clue"], "Trophy in the final")
        self.assertEqual(words[0]["clue"], "New York's prize at the party")
        self.assertEqual(self.reject.call_args.args[2], "Also fits award")

    def test_two_rewrites_then_drop(self):
        word = dict(ROW, id="1A", source=ARTICLE, clue="Prize at the party")
        replies = [{"1A": dict(vague=False, verdict="REJECT", reason=why, rewrite="Award for New York")}
                   for why in ("giveaway", "unsupported", "ambiguous")]
        with patch.object(llm, "ask_json", side_effect=replies) as ask:
            self.assertEqual(creator.review_clues([word], {URL: ARTICLE}, creator.read_playbook()), {"MEDAL"})
        self.assertEqual(self.reject.call_count, 3)
        self.assertNotIn("rewrite", ask.call_args.args[2]["properties"]["1A"]["required"])

    def test_code_overrules_pass_and_rechecks_repair(self):
        word = dict(ROW, id="1A", source=ARTICLE, clue="New York prize")
        replies = [{"1A": dict(approval(), rewrite="")}, {"1A": "Prize for New York"},
                   {"1A": approval()}]
        with patch.object(llm, "ask_json", side_effect=replies) as ask:
            self.assertFalse(creator.review_clues([word], {URL: ARTICLE}, creator.read_playbook()))
        self.assertEqual(word["clue"], "Prize for New York")
        self.assertEqual(ask.call_count, 3)

    def test_reading_advantage(self):
        headline = creator.clue_context(dict(answer="CUP"), ARTICLE)
        self.assertNotIn("body", headline)
        self.assertTrue(creator.grounded_clue(headline, "Trophy at stake in the final"))
        self.assertFalse(creator.grounded_clue(headline, "Prize for New York"))
        body = creator.clue_context(ROW, ARTICLE)
        self.assertEqual(body["location"], "body_only")
        self.assertTrue(creator.grounded_clue(body, "Prize for New York"))
        self.assertFalse(creator.grounded_clue(body, "Prize in the Cup final"))
        self.assertFalse(creator.grounded_clue(body, "New York prize"))
        self.assertTrue(creator.grounded_clue(body, "Prize for New York after the last game of the entire tournament on Saturday"))
        self.assertFalse(creator.grounded_clue(body, "Prize for New York after the last game of the entire tournament on Saturday evening"))

    def test_vagueness_and_alternative_override_pass(self):
        for vague, alternative in [(True, ""), (False, "AWARD")]:
            with self.subTest(vague=vague, alternative=alternative):
                word = dict(ROW, id="1A", source=ARTICLE, clue="Prize at the party")
                first = dict(vague=vague, rivals=[dict(answer=alternative, ruled_out_by="")], verdict="PASS",
                             rewrite="Prize for New York")
                final = approval()
                with patch.object(llm, "ask_json", side_effect=[{"1A": first}, {"1A": final}]):
                    self.assertFalse(creator.review_clues([word], {URL: ARTICLE}, creator.read_playbook()))
                self.assertEqual(word["clue"], "Prize for New York")
                self.assertIn("Vague" if vague else "AWARD", self.reject.call_args.args[2])

    def test_no_blanks(self):
        for clue in ("The ___ winner", "Fill in the blank", "The ... winner", "Who won [ ]?"):
            self.assertFalse(creator.valid_clue("CUP", clue))
        word = dict(ROW, id="1A", source=ARTICLE, clue="Gold ___ for New York")
        replies = [{"1A": dict(approval(), rewrite="Prize for New York")},
                   {"1A": approval()}]
        with patch.object(llm, "ask_json", side_effect=replies):
            creator.review_clues([word], {URL: ARTICLE}, creator.read_playbook())
        self.assertEqual(word["clue"], "Prize for New York")
        self.assertEqual(self.reject.call_count, 1)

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
            rows.append(dict(candidate, url=url, clue=f"Reviewed fixture for {i}", is_name=i % 3 == 0))
            articles.append(dict(ARTICLE, url=url, topic=candidate["topic"],
                                 headline=answer + " fixture" if i % 2 else "Update", body=answer + " fixture"))
        articles.append(dict(ARTICLE, published_date="2026-12-29", url=URL + "/old"))
        def respond(model, prompt, schema):
            if schema["type"] == "array":
                return rows
            self.assertEqual(len(schema["required"]), 8)
            return {key: approval(item["answer"], "fixture") for key, item in json.loads(prompt.splitlines()[-3]).items()}

        with patch.object(creator, "read_playbook", return_value=book), \
             patch.object(Path, "read_text", return_value=json.dumps(articles)), \
             patch.object(llm, "ask_json", side_effect=respond) as ask:
            puzzle, locations = creator.create_puzzle(DAY)
            prompt = ask.call_args_list[0].args[1]
            self.assertIn("directness: 5/5", prompt)
            self.assertIn("familiarity: 2/5", prompt)
            self.assertNotIn(URL + "/old", prompt)
            # A failed answer cannot return, even if the new grid crosses differently.
            removed = puzzle["words"][0]["answer"]
            with patch.object(creator, "review_clues", side_effect=[{removed}, set()]) as review:
                rebuilt, _ = creator.create_puzzle(DAY)
                self.assertEqual(review.call_count, 2)
                self.assertNotIn(removed, [w["answer"] for w in rebuilt["words"]])
                self.assertTrue(all("_approved" not in w for w in rebuilt["words"]))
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
