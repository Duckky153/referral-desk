"""The scorer, causes, the change rule and the bars, on fixtures only (no model, no network). Every match rule has a
passing and a failing case."""
import json
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import bars  # noqa: E402
import causes  # noqa: E402
import score  # noqa: E402


class Match(unittest.TestCase):
    def test_name(self):
        self.assertTrue(score.matches("last_name", "okafor-lyle", "Okafor-Lyle"))
        self.assertTrue(score.matches("referring_provider", "Dr. Imogen Thackery", "Imogen Thackery, MD"))
        self.assertFalse(score.matches("last_name", "Okafor Lyle", "Okafor-Lyle"))
        self.assertTrue(score.matches("last_name", "O\u2019Rourke", "O'Rourke"))
        self.assertFalse(score.matches("first_name", "Florian", "Colette"))

    def test_date(self):
        self.assertTrue(score.matches("dob", "1951-08-04", "1951-08-04"))
        self.assertTrue(score.matches("dob", "08/04/1951", "1951-08-04"))
        self.assertFalse(score.matches("dob", "04/08/1951", "1951-08-04"))
        self.assertFalse(score.matches("dob", "2051-08-04", "1951-08-04"))

    def test_phone(self):
        self.assertTrue(score.matches("phone", "330-555-0148", "(330) 555-0148"))
        self.assertTrue(score.matches("phone", "1 (330) 555-0148", "(330) 555-0148"))
        self.assertFalse(score.matches("phone", "(330) 555-0150", "(330) 555-0148"))

    def test_id(self):
        self.assertTrue(score.matches("insurance_id", "jn 96034496", "JN-96034496"))
        self.assertFalse(score.matches("insurance_id", "JN-96034498", "JN-96034496"))
        self.assertFalse(score.matches("insurance_id", "JN-9603449", "JN-96034496"))

    def test_digits(self):
        self.assertTrue(score.matches("npi", "2008 868 853", "2008868853"))
        self.assertFalse(score.matches("group_number", "463716", "463715"))

    def test_insurer(self):
        self.assertTrue(score.matches("insurance_company", "tarnwick care plan", "Tarnwick Care Plan"))
        self.assertFalse(score.matches("insurance_company", "PPO", "Tarnwick Care Plan"))

    def test_urgency(self):
        self.assertTrue(score.matches("urgency", "routine", "Routine"))
        self.assertFalse(score.matches("urgency", "Routine", "Urgent"))

    def test_blank(self):
        self.assertTrue(score.matches("phone", None, None))
        self.assertFalse(score.matches("phone", "(330) 555-0148", None))


class Outcomes(unittest.TestCase):
    def test_five_outcomes(self):
        self.assertEqual(score.outcome("phone", {"value": "(330) 555-0148", "rating": 99}, "(330) 555-0148", 98), "right")
        self.assertEqual(score.outcome("phone", {"value": "(330) 555-0150", "rating": 99}, "(330) 555-0148", 98), "slip")
        self.assertEqual(score.outcome("phone", {"value": "(330) 555-0148", "rating": 90}, "(330) 555-0148", 98), "needless")
        self.assertEqual(score.outcome("phone", {"value": "(330) 555-0150", "rating": 90}, "(330) 555-0148", 98), "caught")
        self.assertEqual(score.outcome("urgency", {"value": "Not marked", "rating": 99}, "Not marked", 98), "rule")
        self.assertEqual(score.outcome("urgency", {"value": "Not marked", "rating": 99}, "Urgent", 98), "rule")
        self.assertEqual(score.outcome("phone", None, "(330) 555-0148", 98), "failed")

    def test_unclear(self):
        self.assertEqual(score.outcome("urgency", {"value": "Urgent", "rating": 85}, "unclear", 98), "caught")
        self.assertEqual(score.outcome("urgency", {"value": "Urgent", "rating": 99}, "unclear", 98), "slip")

    def test_no_person_needs_every_field_sure(self):
        self.assertTrue(score.no_person({"a": "right", "b": "slip"}))
        self.assertFalse(score.no_person({"a": "right", "b": "rule"}))
        self.assertFalse(score.no_person({"a": "right", "b": "needless"}))

    def test_downgrades(self):
        self.assertEqual(score.downgrade("Routine", "Urgent"), "downgrade")
        self.assertEqual(score.downgrade("Urgent", "Routine"), "upgrade")
        self.assertEqual(score.downgrade("Routine", "Not marked"), "not marked read as a level")


