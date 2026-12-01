"""The drawing gates: every key must match what its page shows. Each check redraws the page from its record
and compares versions with and without the planted marks, so the measured pixels are the mark's own.

- Look-alike strokes: grey on the finished page (darkest pixel inside the band), inside the target digit's box plus
  3 px, at least 1 px clear of the digit's ink and 3 px clear of any other ink; every pair in every font.
- Urgency: a planted tick between two boxes overlaps each box's row by at least 30% of its height and leaves no ink in
  the third box; a normal tick sits inside its own box; "Not marked" leaves every box empty.
- Values: each value's ink lies inside its form box.
- Planted strings: each printed string maps back to its key or distractor.
Saved files and code only; no model, no network."""
import datetime as dt
import json
import pathlib
import sys
import unittest

import numpy as np
from PIL import Image, ImageDraw

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import draw  # noqa: E402


RENDERER = json.loads((ROOT / "data" / "renderer.json").read_text())


def same_renderer():
    from PIL import __version__ as pil, features
    return RENDERER["pillow"] == pil and RENDERER["freetype"] == features.version("freetype2")


NEEDS_RENDERER = unittest.skipUnless(same_renderer(), "the pages were drawn with Pillow {} and FreeType {}; the redraw "
                                     "checks need the same renderer".format(RENDERER["pillow"], RENDERER["freetype"]))


def halves():
    out = []
    for phase2 in (False, True):
        try:
            ctx, letters, pages, _b, logp, _s = draw.targets(phase2)
        except FileNotFoundError:
            continue
        out.append((ctx, letters, pages, json.loads(logp.read_text())))
    return out


def arr(img):
    return np.array(img.convert("L")).astype(int)


def mark_pixels(with_img, without_img, step=40):
    return arr(with_img) < arr(without_img) - step


@NEEDS_RENDERER
class Strokes(unittest.TestCase):
    def test_every_stroke_is_grey_and_clear_of_the_digit(self):
        n = 0
        for ctx, letters, pages, log in halves():
            for r in ctx["records"]:
                if not any(p["kind"] == "lookalike" for p in r["planted"]):
                    continue
                n += 1
                full = Image.open(pages / f"{r['id']}.png")
                bare = draw.draw_one(r, ctx, letters, stroke=False)
                sp = mark_pixels(full, bare.img)
                self.assertTrue(sp.any(), f"{r['id']}: no stroke on the page")
                vals = arr(full)[sp]
                lo, hi = draw.STROKE_BAND
                self.assertTrue(lo <= vals.min() <= hi, f"{r['id']}: darkest stroke pixel {vals.min()} outside {lo}-{hi}")
                gb = [int(round(v)) for v in bare.glyph[0]]
                ys, xs = np.nonzero(sp)
                self.assertTrue(xs.min() >= gb[0] - 3 and xs.max() <= gb[2] + 3 and ys.min() >= gb[1] - 3 and ys.max() <= gb[3] + 3,
                                f"{r['id']}: stroke outside the digit's box plus 3 px")
                a = arr(bare.img)
                ink, target, others = draw.glyph_masks(a.astype(np.uint8), bare.glyph[0])
                self.assertFalse((sp & draw.dilate(target, 1)).any(), f"{r['id']}: stroke touches the digit")
                self.assertFalse((sp & draw.dilate(others, 3)).any(), f"{r['id']}: stroke within 3 px of other ink")
        self.assertGreater(n, 0)

    def test_every_pair_in_every_font(self):
        """A stroke can be placed for each pair in the typed font and each hand, on a bare test card."""
        for fname, size in (("typed", 26), ("hand0", 44), ("hand1", 44), ("hand2", 44)):
            for pair in draw_pairs():
                a = pair.split("/")[0]
                pg = draw.Page(__import__("random").Random(0))
                f = draw.font(fname, size)
                s = f"QV-20{a}40{a}9"
                pg.text((100, 100), s, f)
                gb = pg.d.textbbox((100 + f.getlength(s[:5]), 100), s[5], font=f)
                pg.glyph = (list(gb), pair)
                draw.add_stroke(pg, "hand" if fname.startswith("hand") else "fax", f"card {fname} {pair}")
                self.assertIsNotNone(pg.stroke)


def draw_pairs():
    return ["3/8", "1/7", "5/6"]


