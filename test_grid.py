import json
import unittest
from collections import Counter
from pathlib import Path

from check_puzzle import LIMIT, check
from grid import GridError, build_grid

TOPIC_WORDS = {
    "sports": "WICKET MEDAL TENNIS GOAL BAT RUN RACE TEAM CUP",
    "entertainment": "TRAILER ALBUM ACTOR SINGER FILM SHOW STAR BAND SONG",
    "current_affairs": "MERGER BUDGET VOTE TAX TRADE BANK CHIP SENATE DEAL",
    "other": "STORM SUN RAIN",
}
CANDIDATES = [{"answer": word, "topic": topic}
              for topic, words in TOPIC_WORDS.items() for word in words.split()]
QUOTA = {"sports": 2, "entertainment": 3, "current_affairs": 2, "other": 1}


def check_layout(layout):
    # Supply only the non-grid fields needed by the full puzzle checker.
    date = "2026-12-30"
    source = {"title": "Fixture", "url": "https://example.com", "published_date": date}
    words = [dict(w, clue="?", source=source) for w in layout["words"]]
    plays = [dict(persona=p, attempts=[], gave_up=False, words_solved=0) for p in LIMIT]
    return check(dict(layout, puzzle_id="test", news_date=date, words=words, plays=plays))


class GridTests(unittest.TestCase):
    def test_rebuild_sample_with_original_metadata(self):
        sample = json.loads(Path(__file__).with_name("sample_puzzle.json").read_text(encoding="utf-8"))
        candidates = [{k: w[k] for k in ("answer", "topic", "clue", "source")}
                      for w in sample["words"]]
        quota = Counter(w["topic"] for w in candidates)
        sample.update(build_grid(candidates, quota, seed=2))
        # The recorded attempts refer to the original layout's IDs.
        for play in sample["plays"]:
            play.update(attempts=[], words_solved=0, gave_up=False)
        self.assertEqual(check(sample), [])

    def test_checker_and_quota(self):
        for seed in range(5):
            with self.subTest(seed=seed):
                result = build_grid(CANDIDATES, QUOTA, seed=seed)
                self.assertEqual(check_layout(result), [])
                self.assertEqual(Counter(w["topic"] for w in result["words"]), QUOTA)
                for w in result["words"]:
                    self.assertIn(dict(answer=w["answer"], topic=w["topic"]), CANDIDATES)

    def test_repeatable(self):
        self.assertEqual(build_grid(CANDIDATES, QUOTA, seed=42),
                         build_grid(CANDIDATES, QUOTA, seed=42))

    def test_disconnected(self):
        candidates = [dict(answer=c*3, topic="other") for c in "ABCDEFGH"]
        with self.assertRaisesRegex(GridError, "No connected"):
            build_grid(candidates, {"other": 8})

    def test_duplicate_shortage(self):
        with self.assertRaisesRegex(GridError, "insufficient"):
            build_grid(CANDIDATES * 3, {"other": 8})

    def test_invalid_input(self):
        with self.assertRaises(ValueError):
            build_grid(CANDIDATES, {"sports": 7})
        for answer in ("AB", "ABCDEFGHIJ", "A B", "aBC", "ABC1"):
            with self.assertRaises(ValueError):
                build_grid(CANDIDATES + [dict(answer=answer, topic="sports")], QUOTA)

    def test_timeout(self):
        with self.assertRaisesRegex(GridError, "timed out"):
            build_grid(CANDIDATES, QUOTA, time_limit=0)
