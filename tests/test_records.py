"""The records: the join (every planted case maps to a field; every field's value was drawn on its page), plainly fake
values, the ID shape on the printed form, look-alike digits distinct at the locked size, page size and metadata, and
no name of the target company anywhere in the data. Fixtures only: no model, no network."""
import json
import pathlib
import re
import sys
import unittest

from PIL import Image, ImageChops, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import check_records  # noqa: E402
import plan_slots as ps  # noqa: E402

FIELDS = [f["id"] for f in json.loads((ROOT / "rules" / "fields.json").read_text())["fields"]]
TEST = ROOT / "data" / "test-set"   # the test half, planned only after the change was locked


def records():
    pub = json.loads((ROOT / "data" / "slots.json").read_text())["records"]
    sealed = json.loads((TEST / "slots-test.json").read_text())["records"] if (TEST / "slots-test.json").exists() else []
    return pub, sealed


def boxes():
    b = json.loads((ROOT / "data" / "boxes.json").read_text())
    if (TEST / "boxes-test.json").exists():
        b.update(json.loads((TEST / "boxes-test.json").read_text()))
    return b


class Join(unittest.TestCase):
    def test_every_field_drawn(self):
        pub, sealed = records()
        bx = boxes()
        for r in pub + sealed:
            for f in FIELDS:
                b = bx[r["id"]].get(f)
                if f == "urgency" and r["kind"] == "typed" and r["values"]["urgency"] in ("Not marked", "unclear"):
                    self.assertIsNone(b, r["id"])
                    continue
                self.assertTrue(b and b[2] > b[0] and b[3] > b[1], f"{f} not drawn")

    def test_planted_cases_map_to_fields(self):
        pub, sealed = records()
        for r in pub + sealed:
            for p in r["planted"]:
                if p["kind"] in ("lookalike", "office_phone", "fax_header", "family_member", "tick_between",
                                 "no_urgency", "day_first", "two_digit_year", "receiver_as_sender", "plan_type"):
                    self.assertIn(p["field"], FIELDS)

    def test_planted_table_per_half(self):
        """Each half (and the practice set) carries exactly the fixed table: kind, page kind and look-alike pair."""
        pub, test = records()
        want = sorted((k, pk, d or "") for k, pk, d in ps.TABLE)
        for label, recs in (("practice", [r for r in pub if r["set"] == "practice"]),
                            ("choosing", [r for r in pub if r["set"] == "choosing"]), ("test", test)):
            if not recs:
                continue
            got = sorted((p["kind"], r["kind"], p.get("detail", "")) for r in recs for p in r["planted"])
            self.assertEqual(got, want, label)
            for r in recs:
                self.assertLessEqual(len(r["planted"]), ps.MAX_PER_RECORD, r["id"])

    def test_ids_by_half(self):
        pub, test = records()
        self.assertEqual([r["id"] for r in pub if r["set"] == "choosing"], ps.CHOOSING_IDS)
        if test:
            self.assertEqual([r["id"] for r in test], ps.TEST_IDS)

    def test_page_folders_hold_exactly_their_records(self):
        pub, test = records()
        self.assertEqual(sorted(f.stem for f in (ROOT / "data" / "pages").glob("*.png")), sorted(r["id"] for r in pub))
        if test:
            self.assertEqual(sorted(f.stem for f in (TEST / "pages").glob("*.png")), sorted(r["id"] for r in test))


class FakeValues(unittest.TestCase):
    def test_checker_passes(self):
        self.assertEqual(check_records.main(), 0)

    def test_id_shape_on_printed_form(self):
        pub, sealed = records()
        for r in pub + sealed:
            self.assertRegex(r["values"]["insurance_id"], r"^[A-Z]{2}-[0-9]{8}$")

    def test_npi_cannot_be_issued(self):
        pub, sealed = records()
        for r in pub + sealed:
            self.assertFalse(ps.luhn_ok("80840" + r["values"]["npi"]))
        self.assertTrue(ps.luhn_ok("80840" + "1234567893"))  # the published example NPI passes

    def test_luhn_rejects_a_wrong_check_digit(self):
        self.assertFalse(ps.luhn_ok("80840" + "1234567890"))


class Pages(unittest.TestCase):
    def test_size_and_no_metadata(self):
        for d in (ROOT / "data" / "pages", TEST / "pages"):
            for f in d.glob("*.png"):
                with Image.open(f) as im:
                    self.assertEqual(im.size, (1275, 1650), f.name)
                    self.assertFalse({k for k in im.info if k not in ("dpi",)}, f.name)

    def test_lookalike_pairs_distinct(self):
        fonts = [ROOT / "fonts" / n for n in ("CourierPrime-Regular.ttf", "Caveat[wght].ttf", "GochiHand-Regular.ttf",
                                              "ShadowsIntoLight.ttf")]
        for fp in fonts:
            f = ImageFont.truetype(str(fp), 26 if "Courier" in fp.name else 40)
            for a, b in (x.split("/") for x in ps.LOOKALIKE_PAIRS):
                ims = []
                for ch in (a, b):
                    im = Image.new("L", (60, 70), 255)
                    ImageDraw.Draw(im).text((10, 5), ch, font=f, fill=0)
                    ims.append(im)
                diff = ImageChops.difference(*ims).point(lambda v: 255 if v > 60 else 0)
                self.assertGreater(sum(1 for v in diff.getdata() if v), 25, f"{fp.name} {a}/{b}")


class NoCompany(unittest.TestCase):
    def test_no_private_word_in_data(self):
        """The private list (never published) holds the company this was made for, its people and customers."""
        path = ROOT / "local" / "private-words.json"
        if not path.exists():
            self.skipTest("the private word list isn't in a public copy")
        data = json.loads(path.read_text())
        words = [w for w in data["internal"] if w[:1].isalpha()]
        allow = data.get("allow", {})
        files = [ROOT / "data" / "slots.json", ROOT / "data" / "letters.json", ROOT / "data" / "rules.md",
                 ROOT / "rules" / "fields.json", ROOT / "data" / "manifest.json"] + sorted(ROOT.glob("*.py"))
        for f in files:
            rel = str(f.relative_to(ROOT))
            text = f.read_text()
            for w in words:
                if rel in allow.get(w, []):
                    continue
                self.assertIsNone(re.search(r"\b" + re.escape(w) + r"\b", text, re.I), f"a private word in {rel}")


if __name__ == "__main__":
    unittest.main()
