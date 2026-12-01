# Referral intake

For Valerie Health's Agent Operations posting (https://jobs.ashbyhq.com/valeriehealth/f393fcb0-8955-4cf8-893a-ccd3e84921ec), which asks for someone who can "Use data and operational feedback to diagnose issues, prioritize improvements, and deliver measurable results." This tries that on one made-up practice's referral intake.

An agent reads 30 made-up referrals for a made-up cardiology practice, fills 12 fields from each and rates how sure it is of each field, from 0 to 100. A field rated under a bar goes to a person; the bar is a cut-off on the agent's own rating, not a measure of how often it's right. The bar is set by a written rule on 12 warm-up referrals, the answer key is checked by another company's model before the agent reads those referrals, and one change to the agent's instructions is tested on referrals made after the change was locked.

**The page:** https://duckky153.github.io/referral-desk/

![The desk](screenshots/page.png)

A first run was discarded before publishing: two drawing faults made the answer key disagree with its pages, and one of those set its bar. Its numbers and what changed are in `CHANGES.md`; its files are not published.

## What it found

- **At a bar of 70, 24 of 30 referrals went through with no person.** Of the 348 fields read right, 266 were rated 98 or more; the lowest, rated exactly 70, went through. By kind: typed letters 8 of 10, fax-like forms 7 of 10, handwritten-style forms 9 of 10. Part of that gap is where the urgency cases were planted: a referral marked with no urgency always goes to a person, and those were planted on typed letters and fax-like forms.
- **One wrong field went through.** On referral 20, an X drawn across the line between the Urgent and Soon boxes was read as Urgent and rated 75. The answer key calls it unclear. Across all six reads of that page the agent rated it between 72 and 80, so a bar of 90 would have caught it every time, with 18 of 30 still going through.
- **The bar came from the same kind of mark.** On the 12 warm-up referrals the agent got one field wrong: a mark between two boxes, rated 68. A bar of 70 was the lowest that sent it to a person; without that one field, the rule would have given 60. Every read of these marks, by the agent and by the second model, said Urgent. The instruction's rating scale asks for 50 to 84 when two readings are possible, and the agent's nine ratings of such marks fell between 50 and 80, so a bar inside that band catches some and lets others through.
- **Two wrong fields went to a person:** referral 15's mark between two boxes, rated 55, and referral 22's handwritten date sent, rated 62. That form writes the birth date day-first (14/10/1981), so its date sent, 10/06/2026, can be read either way; the answer key reads it as October 6 and the agent read it as 10 June.
- **Other bars, from the same first reads** (not used to choose the bar):

| Bar | Referrals with no person | Wrong fields that went through | Counting the 5 contested fields |
|---|---|---|---|
| 60 | 25 of 30 | 2 | 25 of 30, 2 |
| 70 | 24 of 30 | 1 | 24 of 30, 1 |
| 80 | 21 of 30 | 0 | 21 of 30, 0 |
| 90 | 18 of 30 | 0 | 17 of 30, 0 |
| 95 | 11 of 30 | 0 | 10 of 30, 0 |
| 98 | 4 of 30 | 0 | 4 of 30, 0 |

  At 80 the first read of referral 20 (75) goes to a person, but four of its six reads were rated exactly 80 and would have gone through.
- **The one change did not work.** It told the agent to rate a clear handwritten insurance ID like a typed one, and below 90 when a character could be read two ways. It was written in the first run, whose bar was 98, where many insurance IDs read right still went to a person; its goal, a rise of 5 points in fields with no person, was set then. At 70, each handwritten insurance ID on the test referrals already went through in all six reads, and 98.9% of fields already went through, so the goal couldn't be reached. On the 15 test referrals, three reads each way, nothing it aimed at moved. Its ratings on the wrong fields moved both ways: referral 20's mark went from 72–80 to 80, and in the trial referral 22's date rose from 62 to 80 while referral 15's mark fell from 55 to 50. Three reads a side can't tell that apart from run-to-run change.
- **Its trial did not work either.** Tried once on the 15 trial referrals, it raised referral 22's date from 62 to 80, over the bar. By the written rule, nothing on those 15 called for a change at all: no wrong field went through, and no right field went to a person except by the Not-marked rule.
- **The answer key, checked first:** the second model matched it on 352 of 360 scored fields. Code then checked 23 fields: the 8 scored disagreements, 8 on warm-up pages, and the 7 planted look-alikes the second model had agreed with. Of those, 13 kept their answer and 10 stayed contested, 5 on warm-up referrals and 5 on scored ones. The 5 scored ones are left out of the scoring; the table above gives the bars both ways, and at 70 the results are the same.
- **How the marks between two boxes were keyed.** Their answer, "unclear", was kept because the drawing check confirms the X straddles both boxes. The agent's urgency answers are just the four levels, so it couldn't match "unclear"; the second model could answer "can't tell", which counts as a match, but its urgency line also listed just the four levels, and it read each mark as Urgent. Had those three marks been contested instead, the bar would have been 60: 26 of 30 with no person, and referral 22's date (rated 62) would have gone through wrong.

