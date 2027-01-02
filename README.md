# News crossword engine

A creator builds a 9x9 crossword with eight connected answers from one day's news. Three fixed readers try to solve it. After each round, the creator uses their misses to adjust the next puzzle. The goal is 5 or 6 correct answers per reader.

## Results

Across three unseen dates, the penalty fell from **5 to 3**. Both versions hit the target in **6 of 9 plays**. Each answer above or below the target range costs one point.

| News date | Initial penalty | Final penalty |
| --- | ---: | ---: |
| Dec 25, 2026 | 0 | 0 |
| Dec 26, 2026 | 4 | 1 |
| Jan 1, 2027 | 1 | 2 |

[Final puzzles](submission/) | [One-page report](submission/report.pdf) | [Training log](submission/improvement_log.md) | [All scores](docs/evaluation_results.json) | [Report text](docs/report.md)

## Check the puzzles

Use Python 3.11+ in PowerShell from the project folder. This check works offline without an API key.

```powershell
python check_puzzle.py submission/final-1.json submission/final-2.json submission/final-3.json
```

## Set up and test

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover
```

## Train for five rounds

Create a local `.env` from `.env.example` and set `GEMINI_API_KEY`. Training uses Gemini and may incur charges.

```powershell
python run.py train
```

With an empty cache, training requests the previous five days of news in IST. RSS history can be limited. To cache a specific date first, replace `YYYY-MM-DD` in `.\.venv\Scripts\python.exe news.py YYYY-MM-DD`. Training uses the five latest cached dates when available. Keep evaluation dates out of the training cache.

Rerun the training command to resume an interrupted run. Progress is saved in `data/training/`. The submitted puzzles stay unchanged.

The [frozen playbook](frozen/20270101-183952-401983/playbook.json) and [earlier experiments](archive/) are included. Replaying the historical comparison with `evaluate.py` requires the original article caches, which stay local.
