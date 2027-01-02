import subprocess
import shutil
from uuid import uuid4
import unittest
from unittest.mock import patch

import evaluate
import run


class EvaluationTests(unittest.TestCase):
    def test_resume_and_score(self):
        day = "2027-01-01"
        root = run.ROOT / ("test-eval-" + uuid4().hex)
        self.addCleanup(shutil.rmtree, root)
        folder = root / "final-3"
        (root / "data/news").mkdir(parents=True)
        run.save(root / f"data/news/{day}.json", [])
        plays = [dict(persona=p, words_solved=n) for p, n in
                 zip(("sports_fan", "entertainment_fan", "current_affairs_fan"), (4, 6, 8))]
        with patch.object(evaluate, "ROOT", root), \
             patch.object(run, "create_round", return_value=({}, {})) as create, \
             patch.object(evaluate.player, "play", return_value={"plays": plays}) as play, \
             patch.object(subprocess, "run") as checker:
            for _ in range(2):
                result = evaluate.evaluate(day, "final-3", {}, folder)
                self.assertEqual(result["penalty"], 3)
            create.assert_called_once()
            play.assert_called_once_with({"puzzle_id": "final-3"}, [])
            self.assertEqual(checker.call_count, 2)
            checker.side_effect = subprocess.CalledProcessError(1, "checker")
            with self.assertRaises(subprocess.CalledProcessError):
                evaluate.evaluate(day, "final-3", {}, folder)
    def test_two_fixed_books_and_retry(self):
        calls = []

        def attempt(day, label, book, folder):
            calls.append((day, label, book))
            if len(calls) == 1:
                raise RuntimeError("Gemini HTTP 503")
            return label

        with patch.object(evaluate, "verify"), patch.object(evaluate, "evaluate", attempt), \
             patch.object(run, "read", side_effect=["initial", "final"]), \
             patch.object(run, "save") as save, patch.object(evaluate.time, "sleep"), \
             patch("builtins.print"):
            evaluate.main()
        self.assertEqual(calls[0], calls[1])
        self.assertEqual(calls[1:], [(d, f"{b}-{i}", b) for b in ("initial", "final")
                                     for i, d in enumerate(evaluate.DAYS, 1)])
        self.assertEqual(len(save.call_args.args[1]), 6)