## Next changes

1. Give the agent an answer for a mark between two boxes that always goes to a person, as "Not marked" does, then set the bar again on the warm-up referrals.
2. Set the bar on more than 12 warm-up referrals: here it rests on one field.
3. After launch, have a person check a sample of fields that went through each week, so wrong values that go through are found and fed back.

## How it works

Each rule below was written before the data it judges was seen.

1. **Rules.** One file defines the 12 fields: what each means, how a read is matched to the answer key, and how much harm a wrong value does (`rules/fields.json`).
2. **Records.** A seeded script plans every value and every hard case from a fixed table (`plan_slots.py`, `data/manifest.json`); a model wrote the typed letters' sentences from written rules (`data/rules.md`); code drew every page (`draw.py`). Phone numbers are in the 555-0100 to 555-0199 range set aside for fiction, every provider number fails the real check digit so none can belong to anyone, and every insurance ID has one made-up shape. Each fax-like referral is one page with its fax cover block on it.
3. **Drawing checks.** Before anything reads a page, code compares it with its record: each faint look-alike stroke stays grey and clear of its digit, a mark between two boxes overlaps both, unmarked boxes are empty, and each value sits in its box. A redraw from the records must match each saved page pixel for pixel (`tests/test_drawing.py`). `data/planted.png` and `data/test-set/planted-test.png` show every planted field beside its answer.
4. **The answer key, checked first.** OpenAI's gpt-6-luna through Codex (set in `settings.json`; Codex's log doesn't name the model) reads every page without the answers before the agent reads that half. Code settles disagreements. A mark between two boxes or an empty set of boxes keeps its answer when the drawing check passes. A planted look-alike needs two matching reads of close crops; any other disagreement needs one. A field still in doubt is contested and left out of the scoring (`audit.py`).
5. **The agent.** Claude Sonnet 5.5 through Claude Code, with a file-reading tool and the one page in an empty folder; no web. For each field it returns a value and a rating from 0 to 100 (`prompts/read.txt`, `ask.py`, `read.py`).
6. **The bar.** Code applies a written rule to 12 warm-up referrals that are never in the results (`practice.py bar`, `runs/bar.json`). It takes the lowest of 60, 70, 80, 90, 95 and 98 at which no wrong value goes through in the three most harmful groups of fields. Wrong values going through must also be at most 2% of the fields at or over the bar. If no bar qualifies, it's 98.
7. **The one change.** Two sentences added to the insurance ID's definition (`prompts/read-v2.txt`), written in the first run and decided for this run before any read. It is tried once on the 15 trial referrals and judged, then locked (`fix.py`).
8. **The test.** The other 15 referrals are made after that lock, from a seed built from the lock's fingerprint and a public drand random number published ten minutes later (`seed.py`, `runs/test-seed.json`). Each is read three times with each instruction, in one shuffled order, and judged by the outcome rules in `bars.json` (`bars.py`).

Harm order, worst first: a wrong patient (name or date of birth); a wrong urgency, either way; a wrong insurance ID or company, or a wrong referring-office fax; then the patient's phone; then the rest. Past the first three, the order is a judgment call.

## How it was tested

