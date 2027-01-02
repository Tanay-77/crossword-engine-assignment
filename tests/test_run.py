import io
import json
import shutil
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import run
from check_puzzle import LIMIT


class TrainingTests(unittest.TestCase):
    def setUp(self):
        self.book = run.creator.read_playbook()
        self.sample = json.loads(Path(__file__).with_name("sample_puzzle.json").read_text(encoding="utf-8"))
        self.locations = {w["id"]: "headline" for w in self.sample["words"]}
        self.locations["1D"] = "body_only"
        self.root = run.ROOT / ("test-run-" + uuid4().hex)
        cache = self.root / "news"
        cache.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, self.root)
        self.enterContext(patch.object(run, "ROOT", self.root))
        self.enterContext(patch.object(run.news, "CACHE", cache))
        self.enterContext(patch.object(run.player, "RUN_LOG", self.root / "player.jsonl"))
        self.enterContext(patch("sys.stdout", new_callable=io.StringIO))
        for n in range(27, 32):
            day = f"2026-12-{n}"
            articles = [dict(topic=t, headline=str(i), body="text", published_date=day)
                        for t, count in self.book["topic_quota"].items() for i in range(count)]
            run.save(cache / f"{day}.json", articles)

    def draft(self, day, *, book, pool):
        puzzle = dict(self.sample, news_date=day, puzzle_id=day, plays=[])
        for word in puzzle["words"]:
            word["source"]["published_date"] = day
        return puzzle, self.locations

    def test_five_rounds(self):
        log = self.root / "improvement_log.md"
        log.write_text("Earlier run\n", encoding="utf-8")
        words = self.sample["words"]
        guesses = [dict(word=w["id"], guess=w["answer"] if i < 7 else "")
                   for _ in range(5) for who in LIMIT
                   for i, w in enumerate(words)]
        with patch.object(run.creator, "create_puzzle", side_effect=self.draft) as make, \
             patch.object(run.player.llm, "ask_json", side_effect=guesses) as ask:
            run.train()
        self.assertEqual(make.call_count, 5)
        self.assertEqual(ask.call_count, 5 * 3 * 8)
        text = log.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("Earlier run"))
        self.assertEqual(text.count("Score **3**"), 5)
        self.assertIn("sports_fan solved 7 of 8", text)
        folders = sorted((self.root / "data/training").glob("*/round-*"))
        self.assertEqual(len(folders), 5)
        previous = self.book
        for folder, call, day in zip(folders, make.call_args_list, run.training_days()):
            def load(name):
                return json.loads((folder / name).read_text(encoding="utf-8"))
            self.assertEqual(call.args, (day,))
            self.assertEqual(call.kwargs["book"], previous)
            self.assertEqual(load("playbook.json"), previous)
            self.assertEqual(load("puzzle.json")["plays"][0]["words_solved"], 7)
            self.assertFalse((folder / "play-2.json").exists())
            updated = load("next_playbook.json")
            self.assertEqual(sum(previous[k] != updated[k] for k in previous), 1)
            previous = updated

    def test_checker_stops_before_analysis(self):
        with patch.object(run.creator, "create_puzzle", side_effect=self.draft) as make, \
             patch.object(run.player, "play", return_value=dict(self.sample, plays=[])), \
             patch.object(run, "analyse") as analyse:
            with self.assertRaises(subprocess.CalledProcessError):
                run.train()
        make.assert_called_once()
        analyse.assert_not_called()
        self.assertFalse((self.root / "improvement_log.md").exists())

    def test_missed_word_and_visibility(self):
        trial = [dict(persona=p, words_solved=4 if p == "sports_fan" else 6,
                      attempts=[dict(word="1D", guess="")] if p == "sports_fan" else [])
                 for p in LIMIT]
        args = self.book, self.sample["words"], self.locations, trial
        updated, score, summary = run.analyse(*args)
        self.assertEqual(score, 1)
        self.assertIn("TRAILER (body_only)", summary)
        self.assertEqual(updated["topic_quota"]["sports"], 3)
        self.assertEqual(sum(updated["topic_quota"].values()), 8)
        self.assertEqual(self.book["topic_quota"]["sports"], 2)
        trial[1]["words_solved"] = 4
        self.assertEqual(run.analyse(*args)[0]["headline_share"], 0.75)
        self.locations["1D"] = "headline"
        self.assertEqual(run.analyse(*args)[0]["clue_directness"], 4)
        trial[0]["words_solved"] = trial[1]["words_solved"] = 5
        self.assertEqual(run.analyse(*args)[1], 0)
        trial[2]["words_solved"] = 7
        updated, score, summary = run.analyse(*args)
        self.assertEqual(updated["topic_quota"]["current_affairs"], 2)
        self.assertEqual(updated["topic_quota"]["sports"], 3)

    def test_resume_mid_play(self):
        answers = [dict(word=w["id"], guess=w["answer"]) for w in self.sample["words"]] * 15
        with patch.object(run.creator, "create_puzzle", side_effect=self.draft) as make, \
             patch.object(run.llm, "_request", side_effect=answers[:27] + [TimeoutError()] + answers[27:]) as send:
            with self.assertRaises(TimeoutError):
                run.train()
            run.train()
        self.assertEqual(send.call_count, 121)
        self.assertEqual(make.call_count, 5)
        self.assertEqual((self.root / "improvement_log.md").read_text().count("## Round"), 5)

    def test_checkpoint_rejects_a_changed_prompt(self):
        with patch.object(run.llm, "_request", return_value={}) as send:
            with run.llm.checkpoints(self.root):
                run.llm.ask_json("m", "original", {})
            with run.llm.checkpoints(self.root), self.assertRaisesRegex(ValueError, "changed"):
                run.llm.ask_json("m", "different", {})
            send.assert_called_once()

    def test_backfill_dates(self):
        for n in (27, 28, 29):
            (run.news.CACHE / f"2026-12-{n}.json").unlink()
        self.assertEqual(run.training_days(), [f"2026-12-{n}" for n in range(27, 32)])

    def test_grid_retries_are_bounded(self):
        with patch.object(run.creator, "create_puzzle", side_effect=run.GridError("no fit")) as make:
            with self.assertRaises(run.GridError):
                run.create_round("2026-12-30", self.book)
            self.assertEqual(make.call_count, 3)

    def test_candidate_pool_survives_only_same_round(self):
        def generate(day, *, book, pool):
            if not pool:
                pool.append(day)
                raise run.GridError("need more answers")
            self.assertEqual(pool, [day])
            return self.draft(day, book=book, pool=pool)

        with patch.object(run.creator, "create_puzzle", side_effect=generate) as make:
            for day in run.training_days()[:2]:
                run.create_round(day, self.book)
            self.assertEqual(make.call_count, 4)
