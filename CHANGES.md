# Changes

Changes, in order, with their numbers. The build ran twice; the first run was discarded before anything was published.

## The first run (discarded before publishing)

The first run used the same fields, agent, instruction, scorer, change rule, goals and change as the second, on 42 referrals made from another seed. Its files are not published; the numbers below come from them.

- **What it showed:** at a bar of 98, set by the written rule on 12 warm-up referrals, 5 of 30 referrals went through with no person, and 3 of 360 fields were wrong, rated 72, 85 and 96, under the bar. The change (two sentences on handwritten insurance IDs) raised fields with no person on the test half from 67.4% to 71.1%, short of its goal of 5 points.
- **Why it was discarded:** fresh AI reviewers found that the answer key was wrong where the pages had been drawn wrong.
  - On fax-like pages, the faint stroke meant to push a 5 toward a 6 was drawn in grey that the fax effect turned solid black. So first-run warm-up referral 6 and first-run referrals 12 and 20 showed a plain 6 where the answer key said 5.
  - That warm-up field alone ruled out the lower bars. With its key matching its page, the same rule gives 90, at which 18 of 30 went through with no person.
  - The three "wrong" scored fields were that drawn 6 and two urgency marks the answer key called a tick between two boxes, drawn as an X just after the word "Urgent". Not one was a clear agent mistake.
  - The change's trial on its own 15 referrals pushed both fax look-alike IDs to 98; under the key, one would have gone through wrong. That trial was left out of the first run's write-up.
  - Ten leftover pages from a discarded slot plan sat in the page folders under other referrals' numbers.

## The second run

Changes made after seeing the first run, before any second-run read (each plan checked by a fresh AI reviewer before any code):