- `./test.sh` runs the tests: the records and their fake values, the drawing checks, the scorer (one passing and one failing case per match rule), the change rule and the outcome rules, the page's data and claims, the wording, and the locks. `wording.json` holds the words the page and these documents avoid, and ties each sentence that says every, all, none, only, never, always or zero to the test or file that backs it.
- `python3 build.py --check` rebuilds the page's data from the saved results; `python3 results.py` recomputes every number from the saved reads with no private file; `python3 plan_slots.py --phase2 --check` rebuilds the test referrals from their recorded seed; `python3 seed.py --check` re-fetches the drand round; `python3 draw.py --check` redraws every page. It and the drawing checks built on redrawing need the same Pillow and FreeType as recorded in `data/renderer.json`; elsewhere they skip, with a message.
- **Locks.** Each step's files were fingerprinted before the next step (`lock.json`; `python3 lock.py fp <stage>` prints a stage's fingerprint). Later changes are separate versions with their reasons in `CHANGES.md`, and the superseded files are kept in `superseded/`.
- **The order of steps** is in `runs/timeline.json`: each of the second run's model calls and locks with its time (the letter-writing helper's calls aren't logged there).
- **What can be checked from outside.** The test seed uses a drand round published at 02:33 UTC on 1 December 2026, so the test referrals couldn't have been known before then. The lock times are recorded by the machine that ran the build; a change to any file in the `fix` stage would have given a different test half, and `lock.json` shows one `fix` stage.
- **Who did what.** Nobody labelled or checked a field by hand. Fresh AI reviewers checked each plan before any code, and each finished run.
- **What it cost.** Second run: 132 reads by Claude Code, $2.16 at list price, and 71 Codex calls. Whole build, both runs: 291 Claude Code calls, $4.69 at list price, and 113 Codex calls. Caps set in the plan and enforced in code: for the second run 170 Claude reads and 85 Codex calls; for the build 330, 130 and $21 (`settings.json`). Claude Code ran on a subscription already paid for, with extra usage switched off, and Codex on a free account: nothing was billed. The helpers that wrote the letters' sentences ran on the same Claude plan and aren't counted as reads.

## Limits

- Thirty made-up referrals written to one set of rules. The test referrals have the same kinds of hard case as the others, so the test shows whether results carry over to more of the same, not to new kinds of error. No rate is claimed from these numbers.
- Apart from the marks between two boxes, the planted hard cases were read right in every read (162 readings of planted fields); on these pages they weren't hard.
- Every page was drawn by code, and a model from the agent's maker wrote the letters' sentences. Real referrals are messier. The family-member case sometimes names a parent as the insurance holder for an adult patient, which real plans rarely allow.
- The person a field goes to is a stand-in: the answer key. Nothing here measures how long a person takes or how often they'd catch a wrong value.
- The ratings are the agent's own, on its own 0-to-100 scale, and the bar rests on one warm-up field. Another model or instruction would need its own bar.
- The instruction warns about three of the planted traps (the office's phone, a fax machine's timestamp, the plan type or employer), and tells the agent the referring provider is not the receiving cardiologist.
- The change was written by someone who had seen a first test on referrals made the same way.

## Running it

```
./run.sh                      # the page at http://127.0.0.1:5181/ from the saved runs (./run.sh 5190 for another port)
./test.sh                     # the tests
python3 build.py --check      # the page's data against the saved results
python3 results.py            # the page's numbers, from the saved reads
python3 practice.py final     # the warm-up round that set the bar, field by field
python3 shots.py              # the preview image and screenshots (needs Playwright and Chrome, with run.sh on 5181)
```

Python 3.9 or later with Pillow and numpy. No key and no model are needed to check anything: every read, every second-read answer and every page is saved in `runs/` and `data/`. Reading new pages needs Claude Code and Codex signed in on your own accounts.

## Files

- `rules/fields.json`: the 12 fields. `data/rules.md`: how the records were written. `data/manifest.json`: the seeds and the table of planted cases. `data/slots.json`, `data/test-set/slots-test.json`: the records (the answer key). `data/pages/`, `data/test-set/pages/`: the pages. `data/letters.json`: the letters' sentences. `data/drawlog.json`: where each value is drawn. `data/planted.png`: each planted field beside its answer.
- `plan_slots.py`, `check_records.py`, `draw.py`, `names.py`: the records. `ask.py`, `read.py`, `probe.py`, `practice.py`: the agent. `score.py`, `causes.py`, `bars.py`, `fix.py`: scoring, causes, the change and the outcome rules. `audit.py`: the second read. `seed.py`: the test seed. `timeline.py`, `results.py`, `build.py`, `shots.py`: the timeline, the numbers, the page's data, and its preview image and screenshots. `lock.py`, `lock.json`, `superseded/`: the locks.
- `runs/`: the reads (`practice/` holds the warm-up round, `choosing/` the trial referrals, `test/` the test referrals), the second read (`audit/`), the bar, the trial, the test seed, the timeline and the results.
- `CHANGES.md`: what changed and when, including the first run. `DECISIONS.md`: the choices and why. Some code comments and `bars.json` mention "plan" sections or PLAN-v6: the build's plan, which isn't published.

## Fonts

Inter Display on the page; Courier Prime, Source Sans 3, Source Serif 4, Caveat, Gochi Hand and Shadows Into Light on the drawn pages; all under the SIL Open Font License, with their licences in `site/fonts/` and `fonts/`.
