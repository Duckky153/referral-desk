"""Makes the preview image (site/og.png) and the README screenshots (screenshots/page.png, referral.png, phone.png)
from the running page (sh run.sh). Nothing here runs a model; every number comes from site/data/desk.json."""
import json
import pathlib
import sys

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent
BASE = "http://127.0.0.1:5181/"
D = json.loads((ROOT / "site" / "data" / "desk.json").read_text())


def og_html():
    h, c = D["headline"], D["closest"]
    r = next(x for x in D["referrals"] if x["id"] == c["id"])
    f = next(x for x in r["fields"] if x["field"] == c["field"])
    x0, y0, x1, y1 = f["box"]
    pad_x, pad_y = 20, 40
    cx0, cy0 = max(0, x0 - pad_x), max(0, y0 - pad_y)
    cw, ch = (x1 - x0) + pad_x * 2, (y1 - y0) + pad_y * 2
    s = min(1.6, 460 / cw, 230 / ch)
    second = ("One of them carried a wrong field." if h["with_slip"] == 1 else
              f"{h['with_slip']} of them carried a wrong field." if h["with_slip"] else "No wrong field went through.")
    went = "went through" if f["outcome"] == "slip" else "went to a person"
    key = "the answer key calls it unclear" if f["key"] == "unclear" else f"the answer key has {f['key']}"
    caption = f"Read as {f['read']} and rated {f['rating']}, so it {went}; {key}."
    return f"""
<div style="width:1200px;height:630px;box-sizing:border-box;background:#FFFFFF;display:grid;grid-template-columns:96px 1fr;font-family:'Inter Display',sans-serif;color:#000">
 <div style="background:#F2F0EC;border-right:1px solid #E9E7E1"></div>
 <div style="padding:64px 72px 56px;display:flex;flex-direction:column">
  <div style="font-size:22px;line-height:30px;color:#6B6762">Referral intake · made-up referrals</div>
  <div style="font-size:54px;line-height:64px;margin-top:22px;letter-spacing:-0.5px">{h['no_person']} of 30 referrals went through with no person. {second}</div>
  <div style="display:flex;align-items:center;gap:36px;margin-top:auto">
   <div style="width:{round(cw * s)}px;height:{round(ch * s)}px;background-image:url(pages/{r['id']}.png);background-size:{round(1275 * s)}px {round(1650 * s)}px;background-position:{-round(cx0 * s)}px {-round(cy0 * s)}px;border:1px solid #E9E7E1;position:relative;flex:none">
    <span style="position:absolute;left:{round((x0 - cx0 - 6) * s)}px;top:{round((y0 - cy0 - 6) * s)}px;width:{round((x1 - x0 + 12) * s)}px;height:{round((y1 - y0 + 12) * s)}px;border:2px solid #925ED6;border-radius:6px;background:rgba(146,93,213,.10)"></span>
   </div>
   <div style="font-size:24px;line-height:34px;color:#201F1E;max-width:430px">{caption}<br><span style="color:#6B6762">{D['model']} sends fields rated under {D['T']} to a person.</span></div>
  </div>
 </div>
</div>"""


def main():
    out = ROOT / "screenshots"
    out.mkdir(exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome")
        ctx = b.new_context(viewport={"width": 1200, "height": 630}, device_scale_factor=1)
        pg = ctx.new_page()
        pg.goto(BASE)
        pg.wait_for_load_state("networkidle")
        pg.evaluate("html => { document.body.innerHTML = html; document.body.style.margin = 0; }", og_html())
        pg.evaluate("document.fonts.ready")
        pg.wait_for_timeout(600)
        pg.screenshot(path=str(ROOT / "site" / "og.png"))
        ctx.close()
        for name, hsh, w, h in (("page", "", 1440, 900), ("referral", "#referral-20", 1440, 900), ("phone", "", 390, 844)):
            ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2 if w < 500 else 1)
            pg = ctx.new_page()
            pg.goto(BASE + hsh)
            pg.wait_for_load_state("networkidle")
            pg.evaluate("document.fonts.ready")
            if name == "referral":   # show the field that went through wrong, as the overview's link would lead a reader to
                pg.evaluate("document.querySelector('.fbtn[aria-pressed=\"true\"]').scrollIntoView({block: 'center'})")
            pg.wait_for_timeout(600)
            pg.screenshot(path=str(out / f"{name}.png"))
            ctx.close()
        b.close()
    print("made site/og.png and screenshots/page.png, referral.png, phone.png")
    return 0


if __name__ == "__main__":
    sys.exit(main())
