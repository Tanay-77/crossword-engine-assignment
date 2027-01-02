"""Compare two fixed playbooks without training. Resume by rerunning this file."""

import hashlib
import subprocess
import sys
import time

import llm
import player
import run

ROOT = run.ROOT
FROZEN = ROOT / "frozen" / "20270101-183952-401983"
DAYS = ("2026-12-25", "2026-12-26", "2027-01-01")
OUT = ROOT / "data" / "evaluation" / FROZEN.name


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify():
    manifest = run.read(FROZEN / "manifest.json")
    expected = {**manifest["training_data"], **manifest["files"],
                "playbook.json": manifest["initial_playbook_sha256"]}
    for base, files in [(ROOT, expected), (FROZEN, manifest["files"])]:
        for name, value in files.items():
            if digest(base / name) != value:
                raise ValueError(f"Changed file: {base / name}")
    if set(DAYS).intersection(manifest["training_days"]):
        raise ValueError("Held-out date overlaps training")
    hashes = {d: digest(ROOT / "data/news" / f"{d}.json") for d in DAYS}
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "inputs.json"
    if path.exists() and run.read(path) != hashes:
        raise ValueError("Evaluation news changed")
    run.save(path, hashes)


def evaluate(day, label, book, folder):
    folder.mkdir(parents=True, exist_ok=True)
    draft = folder / "draft.json"
    path = folder / "puzzle.json"
    if not draft.exists():
        with llm.checkpoints(folder / "creator-calls"):
            puzzle, locations = run.create_round(day, book)
        puzzle["puzzle_id"] = label
        run.save(folder / "locations.json", locations)
        run.save(draft, puzzle)
    if not path.exists():
        articles = run.read(ROOT / "data/news" / f"{day}.json")
        with llm.checkpoints(folder / "player-calls"):
            run.save(path, player.play(run.read(draft), articles))
    subprocess.run([sys.executable, str(run.CHECKER), str(path)], check=True)
    scores = {p["persona"]: p["words_solved"] for p in run.read(path)["plays"]}
    penalty = sum(max(0, 5 - n, n - 6) for n in scores.values())
    return dict(day=day, puzzle=label, scores=scores, penalty=penalty)


def main():
    verify()
    results = []
    for version, base in [("initial", ROOT), ("final", FROZEN)]:
        book = run.read(base / "playbook.json")
        for i, day in enumerate(DAYS, 1):
            label = f"{version}-{i}"
            print(label, day, flush=True)
            while True:
                try:
                    result = evaluate(day, label, book, OUT / label)
                    break
                except RuntimeError as error:
                    if not str(error).startswith(("Gemini HTTP 500", "Gemini HTTP 502",
                                                  "Gemini HTTP 503", "Gemini HTTP 504")):
                        raise
                    print(error, "Resuming in 60 seconds.", flush=True)
                    time.sleep(60)
            print(result, flush=True)
            results.append(result)
    verify()
    run.save(OUT / "results.json", results)


if __name__ == "__main__":
    main()
