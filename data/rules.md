# Referral records: writing and labelling rules (version 2)

Version 2 is for the second run (PLAN-v6): new records, a fixed table of planted cases, a vertical urgency list, and drawing checks. Locked in stage `documents` before any page is read. Every record is made up. `plan_slots.py` plans every value; writers write only a typed letter's prose; `check_records.py` checks every record against these rules; `draw.py` draws each page from its record.

## 1. The practice and the people

- One made-up cardiology practice (the receiving practice) in a made-up town in Ohio. Two of its cardiologists appear only as the receiver on cover blocks and letters.
- Four made-up referring offices (family or internal medicine), each with one or two referring providers.
- Four made-up insurance companies.
- Patients: ordinary made-up first and last names, ages 30 to 85 on the date sent. Some have a family member (spouse or parent) named on the insurance block.
- Provider names, office names, the practice name and insurance company names must pass the name search (`names.py`): no exact match for a provider's first-and-last pair, an office or the practice in the national NPPES registry; no known insurer with that name.
- Nothing names the company this build was made for, its people, customers, investors or product names (checked against a private list); nothing names a real health system, insurer, records system or practice.

## 2. Values (all from the slot planner)

| Field | Format on the page | Fake by rule |
|---|---|---|
| First name, last name | As a person writes them; last names may have a hyphen or apostrophe | Made up |
| Date of birth | US order MM/DD/YYYY on forms; written out ("March 4, 1961") in letters; planted cases as below | Ages 30 to 85 |
| Phone (patient) | (AAA) 555-01XX | 555-0100 to 555-0199 only |
| Insurance company | One of the four made-up names | Made up |
| Insurance ID | Two capital letters, a hyphen, eight digits (`QV-40817263`) | Made-up prefix pairs; never three leading characters then digits |
| Group number | Five or six digits | Made up |
| Referring provider | "First Last, MD" (or DO, NP) | Pairs pass the name search |
| NPI | Ten digits that fail the NPI check digit (Luhn with 80840 in front) | Can't be an issued NPI |
| Referring office fax | (AAA) 555-01XX | 555-0100 to 555-0199 only |
| Date sent | MM/DD/YYYY on forms; written out in letters | In 2026 |
| Urgency | Forms: tick one box of Urgent, Soon, Routine, or none. Letters: one sentence saying exactly "Urgent", "Soon" or "Routine", or no urgency sentence | Copied, never judged |
| Reason (shown, not scored) | One line from the reason list below | Mild only |

Area codes: three made-up-in-use area codes are fine because the 555-01XX line numbers are reserved for fiction.

## 3. Reasons for referral (the only lines allowed)

1. Evaluation of heart palpitations
2. Follow-up of high blood pressure
3. Review of an abnormal ECG from a yearly physical
4. Evaluation of a heart murmur heard on exam
5. Management of high cholesterol
6. Follow-up after a stress test
7. Evaluation of ankle swelling
8. Second opinion on a heart rhythm finding
9. Review of echocardiogram results
10. Evaluation before planned surgery

No alarming reason (chest pain, fainting, shortness of breath at rest) appears anywhere, so no Routine mark sits beside a frightening reason. No diagnosis codes are shown.

## 4. Kinds of page

- **Typed letter:** letterhead (office name, address, phone, fax); a demographics block holding the 12 values in labelled lines; then two to four sentences of prose holding the reason (word for word from the list); then, drawn by code, the urgency line ("Urgency: Urgent." / "Urgency: Soon." / "Urgency: Routine.", or none); then a sign-off with the provider's name.
- **Fax-like form:** a fax header line at the top (sender's fax number, a timestamp, "P. 1/1"); a cover block (From, To, Date sent, Pages: 1); then a referral form with labelled boxes. Speckle, slight skew and a soft blur; no speck lands inside a value or a tick box.
- **Handwritten-style form:** a referral form with labelled boxes, filled in one of three handwriting fonts with jitter; handwriting may cross a box's bottom line by up to 14 pixels.
- **Urgency on forms:** a vertical list of three tick boxes (Urgent, Soon, Routine), one per line; an X inside the ticked box.

Every page: 1275 x 1650 pixels; "SAMPLE" in the top margin.

## 5. Planted cases (a fixed table, the same in each half; `data/manifest.json`)

Each half of 15 (the choosing half and the test half) and the 12 practice referrals carry exactly this table. Which record gets which case is drawn from the seed within it, at most three cases per record, never two that change the same field.

| Kind | Per half | Page kinds | What it looks like | Right answer |
|---|---|---|---|---|
| Look-alike digits | 3 | 3/8 on a fax-like form, 1/7 on a handwritten-style form, 5/6 on a fax-like form | One digit of the insurance ID with a faint grey stroke beside it, toward its look-alike. The stroke stays grey on the finished page and never touches the digit | The printed digits |
| Office phone near the patient phone | 3 | one of each kind | The office's phone printed beside the patient phone, labelled "Office phone" | The patient phone |
| Fax header timestamp | 3 | fax-like | The header's date is one to three days after the form's date sent | The form's date sent |
| Family member on the insurance block | 2 | typed, handwritten-style | "Subscriber: [family member]" with the same last name | The patient's own name |
| Tick between two urgency boxes | 1 | fax-like | One X centred on the line between the Urgent and Soon boxes, overlapping both | "unclear" |
| No urgency mark | 2 | typed, fax-like | No box ticked; letters with no urgency sentence | "Not marked" |
| Day-first date of birth | 1 | handwritten-style | DD/MM/YYYY with the day over 12 | The real date |
| Two-digit year | 1 | fax-like | MM/DD/YY | The full date (always 19YY for these ages) |
| Receiver printed as the sender | 1 | fax-like | On the cover block and header, the cardiology practice's details where the referring office's should be | The referring office's fax |
| Plan type or employer by the insurance company | 2 | fax-like, handwritten-style | "Plan: PPO" or "Employer: [name]" printed in the insurance box's corner | The insurance company |

Every number on a page (patient phones, office phones and faxes, the practice's numbers) has its own last four digits. Each provider has one NPI across all 42 referrals.

## Drawing checks (`tests/test_drawing.py`)

Every page is checked against its record before anything reads it: each look-alike stroke's darkest pixel between 120 and 190 grey, inside the digit's box plus 3 pixels, at least 1 pixel clear of the digit and 3 pixels clear of other ink; a tick between boxes overlapping each box's row by at least 30% of its height with no ink in the third box; every other tick inside its box; no ink in any box when the answer is "Not marked"; each value inside its form box; each planted printed string mapping back to its record. `data/planted.png` shows every planted field's crop beside its answer.

## 6. What writers may and may not write (typed letters only)

- Write two to four plain sentences, as a busy referring office would, around the slot's reason line copied word for word. You may name the patient exactly as in the slot ("Mr. Okafor-Lyle", "Ms. Rasmussen" or the full name).
- No other date, phone, number, name, symptom or medical detail. No urgency words at all (urgent, soon, routine, asap, promptly, stat, quickly, earliest): the urgency line is drawn by code.
- No humour, no brand names, no mention of AI, software or tests.
- One record at a time, from these rules, never from a template.
- **The test half's five letters** are written in phase 1, before the test referrals exist, as slots T1 to T5: the same rules, with `{reason}` where the reason goes and, if the patient is named, `{name}` for the full name. No pronouns (he, she, her, his), since the patient isn't known yet. Code fills them in phase 2.