def rec(values, planted=()):
    base = {"first_name": "Colette", "last_name": "Rasmussen", "dob": "1951-08-04", "phone": "(419) 555-0148",
            "insurance_company": "Tarnwick Care Plan", "insurance_id": "JN-96034496", "group_number": "463715",
            "referring_provider": "Casimir Holloway, MD", "npi": "2008868853", "referring_fax": "(330) 555-0151",
            "date_sent": "2026-11-04", "urgency": "Routine"}
    base.update(values)
    return {"id": "X01", "values": base, "planted": list(planted)}


class Causes(unittest.TestCase):
    def test_lookalike_only_when_the_pair_matches(self):
        r = rec({}, [{"kind": "lookalike", "pair": "3/8", "field": "insurance_id"}])
        r["values"]["insurance_id"] = "JN-96034396"
        self.assertEqual(causes.likely_cause(r, "insurance_id", "JN-96084896", "(330) 555-0111"), "look-alike digits (3/8)")
        self.assertNotEqual(causes.likely_cause(r, "insurance_id", "JN-96034391", "(330) 555-0111"), "look-alike digits (3/8)")

    def test_family_member(self):
        r = rec({}, [{"kind": "family_member", "distractor": "Florian Rasmussen", "field": "first_name"}])
        self.assertEqual(causes.likely_cause(r, "first_name", "Florian", "(330) 555-0111"),
                         "a family member's name on the insurance block")

    def test_office_phone_and_header(self):
        r = rec({}, [{"kind": "office_phone", "distractor": "(330) 555-0150", "field": "phone"},
                     {"kind": "fax_header", "distractor": "2026-11-02", "field": "date_sent"}])
        self.assertEqual(causes.likely_cause(r, "phone", "(330) 555-0150", "x"), "the office's phone printed near the patient's")
        self.assertEqual(causes.likely_cause(r, "date_sent", "2026-11-02", "x"), "the fax machine's timestamp")

    def test_shapes(self):
        r = rec({})
        self.assertEqual(causes.likely_cause(r, "dob", "1951-04-08", "x"), "day and month swapped")
        self.assertEqual(causes.likely_cause(r, "dob", "2051-08-04", "x"), "wrong century")
        self.assertEqual(causes.likely_cause(r, "group_number", "463716", "x"), "a few characters off")
        self.assertEqual(causes.likely_cause(r, "phone", None, "x"), "missed")
        self.assertEqual(causes.likely_cause(r, "referring_fax", "(419) 555-0148", "x"), "another field's value")


def ans(overrides=None, rating=99):
    r = rec({})
    a = {f: {"value": v, "rating": rating, "seen": ""} for f, v in r["values"].items()}
    for f, (v, rt) in (overrides or {}).items():
        a[f] = {"value": v, "rating": rt, "seen": ""}
    return a


class ChangeRuleAndBars(unittest.TestCase):
    def test_choose_shared_cause_first(self):
        r1, r2 = rec({}), rec({})
        r2["id"] = "X02"
        reads = {"X01": ans({"group_number": ("463716", 99)}), "X02": ans({"group_number": ("463716", 99)})}
        t = bars.choose_target([r1, r2], reads, 98, "x")
        self.assertEqual((t["type"], t["field"]), ("slip-cutting", "group_number"))

    def test_choose_needless_when_no_slips(self):
        r1 = rec({})
        t = bars.choose_target([r1], {"X01": ans({"npi": ("2008868853", 90)})}, 98, "x")
        self.assertEqual((t["type"], t["field"]), ("needless-sends", "npi"))

    def test_outcomes_do_not_overlap(self):
        r1 = rec({})
        recs = [r1]
        target = {"type": "needless-sends", "field": "npi"}
        v1 = [{"X01": ans({"npi": ("2008868853", 90)})}] * 3
        v2 = [{"X01": ans()}] * 3
        self.assertEqual(bars.judge(recs, v1, v2, 98, target)["result"], "met")
        self.assertEqual(bars.judge(recs, v1, v1, 98, target)["result"], "did_not_work")

    def test_too_few_slips(self):
        r1 = rec({})
        target = {"type": "slip-cutting", "field": "group_number"}
        v = [{"X01": ans()}] * 3
        self.assertEqual(bars.judge([r1], v, v, 98, target)["result"], "too_few")


if __name__ == "__main__":
    unittest.main()
