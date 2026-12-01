# Decisions

## What it's for

This tries the first steps of an agent launch on 30 made-up referrals for one made-up cardiology practice: rules written down, a point at which the agent hands a field to a person, and one change measured on new work.

The page leads with two numbers: how much work needed no person, and how often a wrong value went through with no person. A wrong value the agent isn't sure of goes to a person and gets caught; a wrong value it is sure of goes into the chart. The page shows the wrong fields that went through first, worst harm first; with no such field, it shows the wrong field rated nearest the bar.

## The records

Nothing is real: patients, practice, offices, providers, insurers and forms are made up. Phone numbers sit in the 555-0100 to 555-0199 range set aside for fiction, provider numbers fail the real check digit, and insurance IDs have one made-up shape. Provider, office and practice names were checked against the national provider registry, and insurer names by a dated web search (`data/name-search.json`).

A seeded script planned every value and every hard case from a fixed table, the same in both halves (`data/manifest.json`). A model wrote the typed letters' sentences from written rules. Code drew every page, and drawing checks compare each page with its record before anything reads it (`tests/test_drawing.py`). `data/planted.png` and `data/test-set/planted-test.png` show each planted field beside its answer, so the answers can be checked by eye.

Urgency is copied, never judged: the field is "urgency, as marked", one of Urgent, Soon, Routine or Not marked. Not marked always goes to a person. Nothing reads urgency from the reason.

Real faxes usually put the cover sheet on its own page. Here the cover block sits on the referral page, so the agent and the second reader see the same pixels.

## The agent and the bar

One mid-size model reads through its own command-line tool, with a file-reading tool and the one page in an empty folder, and no web. Every call is checked for its tools, the file it opened, the model, and that the plan can't be charged.

One bar for every field, set by code from a rule written first, on 12 warm-up referrals that are never in the results. The first run's warm-up rounds wrote the instruction, with no hint about this data's formats (it does warn against an office's phone, a fax timestamp and a plan type, as the README notes); the second run used it as it was.

The person is a stand-in. A field under the bar goes to a person, who sees just that field; here the answer key plays that person, so no "right after a person" figure is a result.

## Checking the answer key

Another company's model reads every page without the answers before the agent reads that half, warm-up pages included. Code settles its disagreements. A mark between two boxes or an empty set of boxes keeps its answer when the drawing check passes. The agent's urgency answers are just the four levels; the second model could also answer "can't tell", but read each such mark as Urgent. A planted look-alike needs two matching reads of close crops; any other disagreement needs one. A field still in doubt is contested: it is left out of the scoring, and the README gives the bar table with contested fields counted too. The agent's reads play no part in any answer.

## The one change

Only an instruction change counts. A code check written alongside the data would catch the cases the data was built to contain, so it can't be the result.

The change was written in the first run, from that run's misses, and decided for this run before any read. The rule that would pick a change still runs, and its pick is reported. The change is tried once on the 15 trial referrals and judged by the outcome rules, then locked. The 15 test referrals are made after that lock, from a seed built from the lock's fingerprint and a public random number drawn after it (`runs/test-seed.json`), so they couldn't have been known when the change was fixed. The lock times themselves are recorded by the build machine.

Outcome rules, set before the first run, for a change aimed at fields sent to a person needlessly. It meets its goal if fields with no person rise by 5 points or more, with no more wrong values going through than normal run-to-run change. It misses if they rise by less. It did not work if they don't rise, if more wrong values go through, or if more reads fail.

## The look

The page is built from the company's own product screens: its quiet left-menu app, a referral page beside its fields, the selected field outlined in its purple with a dotted line from the page, and its journey rows for the steps. Colours and the Inter Display font were measured from its site; the muted grey is one step darker than measured so small text passes contrast. No logo, customer names or real forms.

Purple and green keep the product's own roles: purple marks the agent's read of the selected field, and green a met goal; everything else is grey.

## Left out

Multi-page faxes and separate cover pages; insurance card copies; diagnosis codes, the requested service and authorization numbers; address and middle name; the reason, attached records such as an ECG, and the insurance holder's name as fields to fill; matching to a patient chart; requests for missing information and entry into a records system; prior authorization; any live model, upload or real referral; a slider for the bar; staff-time figures; any comparison with another product or figure.
