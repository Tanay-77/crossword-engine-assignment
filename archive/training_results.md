# Crossword training results

**Result:** The penalty fell from 9 to 3, with intermediate scores of 12, 3 and 6. No round reached zero. The creator adapted, but these five puzzles do not establish consistent improvement.

Run `20270101-144316-307303` - December 27-31, 2026

The creator made one eight-word puzzle per day. Each puzzle was played three times by all three personas. The first play is in puzzle.json. Each cell below lists correct answers out of eight, in play order.

| Round | News date | Sports | Entertainment | Current affairs | In range | Penalty  | Setting for next puzzle |
|---|---|---|---|---|---|---|---|
| 1 | 2026-12-27 | 7 / 7 / 7 | 7 / 7 / 7 | 7 / 7 / 7 | 0/9 | 9 | headline_share 0.625 to 0.5 |
| 2 | 2026-12-28 | 8 / 8 / 8 | 7 / 7 / 7 | 7 / 7 / 7 | 0/9 | 12 | clue_directness 3 to 2 |
| 3 | 2026-12-29 | 5 / 5 / 5 | 5 / 5 / 5 | 7 / 7 / 7 | 6/9 | 3 | headline_share 0.5 to 0.375 |
| 4 | 2026-12-30 | 6 / 6 / 6 | 7 / 7 / 7 | 7 / 7 / 7 | 3/9 | 6 | headline_share 0.375 to 0.25 |
| 5 | 2026-12-31 | 5 / 5 / 5 | 5 / 5 / 5 | 7 / 7 / 7 | 6/9 | 3 | headline_share 0.25 to 0.125 |

## What the scores mean

Each persona aims for 5 or 6 correct. The penalty sums max(0, 5 - solved, solved - 6) across all nine results per round. Zero is perfect. The last setting change has not been tested.

- 15 of 45 results were in range. The other 30 were above target. No persona scored below 5.
- The three repeats gave identical solve counts for every persona on each puzzle. Only five distinct puzzles were tested. The current-affairs persona scored 7 on every play.
- In round 5, sports and entertainment both missed GUEST, CODE and BOAT. Current affairs missed only GUEST. Making puzzles harder for everyone may push the first two below target.
- Different news, answers and clues each day make it hard to isolate the effect of playbook changes. A stronger test would compare initial and learned settings on the same held-out dates.

## Run integrity

The live Gemini run completed 360 guesses. All 15 files passed check_puzzle.py. All four transitions used the preceding round's saved next playbook. The analyser used deterministic rules on attempts and answer visibility. Gemini responses were logged after each call and temporary quota errors were retried.

Two preliminary attempts failed during grid creation before any persona played. Candidate reuse and grid search were fixed before the scored run. No manual playbook edits were made between rounds.

