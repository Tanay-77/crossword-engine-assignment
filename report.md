# Learning to set a news crossword

The total penalty fell from 5 to 3. Both versions hit the target 6 times in 9 plays.

Scores are in sports, entertainment and current affairs order. Each point outside 5-6 costs one penalty point.

| News date | Initial scores | Final scores | Initial cost | Final cost |
| --- | --- | --- | --- | --- |
| 25 Dec 2026 | 6 / 6 / 6 | 6 / 5 / 6 | 0 | 0 |
| 26 Dec 2026 | 5 / 4 / 2 | 7 / 5 / 5 | 4 | 1 |
| 01 Jan 2027 | 7 / 6 / 6 | 6 / 7 / 7 | 1 | 2 |
| Total | 6 in range | 6 in range | 5 | 3 |

## Where the gain came from

On December 26, the current affairs reader rose from 2 to 5 and entertainment from 4 to 5. Sports overshot at 7. December 25 tied, and January 1 got worse as two readers scored 7. With one puzzle per version per day, the evidence for improvement rests on a single date.

## How the creator adapted

The analyser saw the puzzle, headline or body labels and play history. When only one reader missed the target, it shifted a topic slot. When several scored too high, it could make clues less direct. Across five training days, penalties were 2, 1, 1, 0 and 1. Directness fell from 3 to 1 out of 5. The sports, entertainment and current affairs split changed from 2/3/3 to 2/1/5. Both settings stayed fixed during evaluation.

## Design choices and trade-offs

Gemini 3.1 Flash-Lite handled candidate generation, clue review and guessing through one logged interface. I used Python backtracking for the grid so crossings and connectivity could be checked exactly. I chose one play per reader after earlier repeats gave identical counts. That saved quota but left run-to-run variation unmeasured.

## What the reader simulation misses

Each reader sees every headline and full articles in one topic. It gets one guess per clue and instant confirmation of correct letters. People can revisit a guess, misremember a headline or leave an error in the grid. The same model writes and solves clues, so shared phrasing may make a puzzle easier for it.

## Would a person enjoy it?

The 65-foot monument clue for OBELISK gives a concrete detail to recall. The clue for VOICE, "Public expression platforms must prioritize and acknowledge", is hard to parse even with crossings. Both passed automated review. A human playtest would help separate satisfying difficulty from unclear wording.
