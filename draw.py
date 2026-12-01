"""Draws every referral page from its record (the answer key) with code, and writes a drawing log: where each field's
value is printed, the form box it sits in, the strings drawn, the planted strings, the look-alike stroke and the
urgency marks. The drawing gates in tests/test_drawing.py check that log against the finished images, so every key
matches what its page shows.

    python3 draw.py               # phase 1: data/pages/, data/boxes.json, data/drawlog.json, data/planted.png
    python3 draw.py --phase2      # the test half: data/test-set/pages/ and its log, after phase 2 is planned
    python3 draw.py --check       # redraws every saved page in memory and compares (needs only the public files)
"""
import datetime as dt
import json
import math
import pathlib
import random
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = pathlib.Path(__file__).resolve().parent
FONTS = HERE / "fonts"
W, H = 1275, 1650
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November",
          "December"]
DRAW_SEED = "referral-desk|draw|v2|"
STROKE_GREY = {"hand": 150, "fax": 90}   # the look-alike stroke's ink before any blur (the fax blur lightens it)
STROKE_BAND = (120, 190)     # its darkest pixel on the finished page must fall in this band
URGENCY_STEP = 34            # rows of the vertical urgency list
CHECK_TOLERANCE = (32, 0.0)    # --check: no pixel may differ by more than 32 grey levels


class StrokeError(Exception):
    pass


def font(name, size):
    path = {"typed": FONTS / "CourierPrime-Regular.ttf", "serif": FONTS / "SourceSerif4[opsz,wght].ttf",
            "sans": FONTS / "SourceSans3[wght].ttf", "hand0": FONTS / "Caveat[wght].ttf",
            "hand1": FONTS / "GochiHand-Regular.ttf", "hand2": FONTS / "ShadowsIntoLight.ttf"}[name]
    f = ImageFont.truetype(str(path), size, layout_engine=ImageFont.Layout.BASIC)   # the same layout on every machine
    weight = {"serif": 400, "sans": 400 if size < 30 else 500, "hand0": 500}.get(name)
    if weight:
        try:
            f.set_variation_by_axes([weight] if name != "serif" else [min(max(size, 8), 60), weight])
        except Exception:
            pass
    return f


def d_form(iso):
    d = dt.date.fromisoformat(iso)
    return f"{d.month:02d}/{d.day:02d}/{d.year}"


def d_letter(iso):
    d = dt.date.fromisoformat(iso)
    return f"{MONTHS[d.month - 1]} {d.day}, {d.year}"


def planted(r, kind):
    return next((p for p in r["planted"] if p["kind"] == kind), None)


class Page:
    def __init__(self, rng):
        self.img = Image.new("L", (W, H), 255)
        self.d = ImageDraw.Draw(self.img)
        self.rng = rng
        self.boxes = {}      # field -> where its value is printed
        self.frames = {}     # field -> the form box it is printed in
        self.ubox = {}       # urgency label -> its tick box
        self.strings = []    # every string drawn
        self.printed = {}    # planted kind -> the string printed for it
        self.glyph = None    # (box, pair) of the look-alike target digit
        self.stroke = None
        self.marks = []      # urgency X marks drawn: label or "between"

    def text(self, xy, s, f, fill=0, field=None):
        self.d.text(xy, s, font=f, fill=fill)
        self.strings.append(s)
        if field:
            self.boxes[field] = list(self.d.textbbox(xy, s, font=f))

    def hand(self, xy, s, f, field=None, fill=20):
        """Handwriting: per-character baseline jitter and spacing jitter. The box ends at the ink's edge."""
        x, y = xy
        x0, y0, x1, y1 = x, y + 999, x, y
        self.last_chars = []
        for ch in s:
            dy = self.rng.uniform(-2.5, 2.5)
            self.last_chars.append((x, y + dy, ch))
            self.d.text((x, y + dy), ch, font=f, fill=fill)
            bb = self.d.textbbox((x, y + dy), ch, font=f)
            if ch.strip():
                x0 = min(x0, bb[0])
                y0, y1 = min(y0, bb[1]), max(y1, bb[3])
                x1 = max(x1, bb[2])
            x += f.getlength(ch) + self.rng.uniform(-0.5, 1.2)
        self.strings.append(s)
        if field:
            self.boxes[field] = [x0, y0, x1, y1]
        return x

    def sample_stamp(self):
        f = font("sans", 22)
        self.d.text((W - 190, 34), "SAMPLE", font=f, fill=110)