Each puzzle had eight distinct article URLs. However, the December 30 cache used feed dates and December 31 used IST. Both contain the [same article](https://indianexpress.com/article/political-pulse/up-assembly-polls-nishad-party-seat-demand-nda-11027477/) for BOAT. The checker compares stored dates and does not verify original timestamps. The two dates also share the answer ACTOR. Treat these as five cache dates with some overlap.

Fixed player model `gemini-3.1-flash-lite`, temperature 0.0. All 15 player records share these SHA-256 hashes.

- Player code `e08cb4e5141fabbe6acf387833d024cae87acfcb162abcd0a47eb8881ee748fd`
- Prompt `563d948e98b6e1d9b2b9925785b283fae9a29898f7b2ddcebc05a61748347cae`

## Word-level evidence

Misses count only attempts, including empty guesses. Each column entry ranges from 0 to 3.

### Round 1 - 2026-12-27

61 cached articles. Playbook used headline share 62.5%, clue directness 3/5 and familiarity 4/5.

| ID | Answer | Clue | Appears in | Misses by persona (sports, entertainment, current affairs) |
|---|---|---|---|---|
| 1A | TROPHY | Reality TV ___: Dhanush Manjunath's prize for winning Bigg Boss Kannada Season 13. | headline | 0, 0, 0 |
| 2D | RALLY | Political ___: Public event in Hapur where PM Modi addressed supporters. | headline | 0, 0, 0 |
| 3A | LIST | Election ___: Document released by the Congress party naming its first 11 Goa candidates. | headline | 0, 0, 0 |
| 4D | STARS | Sporting ___: Famous cricket figures like Sunil Gavaskar and Ravi Shastri. | body_only | 3, 3, 3 |
| 5A | AXE | Give the ___: Symbolic act of removing a politician like Navjot Singh Sidhu from a party candidate list. | headline | 0, 0, 0 |
| 6D | EPIC | Ancient ___: Grand literary story like Ramayana. | body_only | 0, 0, 0 |
| 7A | FANS | Overzealous ___: People who mobbed Virat Kohli's car in Mysuru. | body_only | 0, 0, 0 |
| 8A | CAKE | Birthday ___: Baked item cut by Salman Khan at his 61st celebration. | headline | 0, 0, 0 |

### Round 2 - 2026-12-28

77 cached articles. Playbook used headline share 50.0%, clue directness 3/5 and familiarity 4/5.

| ID | Answer | Clue | Appears in | Misses by persona (sports, entertainment, current affairs) |
|---|---|---|---|---|
| 1D | DRAMA | Theatrical ___: Pakistani show Dar-e-Nijaat reaching global milestones. | body_only | 0, 3, 0 |
| 2A | HORROR | Genre of the re-released film Devadoothan, which earned a cult following. | body_only | 0, 0, 3 |
| 2D | HACK | Digital ___: Type of security breach affecting over 50 Chinese payment firms. | headline | 0, 0, 0 |
| 3A | SARA | ___ Ali Khan: Actor who recently shared a glimpse of her first home. | headline | 0, 0, 0 |
| 4A | CROP | Agricultural ___: Harvest yields potentially impacted by lower rainfall. | body_only | 0, 0, 0 |
| 5D | PRANAV | ___ V: Chess player who became the World Rapid Champion in Istanbul. | headline | 0, 0, 0 |
| 6D | BAT | Sports ___: Equipment raised by Nikin Jose after his tournament centuries. | body_only | 0, 0, 0 |
| 7A | ALLIANCE | Political ___: Cooperative voting pact currently negotiated between Congress and the Samajwadi Party. | headline | 0, 0, 0 |

### Round 3 - 2026-12-29

82 cached articles. Playbook used headline share 50.0%, clue directness 2/5 and familiarity 4/5.

| ID | Answer | Clue | Appears in | Misses by persona (sports, entertainment, current affairs) |
|---|---|---|---|---|
| 1A | RAPID | Chess format won by Pranav Venkatesh after defeating Praggnanandhaa | headline | 0, 0, 0 |
| 2D | PLACEBO | Term used by Bihar Congress to describe RJD outreach to Muslims | body_only | 3, 3, 0 |
| 3D | STANCE | ___ stability, a key factor in Yash Rathod's refined white-ball batting | headline | 0, 3, 3 |
| 4A | ADJACENT | Type of ___ seats on flights that the government advises families to book together | body_only | 3, 3, 0 |
| 5D | BURQA | Garment worn by the woman depicted in the controversial blast scene in King | headline | 0, 0, 0 |
| 6A | EGO | Trait of men mocked by comedians at a recent roundtable | body_only | 0, 0, 0 |
| 7A | PROMO | New ___ released by Shah Rukh Khan following the removal of a scene from King | headline | 3, 0, 0 |
| 8A | MAYOR | Municipal ___ or presidential post won by the BJP in Chhattisgarh civic polls | body_only | 0, 0, 0 |

### Round 4 - 2026-12-30

77 cached articles. Playbook used headline share 37.5%, clue directness 2/5 and familiarity 4/5.

| ID | Answer | Clue | Appears in | Misses by persona (sports, entertainment, current affairs) |
|---|---|---|---|---|
| 1D | BOAT | Metaphorical ___ used by Akhilesh Yadav to warn the Nishad community about their political alliance. | body_only | 3, 3, 0 |
| 2A | NORA | First name of the actress who received a Koffee Award nomination alongside Ibrahim Ali Khan. | body_only | 3, 0, 3 |
| 3D | ACTOR | Professional ___ like Krishna Mukherjee who recently announced the end of her three-year marriage. | body_only | 0, 0, 0 |
| 4D | MUSIC | Form of entertainment Arijit Singh delivered to fans after reaching a Goa festival via a scooty. | body_only | 0, 0, 0 |
| 5A | STATUS | Legal ___ or classification, such as the Scheduled Tribe designation sought for the Kadu Golla group. | body_only | 0, 0, 0 |
| 5D | SILVER | Medal colour for the runner-up position won by Bodhana Sivanandan at the World Blitz Championship. | headline | 0, 0, 0 |
| 6D | COACH | Sports ___ like Gautam Gambhir who makes tactical team selection decisions for the Indian cricket squad. | headline | 0, 0, 0 |
| 7A | POLLS | Scheduled assembly ___ where the Samajwadi Party and Congress are currently negotiating seat-sharing. | headline | 0, 0, 0 |

### Round 5 - 2026-12-31

62 cached articles. Playbook used headline share 25.0%, clue directness 2/5 and familiarity 4/5.

| ID | Answer | Clue | Appears in | Misses by persona (sports, entertainment, current affairs) |
|---|---|---|---|---|
| 1A | RING | Symbolic ___ worn by actor Paras Kalnawat to announce his engagement | body_only | 0, 0, 0 |
| 2D | GUEST | ___ who Malaika Arora described as the most consistent presence on Karan Johar's talk show | headline | 3, 3, 3 |
| 3A | CODE | Proprietary ___ stolen from a Google cloud testing environment housing AI models | body_only | 3, 3, 0 |
| 4D | RISK | Emerging ___ category flagged by the RBI regarding AI and cloud reliance in banking | body_only | 0, 0, 0 |
| 5A | SPIN | Bowling ___ mastered by Steve Smith, lauded by his national coach | headline | 0, 0, 0 |
| 6A | BOAT | ___ metaphor used by Akhilesh Yadav to describe political shifting in regional assembly elections | body_only | 3, 3, 0 |
| 7D | ACTOR | Professional ___ who frequently appears on talk show couches for celebrity interviews | body_only | 0, 0, 0 |
| 8A | GOLF | Recreational ___ taken up by former New Zealand cricket captain Kane Williamson after retirement | body_only | 0, 0, 0 |