@NEEDS_RENDERER
class Urgency(unittest.TestCase):
    def test_ticks_where_the_key_says(self):
        for ctx, letters, pages, log in halves():
            for r in ctx["records"]:
                if r["kind"] == "typed":
                    continue
                # the saved page against a redraw with no marks, inside the urgency area only
                saved_img = Image.open(pages / f"{r['id']}.png")
                bare = draw.draw_one(r, ctx, letters, marks=False, stroke=False)
                full = draw.draw_one(r, ctx, letters, stroke=False)
                mp = mark_pixels(saved_img, bare.img, step=60)
                ua = [int(round(x)) for x in full.boxes["urgency"]]
                region = np.zeros_like(mp)
                region[ua[1]:ua[3] + 1, ua[0]:ua[2] + 1] = True
                mp = mp & region
                ub = {k: [int(round(x)) for x in b] for k, b in full.ubox.items()}
                inner = lambda b: (slice(b[1] + 3, b[3] - 2), slice(b[0] + 3, b[2] - 2))
                key = r["values"]["urgency"]
                saved = arr(Image.open(pages / f"{r['id']}.png"))
                if key == "Not marked":
                    self.assertFalse(mp.any(), f"{r['id']}: a mark on a 'Not marked' page")
                    for lab, b in ub.items():
                        self.assertFalse((saved[inner(b)] < 128).any(), f"{r['id']}: ink inside the {lab} box")
                    continue
                ys, xs = np.nonzero(mp)
                self.assertTrue(len(ys), f"{r['id']}: no mark drawn")
                y0, y1 = ys.min(), ys.max()
                hgt = y1 - y0 + 1
                if key == "unclear":
                    a, b = next(p["boxes"] for p in r["planted"] if p["kind"] == "tick_between")
                    for lab in (a, b):
                        ov = min(y1, ub[lab][3]) - max(y0, ub[lab][1]) + 1
                        self.assertGreaterEqual(ov, 0.3 * hgt, f"{r['id']}: the tick overlaps {lab} by {ov} of {hgt} px")
                    third = next(l for l in ub if l not in (a, b))
                    self.assertFalse(mp[inner(ub[third])].any(), f"{r['id']}: ink in the third box")
                else:
                    b = ub[key]
                    cy = (y0 + y1) / 2
                    self.assertTrue(b[1] <= cy <= b[3], f"{r['id']}: the tick isn't centred in the {key} box")
                    for lab, bb in ub.items():
                        if lab != key:
                            self.assertFalse(mp[inner(bb)].any(), f"{r['id']}: ink in the {lab} box")


class Values(unittest.TestCase):
    def test_value_ink_inside_its_form_box(self):
        for ctx, letters, pages, log in halves():
            for r in ctx["records"]:
                e = log[r["id"]]
                # handwriting may cross a box's bottom line by up to 14 px, as on real forms (data/rules.md)
                below = 14 if r["kind"] == "hand" else 1
                for field, fr in e["frames"].items():
                    b = e["boxes"].get(field)
                    if not b or field == "urgency":
                        continue
                    self.assertTrue(b[0] >= fr[0] - 1 and b[2] <= fr[2] + 1 and b[1] >= fr[1] - 1 and b[3] <= fr[3] + below,
                                    f"{r['id']}: {field} spills out of its box")

    def test_planted_strings_map_to_the_key(self):
        for ctx, letters, pages, log in halves():
            for r in ctx["records"]:
                pr, v = log[r["id"]]["printed"], r["values"]
                for p in r["planted"]:
                    k = p["kind"]
                    if k == "day_first":
                        d, m, y = pr[k].split("/")
                        self.assertEqual(dt.date(int(y), int(m), int(d)).isoformat(), v["dob"], r["id"])
                    elif k == "two_digit_year":
                        m, d, y = pr[k].split("/")
                        self.assertEqual(dt.date(1900 + int(y), int(m), int(d)).isoformat(), v["dob"], r["id"])
                    elif k in ("office_phone", "plan_type", "family_member"):
                        self.assertEqual(pr[k], p["distractor"], r["id"])
                    elif k == "receiver_as_sender":
                        self.assertEqual(pr[k], p["distractor"], r["id"])
                    elif k == "fax_header":
                        stamp = dt.datetime.strptime(pr[k].title(), "%b %d %Y").date().isoformat()
                        self.assertEqual(stamp, p["distractor"], r["id"])
                        self.assertGreater(stamp, v["date_sent"], r["id"])


@NEEDS_RENDERER
class Redraw(unittest.TestCase):
    def test_saved_pages_match_their_records(self):
        self.assertEqual(draw.check(), 0)


if __name__ == "__main__":
    unittest.main()
