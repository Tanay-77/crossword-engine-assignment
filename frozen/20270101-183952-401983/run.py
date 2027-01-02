"""Run five independent news days with one play per persona."""

import argparse
import json
import subprocess
import sys
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# The Windows launcher may point to Python outside the project's environment.
if __name__ == "__main__" and sys.prefix == sys.base_prefix:
    venv = ROOT / ".venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    if venv.exists():
        sys.exit(subprocess.call([str(venv), __file__, *sys.argv[1:]]))

import creator
import llm
import news
import player
from check_puzzle import WORDS
from grid import GridError

CHECKER = ROOT / "check_puzzle.py"


def training_days():
    cached = sorted(date.fromisoformat(p.stem) for p in news.CACHE.glob("????-??-??.json"))
    days = cached[-5:]
    previous = days[0] if days else datetime.now(timezone(timedelta(hours=5, minutes=30))).date()
    while len(days) < 5:
        previous -= timedelta(days=1)
        days.insert(0, previous)
    return [d.isoformat() for d in days]


def quota_change(quota, scores):
    outside = [who for who, n in scores.items() if not 5 <= n <= 6]
    if len(outside) != 1:
        return None
    who = outside[0]
    topic = who.removesuffix("_fan")
    others = [p for p in scores if p != who]
    if scores[who] < 5:
        donors = [p for p in others if quota.get(p.removesuffix("_fan"), 0)]
        if not donors:
            return None
        donor = max(donors, key=lambda p: (scores[p], quota[p.removesuffix("_fan")]))
        source, target = donor.removesuffix("_fan"), topic
    else:
        recipient = min(others, key=lambda p: (scores[p], quota.get(p.removesuffix("_fan"), 0)))
        source, target = topic, recipient.removesuffix("_fan")
    if not quota.get(source):
        return None
    updated = quota.copy()
    updated[source] -= 1
    updated[target] = updated.get(target, 0) + 1
    reason = (f"Only {who} was outside the target with {scores[who]} solved. "
              f"Shift one entry from {source} to {target} to change access to full articles.")
    return updated, reason


def analyse(book, words, locations, plays):
    """Use only the creator's settings, entries and observed plays."""
    scores = {p["persona"]: p["words_solved"] for p in plays}
    shortfall = sum(max(0, 5 - n) for n in scores.values())
    excess = sum(max(0, n - 6) for n in scores.values())
    entries = {w["id"]: w for w in words}
    hidden = visible = 0
    lines = []
    for play in plays:
        who = play["persona"]
        missed = []
        for attempt in play["attempts"]:
            key = attempt["word"]
            entry = entries[key]
            if attempt["guess"] == entry["answer"]:
                continue
            missed.append(f"{key} {entry['answer']} ({locations[key]})")
            if locations[key] == "body_only" and who != entry["topic"] + "_fan":
                hidden += 1
            else:
                visible += 1
        lines.append(f"- {who} solved {scores[who]} of 8. Misses were "
                     + (", ".join(missed) or "none") + ".")

    shift = quota_change(book["topic_quota"], scores)
    if shift:
        value, reason = shift
        key = "topic_quota"
    else:
        key, value, reason = adjust_difficulty(book, scores, shortfall, excess, hidden, visible)
    lines.append(f"- Changed `{key}` from `{book[key]}` to `{value}`. {reason}")
    return {**book, key: value}, shortfall + excess, "\n".join(lines)


def adjust_difficulty(book, scores, shortfall, excess, hidden, visible):
    # A tie favours the lower-scoring personas. Within range, aim for 5.5.
    easier = shortfall >= excess
    if not shortfall and not excess:
        total = sum(scores.values())
        easier = total < 5.5 * len(scores)
    direction = 1 if easier else -1
    headline = "headline_share"
    direct = "clue_directness"
    order = [headline, direct] if hidden > visible else [direct, headline]
    order.append("answer_familiarity")
    for key in order:
        if key == headline:
            count = int(book[key] * WORDS + 0.5) + direction
            if 0 <= count <= WORDS:
                value = count / WORDS
                break
        elif 1 <= book[key] + direction <= 5:
            value = book[key] + direction
            break
    else:
        # At the difficulty boundary, try a different layout with the same constraints.
        key, value = "seed", book["seed"] + 1

    reason = (f"{shortfall} points below target and {excess} above. "
              f"{hidden} misses were on body-only answers outside the reader's topic, "
              f"{visible} on answers available in their reading. ")
    if not shortfall and not excess:
        reason += "All scores were in range. Test a small adjustment toward the midpoint. "
    if key == "seed":
        reason += "Difficulty settings are at their limits. Try different crossings."
    elif key == headline:
        reason += "Expose one more answer in headlines." if easier else "Require one more body-only answer."
    elif key == direct:
        reason += "Make clues more explicit." if easier else "Make clues less explicit."
    else:
        reason += "Prefer more familiar answers." if easier else "Prefer less familiar answers."

    return key, value, reason


def save(path, value):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding="utf-8")
    temp.replace(path)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def create_round(day, book):
    pool = []
    for attempt in range(3):
        try:
            return creator.create_puzzle(day, book=book, pool=pool)
        except GridError as error:
            if attempt == 2:
                raise
            print(f"{error}. Requesting fresh candidates for {day}.", flush=True)


def train():
    parent = ROOT / "data" / "training"
    pending = [p.parent for p in parent.glob("*/run.json") if not (p.parent / "complete.json").exists()]
    if pending:
        run = max(pending)
        config = read(run / "run.json")
    else:
        run = parent / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        run.mkdir(parents=True)
        config = dict(days=training_days(), book=creator.read_playbook())
        save(run / "run.json", config)
    print(f"Training output: {run}", flush=True)
    book = config["book"]
    for number, day in enumerate(config["days"], 1):
        folder = run / f"round-{number}-{day}"
        folder.mkdir(exist_ok=True)
        if (folder / "next_playbook.json").exists():
            book = read(folder / "next_playbook.json")
            continue
        print(f"Round {number}/5 on {day}", flush=True)
        articles = news.fetch_news(day)
        available = Counter(a["topic"] for a in articles if a["published_date"] == day)
        if Counter(book["topic_quota"]) - available:
            raise ValueError(f"Insufficient articles on {day} for the topic quota")
        save(folder / "playbook.json", book)
        draft = folder / "draft.json"
        path = folder / "puzzle.json"
        if not draft.exists():
            with llm.checkpoints(folder / "creator-calls"):
                puzzle, locations = create_round(day, book)
            save(folder / "locations.json", locations)
            save(draft, puzzle)
        if not path.exists():
            with llm.checkpoints(folder / "player-calls"):
                save(path, player.play(read(draft), articles))
        subprocess.run([sys.executable, str(CHECKER), str(path)], check=True)
        result = read(path)
        book, score, summary = analyse(book, result["words"], read(folder / "locations.json"),
                                       result["plays"])
        log = ROOT / "improvement_log.md"
        heading = f"## Round {number} on {day} (run {run.name})"
        if not log.exists() or heading not in log.read_text(encoding="utf-8"):
            with log.open("a", encoding="utf-8") as out:
                out.write(f"\n{heading}\n\nScore **{score}** across three results. Zero is perfect.\n\n{summary}\n")
        save(folder / "next_playbook.json", book)
        print(f"Score {score}\n{summary}", flush=True)
    save(run / "complete.json", book)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["train"])
    parser.parse_args()
    try:
        train()
    except (ValueError, KeyError, OSError, RuntimeError, GridError, subprocess.CalledProcessError) as error:
        parser.error(str(error))
