"""Seeded, connected crossword construction using only the standard library."""

import math
import random
import re
import time
from collections import Counter

from check_puzzle import SIZE, TOPICS, WORDS


class GridError(Exception):
    """No grid was found within the supplied constraints or time limit."""


def _placements(board, answer):
    if not board:
        # Translation and transposition let us fix the first word at the origin.
        yield 0, 0, 0, 1
        return

    tried = set()
    for (y, x), letter in board.items():
        for i, char in enumerate(answer):
            if char != letter:
                continue
            for dr, dc in ((0, 1), (1, 0)):
                start = y - i * dr, x - i * dc, dr, dc
                if start not in tried:
                    tried.add(start)
                    yield start


def _place(board, answer, r, c, dr, dc):
    if (r - dr, c - dc) in board or (r + len(answer)*dr, c + len(answer)*dc) in board:
        return None
    new = board.copy()
    for char in answer:
        if (r, c) in board:
            # Only a perpendicular word may already occupy this cell.
            if board[r, c] != char or (r-dr, c-dc) in board or (r+dr, c+dc) in board:
                return None
        elif (r-dc, c-dr) in board or (r+dc, c+dr) in board:
            return None  # A new letter would create an unlisted side run.
        new[r, c] = char
        r, c = r + dr, c + dc

    rows, cols = zip(*new)
    if max(rows) - min(rows) < SIZE and max(cols) - min(cols) < SIZE:
        return new
    return None


def _format(board, placed):
    rows, cols = zip(*board)
    top, left = min(rows), min(cols)
    grid = ["".join(board.get((top+r, left+c), "#") for c in range(SIZE))
            for r in range(SIZE)]
    numbers = {}
    words = []
    for (r, c, dr, dc), candidate in sorted(placed, key=lambda item: item[0]):
        n = numbers.setdefault((r, c), len(numbers) + 1)
        direction = "down" if dr else "across"
        words.append(dict(candidate, id=f"{n}{direction[0].upper()}", direction=direction,
                          row=r-top+1, col=c-left+1))
    return {"grid": grid, "words": words}


def build_grid(candidates, quota, *, seed=0, time_limit=5.0, headline_count=None,
               can_add=None):
    """Return the grid and words fields, preserving candidate metadata.

    Candidates are dicts with answer and topic. Quotas are exact, omitted
    topics count as zero. Invalid inputs raise ValueError. An impossible
    layout or expired time limit (seconds) raises GridError. If headline_count
    is set, candidates must include a boolean in_headline. Optional
    can_add(candidate, selected) checks additional constraints during search.
    """
    if not math.isfinite(time_limit) or time_limit < 0:
        raise ValueError("time_limit must be finite and nonnegative")
    deadline = time.monotonic() + time_limit
    if (set(quota) - TOPICS or any(type(n) is not int or n < 0 for n in quota.values())
            or sum(quota.values()) != WORDS):
        raise ValueError(f"Expected nonnegative topic counts totaling {WORDS}")

    pool = {}
    for candidate in candidates:
        answer, topic = candidate["answer"], candidate["topic"]
        if topic not in TOPICS or not re.fullmatch(r"[A-Z]{3,9}", answer):
            raise ValueError(f"Invalid candidate: {answer!r} ({topic})")
        if quota.get(topic):
            pool.setdefault((answer, topic), candidate)
    available = Counter(topic for answer, topic in pool)
    if len({answer for answer, topic in pool}) < WORDS or Counter(quota) - available:
        raise GridError("Too few distinct answers or insufficient candidates for quota")

    slots = None
    if headline_count is not None:
        if type(headline_count) is not int or not 0 <= headline_count <= WORDS:
            raise ValueError("Invalid headline count")
        slots = {True: headline_count, False: WORDS - headline_count}
        if any(type(c.get("in_headline")) is not bool for c in pool.values()):
            raise ValueError("Missing boolean in_headline")
        if Counter(slots) - Counter(c["in_headline"] for c in pool.values()):
            raise GridError("Too few headline or body-only candidates")

    rng = random.Random(seed)
    remaining = Counter(quota)
    used = set()

    def search(board, placed):
        if time.monotonic() >= deadline:
            raise GridError(f"Grid search timed out after {time_limit}s")
        if len(placed) == WORDS:
            return _format(board, placed)

        selected = [c for _, c in placed]
        choices = [(a, t) for (a, t), c in pool.items() if a not in used and remaining[t]
                   and (slots is None or slots[c["in_headline"]])
                   and (can_add is None or can_add(c, selected))]
        if slots is not None:
            # A surplus in one topic cannot fill another topic's quota.
            available = Counter((t, pool[a, t]["in_headline"]) for a, t in choices)
            for kind, needed in slots.items():
                if sum(min(n, available[t, kind]) for t, n in remaining.items()) < needed:
                    return None
        rng.shuffle(choices)
        if len(placed) >= 4:
            choices.sort(key=lambda pair: len(pair[0]))
        if slots is not None:
            choices.sort(key=lambda pair: available[pair[1], pool[pair]["in_headline"]])
        for answer, topic in choices:
            for start in _placements(board, answer):
                if time.monotonic() >= deadline:
                    raise GridError(f"Grid search timed out after {time_limit}s")
                new = _place(board, answer, *start)
                if new is None:
                    continue
                used.add(answer)
                remaining[topic] -= 1
                candidate = pool[answer, topic]
                if slots is not None:
                    slots[candidate["in_headline"]] -= 1
                result = search(new, placed + [(start, candidate)])
                if result:
                    return result
                if slots is not None:
                    slots[candidate["in_headline"]] += 1
                remaining[topic] += 1
                used.remove(answer)

    result = search({}, [])
    if not result:
        raise GridError("No connected grid found for this quota")
    return result