def letter_text(r, letters):
    """A typed letter's prose. Test-half letters were written in phase 1 for slots T1-T5 with {name} and {reason}."""
    if r["id"] in letters:
        return letters[r["id"]]
    slot = "T" + str(sorted(x for x in letters.get("_test_order", [])).index(r["id"]) + 1) if letters.get("_test_order") else None
    body = letters[slot]
    v = r["values"]
    return body.replace("{name}", f"{v['first_name']} {v['last_name']}").replace("{reason}", r["reason"])


# ------------------------------------------------------------------ typed letter

def typed(r, ctx, letters, rng, marks=True):
    pg = Page(rng)
    v = r["values"]
    office = next(o for o in ctx["offices"] if o["name"] == r["office"])
    serif, sans, mono = font("serif", 24), font("sans", 22), font("typed", 24)
    pg.text((110, 110), office["name"], font("serif", 40))
    pg.text((110, 162), f"{office['street']}, Tamsen Ridge, OH 44991", sans, fill=60)
    pg.text((110, 192), f"Phone {office['phone']}   Fax {office['fax']}", sans, fill=60)
    pg.boxes["referring_fax"] = list(pg.d.textbbox((110 + sans.getlength(f"Phone {office['phone']}   Fax "), 192),
                                                   office["fax"], font=sans))
    pg.d.line([(110, 236), (W - 110, 236)], fill=120, width=2)
    pg.text((110, 270), d_letter(v["date_sent"]), serif, field="date_sent")
    pr = ctx["practice"]
    pg.text((110, 320), pr["doctors"][rng.randrange(2)], serif)
    pg.text((110, 352), pr["name"], serif)
    pg.text((110, 384), pr["street"], serif)
    pg.text((110, 416), pr["town"], serif)
    pg.text((110, 470), "Re: Referral for cardiology consultation", font("serif", 26))
    y = 530
    rows = [("Patient", f"{v['first_name']} {v['last_name']}", None), ("Date of birth", d_letter(v["dob"]), "dob")]
    op = planted(r, "office_phone")
    if op:
        rows.append(("Office phone", op["distractor"], None))
        pg.printed["office_phone"] = op["distractor"]
    rows.append(("Patient phone", v["phone"], "phone"))
    pt = planted(r, "plan_type")
    rows.append(("Insurance", v["insurance_company"], "insurance_company"))
    if pt:
        rows.append(("Plan" if pt["distractor"] in ("PPO", "HMO", "EPO") else "Employer", pt["distractor"], None))
        pg.printed["plan_type"] = pt["distractor"]
    rows.append(("Member ID", v["insurance_id"], "insurance_id"))
    rows.append(("Group", v["group_number"], "group_number"))
    fm = planted(r, "family_member")
    if fm:
        rows.append(("Subscriber", f"{fm['distractor']} ({fm['relation']})", None))
        pg.printed["family_member"] = fm["distractor"]
    for label, val, field in rows:
        pg.text((140, y), f"{label}:", sans, fill=70)
        pg.text((390, y), val, mono, field=field)
        if label == "Patient":
            pg.boxes["first_name"] = list(pg.d.textbbox((390, y), v["first_name"], font=mono))
            x2 = 390 + mono.getlength(v["first_name"] + " ")
            pg.boxes["last_name"] = list(pg.d.textbbox((x2, y), v["last_name"], font=mono))
        y += 40
    y += 26
    body = letter_text(r, letters)
    words, line = body.split(), ""
    for w in words:
        if serif.getlength(line + " " + w) > W - 220:
            pg.text((110, y), line.strip(), serif)
            y += 36
            line = ""
        line += " " + w
    if line.strip():
        pg.text((110, y), line.strip(), serif)
        y += 36
    if v["urgency"] in ("Urgent", "Soon", "Routine"):
        y += 14
        pg.text((110, y), f"Urgency: {v['urgency']}.", serif, field="urgency")
        y += 36
    else:
        pg.boxes["urgency"] = None
    y += 40
    pg.text((110, y), "Sincerely,", serif)
    pg.text((110, y + 70), v["referring_provider"], serif, field="referring_provider")
    pg.text((110, y + 104), f"NPI {v['npi']}", serif)
    pg.boxes["npi"] = list(pg.d.textbbox((110 + serif.getlength("NPI "), y + 104), v["npi"], font=serif))
    pg.text((110, y + 138), office["name"], serif, fill=60)
    pg.sample_stamp()
    return pg