- **Drawing.** Look-alike strokes are placed from the digit's measured ink and kept grey after the fax effect. The urgency boxes are a vertical list, so a mark between two boxes lands on the line between them. Specks stay out of value and tick boxes; handwritten value boxes end at the ink; drawing checks run before each lock.
- **Records.** A new seed and a fixed table of planted cases, the same in each half. New insurer names (the first run's three were close to real companies), unique last four digits for each number, fax stamps after the date sent, and "yearly physical" in place of "routine physical" in one reason.
- **Keys before reads.** The second model reads the warm-up pages too, before the agent does. Look-alike fields need two matching crop reads; a cap hit stops the run instead of contesting a field; the agent's reads play no part.
- **Counting.** The scorer can leave contested fields out (`score.py`), and each count is also given with them counted. The bar is set by code (`practice.py bar`, `runs/bar.json`). The change is the first run's, unchanged, decided before any second-run read, and its trial is judged by the outcome rules.
- **The test half** is made after the change is locked, from a public random number.
- **Calls.** Each call carries the run, the page's fingerprint and the prompt's. Caps apply to the run and to the whole build. A saved answer is reused when its page and record still match, and read again otherwise.

What happened, in order (times in `runs/timeline.json`):

- **Locked as `documents`** (76 files): the code, rules, fonts, phase-1 records, letters (including five written for the test half before it existed) and pages.
- **`amend-1`, before any agent read** (the second model had begun its reads): the redraw checks skip, with a message, on a machine with a different Pillow or FreeType (`data/renderer.json`). No check changed on this machine.
- **The second model read the 27 warm-up and trial pages:** 311 of 324 fields agreed. Settling checked 17 fields: 9 kept, 8 contested (handwritten values where a close-up read didn't match the answer key). Locked as `keys-phase1`.
- **Warm-up:** the agent got one field wrong, the mark between two boxes on warm-up referral 8, rated 68. The rule gave a bar of 70; without that field it would have given 60. Locked as `before-scored`.
- **The trial referrals,** read once with each instruction: at 70, no wrong field went through and no right field went to a person, so the rule picked nothing. The trial raised referral 22's date from 62 to 80, over the bar: "Did not work." That date can be read two ways (its form writes the birth date day-first); the answer key reads it the US way. Locked as `fix`.
- **The test seed:** the `fix` stage's fingerprint and drand round 6688712 (published 2026-12-01 02:33 UTC, ten minutes after the lock). The 15 test referrals were planned, drawn and checked from it.
- **`amend-2`, before any test read:** `check_records.py` crashed on test forms, which have no letter; it now skips the letter check for them. No check changed.
- **The second model read the 15 test pages:** 177 of 180 agreed; 6 fields checked, 4 kept, 2 contested. Locked as `test-keys`.
- **The test reads,** 90 in one shuffled order; no read failed. Locked as `test-reads`, with `results.py` and `timeline.py`.
- **Result:** at 70, 24 of 30 referrals went through with no person; one wrong field went through (referral 20's mark between two boxes, read as Urgent at 75). The change did not work: nothing it aimed at moved.
- **`amend-3`, after the results, from the final review; no key, page, read or count changed.** `draw.py` uses Pillow's basic text layout so pages draw the same across machines (the saved pages redraw exactly), and its check now allows no differing pixel instead of 0.5%, so a moved mark or a changed digit fails it. The urgency drawing check reads the saved page. A test fixture's insurer name was replaced (it was the first run's name close to a real company); the practice name's web search is recorded in `names.py`; the comments of those files no longer point to the private plan (others, and `bars.json`, still mention it).

## The page

- **A design review** compared each screen with the company's own product screens: the referral view keeps the page in view beside the fields with a dotted line to the selected field; field boxes fill their column; the change table leads with the goal row.
- **After the final review of the first run:** plain-sentence steps; a line under a field where it adds something, and none where it doesn't; disputed fields marked; whole numbers where whole; the phone list and the outline on phones fixed; values no longer wrap; grey text one step darker for contrast.
- **After the final review of the second run:** a close-up of the selected value above the page, with the dotted line leaving it and running through margins and the gaps between fields, not over text; on phones, the close-up sits under the selected field and the page no longer hangs low; the last tab is "Went through right", so the referral that went through wrong isn't counted there; "warm-up referrals", "trial referral" and "test referral" in place of internal names; referral 22's date described as readable two ways; the change's unreachable goal explained; the marks between two boxes and how they were keyed stated in the README.
- **After the two verifiers:** the close-up fits its column; on phones a tapped field stays where it was and an opened referral scrolls to its selected field; the urgency evidence is the tick boxes, not the whole block; the change's note gives each wrong field's rating move, both ways; the README's bar table gives the counts with contested fields counted too; the whole-build call count is 291, not 290 (a first-run probe had been left out).
- **`amend-4`:** a comment in `draw.py` said the look-alike stroke keeps 2 pixels from its digit; the code and the check use 1. A comment change; nothing else changed.
- **After the film review:** the change's note says its rating moves are too few to call; its goal is "set in advance" rather than "before the first run"; the panel names the six reads as reads of that page.
- **The wording list is `wording.json`**, published, with each sentence that says every, all, none, only, never, always or zero tied to the test or file that backs it.
- **`test.sh` fails when a test fails.** It piped its output to keep the last lines, and the pipe hid a failing exit code; found before anything was published.
- **Preview image and screenshots** come from `shots.py`, run against the page.
- **Readability pass (2026-12-01), from a fresh reader's report:** plain outcome words ("Wrong, not caught", "Sent to a person", "Rated 62 · Sent to a person"); the trial, test and warm-up groups and the bar defined where first used; small text larger and darker; tighter close-ups of typed letters. No number or result changed.
- **Less crowded (2026-12-02):** the first screen holds one headline, one sentence and the one wrong field. The steps panel, the bar-of-90 line, the by-kind line, the answer-key line and the ratings that moved both ways are in the README; the list shows its first 8 rows, with the rest one click away; the side menu has five lines. No number or result changed.
- **After the second film review (2026-12-02):** the change section says it was tested on 15 of the 30, not on "15 new referrals"; the card says the bar was set to catch this same kind of mark in the warm-up round; the change's note says it was written in the first run, whose bar was 98; the card gives the rating as "75 of 100".