# ------------------------------------------------------------------ forms (fax-like and handwritten-style)

def box(pg, x, y, w, h, label, field=None):
    pg.d.rectangle([x, y, x + w, y + h], outline=60, width=2)
    pg.d.text((x + 10, y + 6), label, font=font("sans", 18), fill=70)
    pg.strings.append(label)
    if field:
        pg.frames[field] = [x, y, x + w, y + h]


def x_mark(pg, cx, cy, kind):
    """An X centred on (cx, cy), measured by its ink, not its text origin."""
    tf = font(pg.hand_name, 40) if kind == "hand" else font("sans", 34)
    bb = pg.d.textbbox((0, 0), "X", font=tf)
    pg.d.text((cx - (bb[0] + bb[2]) / 2, cy - (bb[1] + bb[3]) / 2), "X", font=tf, fill=10)


def form(r, ctx, rng, kind, marks=True):
    pg = Page(rng)
    v = r["values"]
    office = next(o for o in ctx["offices"] if o["name"] == r["office"])
    pr = ctx["practice"]

    pg.hand_name = f"hand{rng.randrange(3)}" if kind == "hand" else None

    def fit(name, size, s, maxw):
        f = font(name, size)
        while f.getlength(s) > maxw and size > 22:
            size -= 2
            f = font(name, size)
        return f

    def val(x, y, s, field=None, maxw=340):
        if kind == "hand":
            f = fit(pg.hand_name, 44, s, maxw)
            return pg.hand((x, y - 6 + (44 - f.size) // 2), s, f, field=field)
        f = fit("typed", 26, s, maxw)
        pg.text((x, y + (26 - f.size) // 2), s, f, field=field)
        return x + f.getlength(s)

    top = 70
    if kind == "fax":
        hp = planted(r, "fax_header")
        stamp = hp["distractor"] if hp else v["date_sent"]
        sd = dt.date.fromisoformat(stamp)
        swap = planted(r, "receiver_as_sender")
        frm, to = (pr["fax"], office["fax"]) if swap else (office["fax"], pr["fax"])
        hdr = f"{MONTHS[sd.month - 1][:3].upper()} {sd.day:02d} {sd.year} {rng.randint(8, 16):02d}:{rng.randint(0, 59):02d}   FROM: {frm}   TO: {to}   P. 1/1"
        pg.text((70, 40), hdr, font("typed", 20))
        if hp:
            pg.printed["fax_header"] = f"{MONTHS[sd.month - 1][:3].upper()} {sd.day:02d} {sd.year}"
        pg.d.rectangle([90, 100, W - 90, 330], outline=40, width=2)
        pg.text((115, 115), "FAX", font("sans", 34))
        f = font("sans", 24)
        if swap:
            c_from, c_from_fax, c_to, c_to_fax = pr["name"], pr["fax"], office["name"], office["fax"]
            pg.printed["receiver_as_sender"] = c_from_fax
        else:
            c_from, c_from_fax, c_to, c_to_fax = office["name"], office["fax"], pr["name"], pr["fax"]
        pg.text((115, 170), f"From: {c_from}", f)
        pg.text((115, 206), f"Fax: {c_from_fax}", f)
        pg.text((650, 170), f"To: {c_to}", f)
        pg.text((650, 206), f"Fax: {c_to_fax}", f)
        pg.text((115, 250), f"Date: {d_form(v['date_sent'])}", f)
        pg.text((650, 250), "Pages: 1", f)
        top = 360
    pg.text((90, top), "REFERRAL REQUEST", font("sans", 36))
    pg.text((90, top + 46), f"To: {pr['name']}  ·  Cardiology", font("sans", 22), fill=70)
    y = top + 100
    x0, wfull = 90, W - 180
    third = wfull // 3
    # patient
    box(pg, x0, y, third, 96, "Patient last name", "last_name")
    val(x0 + 14, y + 40, v["last_name"], "last_name")
    box(pg, x0 + third, y, third, 96, "First name", "first_name")
    val(x0 + third + 14, y + 40, v["first_name"], "first_name")
    box(pg, x0 + 2 * third, y, third, 96, "Date of birth", "dob")
    dobp = planted(r, "day_first") or planted(r, "two_digit_year")
    if dobp:
        pg.printed[dobp["kind"]] = dobp["printed"]
    val(x0 + 2 * third + 14, y + 40, dobp["printed"] if dobp else d_form(v["dob"]), "dob")
    y += 96
    op = planted(r, "office_phone")
    if op:
        box(pg, x0, y, third, 96, "Office phone")
        val(x0 + 14, y + 40, op["distractor"])
        pg.printed["office_phone"] = op["distractor"]
        box(pg, x0 + third, y, third, 96, "Patient phone", "phone")
        val(x0 + third + 14, y + 40, v["phone"], "phone")
        box(pg, x0 + 2 * third, y, third, 96, "Preferred language")
        val(x0 + 2 * third + 14, y + 40, "English")
    else:
        box(pg, x0, y, third, 96, "Patient phone", "phone")
        val(x0 + 14, y + 40, v["phone"], "phone")
        box(pg, x0 + third, y, 2 * third, 96, "Preferred language")
        val(x0 + third + 14, y + 40, "English")
    y += 96
    # insurance
    pt = planted(r, "plan_type")
    wa, wb = int(wfull * 0.45), int(wfull * 0.33)
    wc = wfull - wa - wb
    box(pg, x0, y, wa, 96, "Insurance company", "insurance_company")
    if pt:
        lab = "Plan" if pt["distractor"] in ("PPO", "HMO", "EPO") else "Employer"
        txt = f"{lab}: {pt['distractor']}"
        fl = font("sans", 18)
        pg.d.text((x0 + wa - 14 - fl.getlength(txt), y + 6), txt, font=fl, fill=40)
        pg.strings.append(txt)
        pg.printed["plan_type"] = pt["distractor"]
    val(x0 + 14, y + 40, v["insurance_company"], "insurance_company", maxw=wa - 28)
    box(pg, x0 + wa, y, wb, 96, "Member ID", "insurance_id")
    ix = x0 + wa + 14
    iid = v["insurance_id"]
    if kind == "hand":
        fid = fit(pg.hand_name, 44, iid, wb - 28)
        val(ix, y + 40, iid, "insurance_id", maxw=wb - 28)
    else:
        fid = fit("typed", 26, iid, wb - 28)
        ty = y + 40 + (26 - fid.size) // 2
        val(ix, y + 40, iid, "insurance_id", maxw=wb - 28)
    la = planted(r, "lookalike")
    if la:
        pos = 3 + la["position"]
        if kind == "hand":
            cx, cy, ch = pg.last_chars[pos]
            gb = pg.d.textbbox((cx, cy), ch, font=fid)
        else:
            gb = pg.d.textbbox((ix + fid.getlength(iid[:pos]), ty), iid[pos], font=fid)
        pg.glyph = (list(gb), la["pair"])
    box(pg, x0 + wa + wb, y, wc, 96, "Group #", "group_number")
    val(x0 + wa + wb + 14, y + 40, v["group_number"], "group_number", maxw=wc - 28)
    y += 96
    fm = planted(r, "family_member")
    box(pg, x0, y, wfull, 80, "Subscriber, if not the patient (name and relationship)")
    if fm:
        val(x0 + 14, y + 34, f"{fm['distractor']}, {fm['relation']}")
        pg.printed["family_member"] = fm["distractor"]
    y += 80
    # referring provider
    box(pg, x0, y, wa, 96, "Referring provider", "referring_provider")
    val(x0 + 14, y + 40, v["referring_provider"], "referring_provider", maxw=wa - 28)
    box(pg, x0 + wa, y, wb, 96, "NPI", "npi")
    val(x0 + wa + 14, y + 40, v["npi"], "npi", maxw=wb - 28)
    box(pg, x0 + wa + wb, y, wc, 96, "Office fax", "referring_fax")
    val(x0 + wa + wb + 14, y + 40, v["referring_fax"], "referring_fax", maxw=wc - 28)
    y += 96
    box(pg, x0, y, wfull, 110, "Reason for referral")
    val(x0 + 14, y + 44, r["reason"], maxw=wfull - 28)
    y += 110
    # urgency: a vertical list, one box per line
    uh = 160
    box(pg, x0, y, 2 * third, uh, "Urgency", "urgency")
    lf = font("sans", 24)
    for i, lab in enumerate(["Urgent", "Soon", "Routine"]):
        bx, by = x0 + 30, y + 46 + i * URGENCY_STEP
        pg.d.rectangle([bx, by, bx + 26, by + 26], outline=40, width=2)
        pg.d.text((bx + 40, by - 2), lab, font=lf, fill=30)
        pg.strings.append(lab)
        pg.ubox[lab] = [bx, by, bx + 26, by + 26]
    tb = planted(r, "tick_between")
    if marks and tb:
        a, b = tb["boxes"]
        ra, rb = pg.ubox[a], pg.ubox[b]
        x_mark(pg, (ra[0] + ra[2]) / 2, ((ra[1] + ra[3]) / 2 + (rb[1] + rb[3]) / 2) / 2, kind)
        pg.marks.append("between")
    elif marks and v["urgency"] in ("Urgent", "Soon", "Routine"):
        rb = pg.ubox[v["urgency"]]
        x_mark(pg, (rb[0] + rb[2]) / 2, (rb[1] + rb[3]) / 2, kind)
        pg.marks.append(v["urgency"])
    pg.boxes["urgency"] = [x0 + 20, y + 36, x0 + 2 * third - 10, y + uh - 8]
    box(pg, x0 + 2 * third, y, third, uh, "Date", "date_sent")
    val(x0 + 2 * third + 14, y + 46, d_form(v["date_sent"]), "date_sent")
    y += uh
    pg.text((x0, y + 40), "Signature", font("sans", 18), fill=70)
    pg.d.line([(x0 + 100, y + 62), (x0 + 600, y + 62)], fill=60, width=2)
    if kind == "hand":
        pg.hand((x0 + 120, y + 18), v["referring_provider"].split(",")[0], font(pg.hand_name, 40))
    if kind == "fax":
        fax_noise(pg, rng)
        pg.d = ImageDraw.Draw(pg.img)
    pg.sample_stamp()
    return pg


def rotate_point(x, y, ang, cx, cy):
    a = math.radians(ang)
    dx, dy = x - cx, y - cy
    return cx + dx * math.cos(a) + dy * math.sin(a), cy - dx * math.sin(a) + dy * math.cos(a)


def rotate_rect(b, ang):
    pts = [rotate_point(x, y, ang, W / 2, H / 2) for x, y in ((b[0], b[1]), (b[2], b[1]), (b[0], b[3]), (b[2], b[3]))]
    return [min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)]


def fax_noise(pg, rng):
    ang = rng.uniform(-0.8, 0.8)
    img = pg.img.rotate(ang, resample=Image.BICUBIC, fillcolor=255)
    for store in (pg.boxes, pg.frames, pg.ubox):
        for k, b in list(store.items()):
            if b:
                store[k] = rotate_rect(b, ang)
    if pg.glyph:
        pg.glyph = (rotate_rect(pg.glyph[0], ang), pg.glyph[1])
    img = img.filter(ImageFilter.GaussianBlur(0.7))
    px = img.load()
    keep_clear = [b for b in pg.boxes.values() if b] + list(pg.ubox.values())
    for _ in range(int(W * H * 0.0012)):
        x, y = rng.randrange(W), rng.randrange(H)
        v = rng.randint(0, 90)
        if any(b[0] - 3 <= x <= b[2] + 3 and b[1] - 3 <= y <= b[3] + 3 for b in keep_clear):
            continue   # no specks inside a value or a tick box
        px[x, y] = v
    img = img.point(lambda v: 0 if v < 120 else (255 if v > 200 else v))
    pg.img = img


# ------------------------------------------------------------------ the look-alike stroke

def dilate(mask, r):
    """Pixels within r of the mask (square neighbourhood)."""
    if r <= 0:
        return mask.copy()
    im = Image.fromarray(np.where(mask, 0, 255).astype(np.uint8)).filter(ImageFilter.MinFilter(2 * r + 1))
    return np.array(im) < 128


def glyph_masks(arr, gb):
    """Ink of the target digit (inside its box) and ink of anything else near it."""
    ink = arr < 128
    x0, y0, x1, y1 = [int(round(v)) for v in gb]
    target = np.zeros_like(ink)
    target[y0:y1 + 1, x0:x1 + 1] = ink[y0:y1 + 1, x0:x1 + 1]
    near = np.zeros_like(ink)
    near[max(0, y0 - 8):y1 + 9, max(0, x0 - 8):x1 + 9] = True
    others = ink & near & ~target
    return ink, target, others


def best_run(free, rows, cols, vertical, width=2):
    """The longest straight run of free pixels, `width` thick, inside the region."""
    best = (0, None)
    lines = cols if vertical else rows
    for a in lines:
        span = rows if vertical else cols
        run, start = 0, None
        for b in span:
            ok = all(free[b, a + k] if vertical else free[a + k, b] for k in range(width))
            if ok:
                if run == 0:
                    start = b
                run += 1
                if run > best[0]:
                    best = (run, (a, start, b))
            else:
                run = 0
    return best


def add_stroke(pg, kind, rid):
    """A faint grey stroke that pushes the target digit toward its look-alike, placed in free space beside the digit's
    measured ink (at least 1 px clear of it, 3 px from any other ink), on its own layer, after any fax effect."""
    gb, pair = pg.glyph
    arr = np.array(pg.img)
    ink, target, others = glyph_masks(arr, gb)
    free = ~dilate(target, 1) & ~dilate(others, 3) & ~ink
    x0, y0, x1, y1 = [int(round(v)) for v in gb]
    w, h = x1 - x0, y1 - y0
    left = range(x0, x0 + max(3, int(0.45 * w)))
    if pair == "1/7":
        specs = [(range(y0 - 2, y0 + max(3, int(0.2 * h))), range(x0, x1 + 3), False, max(3, int(0.3 * w)))]
    elif pair == "5/6":
        specs = [(range(y0 + int(0.45 * h), y0 + int(0.92 * h)), left, True, max(3, int(0.2 * h)))]
    else:  # 3/8
        specs = [(range(y0 + int(0.08 * h), y0 + int(0.46 * h)), left, True, max(3, int(0.15 * h))),
                 (range(y0 + int(0.54 * h), y0 + int(0.92 * h)), left, True, max(3, int(0.15 * h)))]
    layer = Image.new("L", (W, H), 255)
    ld = ImageDraw.Draw(layer)
    segs = []
    for rows, cols, vertical, need in specs:
        n, where = best_run(free, rows, cols, vertical, width=1)
        if n < need:
            raise StrokeError(f"{rid}: no free run for the {pair} stroke ({n} of {need} px)")
        a, s, e = where
        rect = [a, s, a, e] if vertical else [s, a, e, a]
        ld.rectangle(rect, fill=STROKE_GREY[kind])
        segs.append(rect)
    if kind == "fax":
        layer = layer.filter(ImageFilter.GaussianBlur(0.5))
    pg.img = Image.fromarray(np.minimum(arr, np.array(layer)))
    pg.d = ImageDraw.Draw(pg.img)
    pg.stroke = {"pair": pair, "segments": segs, "glyph": [round(v, 1) for v in gb]}


# ------------------------------------------------------------------ one page, the log, the sheet

def draw_one(r, ctx, letters, marks=True, stroke=True):
    rng = random.Random(DRAW_SEED + r["id"])
    if r["kind"] == "typed":
        pg = typed(r, ctx, letters, rng, marks)
    else:
        pg = form(r, ctx, rng, r["kind"], marks)
    if stroke and pg.glyph:
        add_stroke(pg, r["kind"], r["id"])
    return pg


def log_entry(pg):
    rnd = lambda b: [round(v, 1) for v in b] if b else b
    return {"boxes": {k: rnd(b) for k, b in pg.boxes.items()}, "frames": {k: rnd(b) for k, b in pg.frames.items()},
            "ubox": {k: rnd(b) for k, b in pg.ubox.items()}, "marks": pg.marks, "printed": pg.printed,
            "stroke": pg.stroke, "glyph": [rnd(pg.glyph[0]), pg.glyph[1]] if pg.glyph else None, "strings": pg.strings}


KIND_WORDS = {"lookalike": "look-alike", "office_phone": "office phone", "fax_header": "fax header date",
              "family_member": "family member", "tick_between": "tick between two boxes", "no_urgency": "no urgency mark",
              "day_first": "day-first date", "two_digit_year": "two-digit year", "receiver_as_sender": "receiver as sender",
              "plan_type": "plan type or employer"}


def contact_sheet(records, log, pages_dir, out):
    """Every planted field's crop beside its key and kind, for checking each key against its page by eye."""
    rows = []
    for r in records:
        for p in r["planted"]:
            field = p.get("field")
            b = log[r["id"]]["boxes"].get(field) if field else None
            if not b:
                b = [100, 1050, 900, 1250] if field == "urgency" else None
            if field == "urgency" and r["kind"] != "typed":
                b = log[r["id"]]["boxes"]["urgency"]
            rows.append((r, p, b))
    sheet_w, row_h = 1400, 120
    sheet = Image.new("L", (sheet_w, 40 + row_h * len(rows)), 255)
    d = ImageDraw.Draw(sheet)
    f, fb = font("sans", 22), font("sans", 26)
    d.text((20, 8), "Planted fields: each crop of the page beside the answer key", font=fb, fill=0)
    for i, (r, p, b) in enumerate(rows):
        y = 40 + i * row_h
        page = Image.open(pages_dir / f"{r['id']}.png")
        if b:
            cx0, cy0 = max(0, int(b[0]) - 20), max(0, int(b[1]) - 20)
            cx1, cy1 = min(W, int(b[2]) + 20), min(H, int(b[3]) + 20)
            crop = page.crop((cx0, cy0, cx1, cy1))
            crop.thumbnail((760, row_h - 12))
            sheet.paste(crop, (20, y + 6))
        key = r["values"].get(p.get("field"), "") if p.get("field") else ""
        d.text((800, y + 14), f"{r['id']} · {KIND_WORDS[p['kind']]}" + (f" {p['pair']}" if p.get("pair") else ""), font=fb, fill=0)
        d.text((800, y + 52), f"Answer key: {key}", font=f, fill=40)
        d.line([(20, y + row_h - 2), (sheet_w - 20, y + row_h - 2)], fill=200)
    sheet.save(out, optimize=True)


def targets(phase2):
    data = HERE / "data"
    letters = json.loads((data / "letters.json").read_text())
    if phase2:
        ctx = json.loads((data / "test-set" / "slots-test.json").read_text())
        letters = dict(letters)
        letters["_test_order"] = [r["id"] for r in ctx["records"] if r["kind"] == "typed"]
        return ctx, letters, data / "test-set" / "pages", data / "test-set" / "boxes-test.json", \
            data / "test-set" / "drawlog-test.json", data / "test-set" / "planted-test.png"
    ctx = json.loads((data / "slots.json").read_text())
    return ctx, letters, data / "pages", data / "boxes.json", data / "drawlog.json", data / "planted.png"


def main(phase2=False):
    ctx, letters, out, boxes_path, log_path, sheet_path = targets(phase2)
    out.mkdir(parents=True, exist_ok=True)
    ids = {r["id"] for r in ctx["records"]}
    for f in out.glob("*.png"):          # the folder holds exactly the current records
        if f.stem not in ids:
            f.unlink()
    boxes, log = {}, {}
    for r in ctx["records"]:
        pg = draw_one(r, ctx, letters)
        pg.img.save(out / f"{r['id']}.png", optimize=True)
        boxes[r["id"]] = log_entry(pg)["boxes"]
        log[r["id"]] = log_entry(pg)
    boxes_path.write_text(json.dumps(boxes, indent=1))
    log_path.write_text(json.dumps(log, indent=1))
    contact_sheet(ctx["records"], log, out, sheet_path)
    print(f"drew {len(ctx['records'])} pages into {out.relative_to(HERE)}")


def check():
    bad = 0
    n = 0
    for phase2 in (False, True):
        try:
            ctx, letters, out, *_ = targets(phase2)
        except FileNotFoundError:
            continue
        for r in ctx["records"]:
            saved = np.array(Image.open(out / f"{r['id']}.png").convert("L")).astype(int)
            new = np.array(draw_one(r, ctx, letters).img).astype(int)
            share = float((np.abs(saved - new) > CHECK_TOLERANCE[0]).mean())
            n += 1
            if share > CHECK_TOLERANCE[1]:
                bad += 1
                print(f"{r['id']}: {share:.2%} of pixels differ")
    print(f"draw check: {n - bad} of {n} pages match their records")
    return 1 if bad else 0


if __name__ == "__main__":
    if "--check" in sys.argv:
        sys.exit(check())
    main(phase2="--phase2" in sys.argv)
