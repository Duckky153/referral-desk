(function () {
  "use strict";
  var D = null;
  var REPO = "https://github.com/Duckky153/referral-desk";
  var state = { view: "overview", id: null, field: null, tab: "all", hash: "", lastRef: null };
  var FILM = new URLSearchParams(location.search).get("film") === "1" &&
    (location.hostname === "127.0.0.1" || location.hostname === "localhost");
  var app = document.getElementById("app");
  var W = 1275, H = 1650;

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  var NUM = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"];
  function words(n) { return n >= 0 && n <= 10 ? NUM[n] : String(n); }
  function pad(n) { return (n < 10 ? "0" : "") + n; }
  function num(x) { return Math.abs(x - Math.round(x)) < 1e-9 ? String(Math.round(x)) : (Math.round(x * 10) / 10).toFixed(1); }
  function pct(x) { return (Math.round(x * 1000) / 10).toFixed(1) + "%"; }
  function shown(v) { return v == null || v === "" ? "—" : v; }
  function cap(s) { return s.charAt(0).toUpperCase() + s.slice(1); }
  function plural(n, one, many) { return words(n) + " " + (n === 1 ? one : many); }
  // a label inside a sentence: lower-case first word, keeping short capitals like ID and NPI
  function inline(label) { return label.split(" ").map(function (w, i) { return /^[A-Z]{2,}$/.test(w) ? w : (i === 0 ? w.charAt(0).toLowerCase() + w.slice(1) : w); }).join(" "); }
  var S = 'fill="none" stroke="currentColor" stroke-width="1.25" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"';
  var I = {
    grid: '<svg class="ico" viewBox="0 0 16 16" ' + S + '><rect x="2.5" y="2.5" width="4.5" height="4.5" rx="1"/><rect x="9" y="2.5" width="4.5" height="4.5" rx="1"/><rect x="2.5" y="9" width="4.5" height="4.5" rx="1"/><rect x="9" y="9" width="4.5" height="4.5" rx="1"/></svg>',
    list: '<svg class="ico" viewBox="0 0 16 16" ' + S + '><path d="M5.5 4h8M5.5 8h8M5.5 12h8"/><circle cx="2.8" cy="4" r=".6"/><circle cx="2.8" cy="8" r=".6"/><circle cx="2.8" cy="12" r=".6"/></svg>',
    doc: '<svg class="ico" viewBox="0 0 16 16" ' + S + '><path d="M9.5 2H4.5a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h7a1 1 0 0 0 1-1V5z"/><path d="M9.5 2v3h3"/></svg>',
    rules: '<svg class="ico" viewBox="0 0 16 16" ' + S + '><path d="M9.5 2H4.5a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h7a1 1 0 0 0 1-1V5z"/><path d="M9.5 2v3h3M6 8.5h4M6 11h4"/></svg>',
    gauge: '<svg class="ico" viewBox="0 0 16 16" ' + S + '><path d="M2.5 11a5.5 5.5 0 0 1 11 0"/><path d="M8 11l2.8-3"/></svg>',
    eye: '<svg class="ico" viewBox="0 0 16 16" ' + S + '><path d="M1.5 8s2.4-4.5 6.5-4.5S14.5 8 14.5 8s-2.4 4.5-6.5 4.5S1.5 8 1.5 8z"/><circle cx="8" cy="8" r="1.8"/></svg>',
    person: '<svg class="ico" viewBox="0 0 16 16" ' + S + '><circle cx="8" cy="5.5" r="2.5"/><path d="M3.5 13.5a4.5 4.5 0 0 1 9 0"/></svg>',
    ok: '<svg class="ico" viewBox="0 0 16 16" ' + S + '><path d="M3.5 8.5l3 3 6-7"/></svg>',
    swap: '<svg class="ico" viewBox="0 0 16 16" ' + S + '><path d="M3 5.5h9l-2.5-2.5M13 10.5H4l2.5 2.5"/></svg>',
    back: '<svg class="ico" viewBox="0 0 16 16" ' + S + '><path d="M13 8H3M7 4L3 8l4 4"/></svg>',
    prev: '<svg class="ico" viewBox="0 0 16 16" ' + S + '><path d="M10 3.5L5.5 8l4.5 4.5"/></svg>',
    next: '<svg class="ico" viewBox="0 0 16 16" ' + S + '><path d="M6 3.5l4.5 4.5L6 12.5"/></svg>',
    arrow: '<svg class="ico" viewBox="0 0 16 16" ' + S + '><path d="M3 8h10M9 4l4 4-4 4"/></svg>',
    out: '<svg class="ico" viewBox="0 0 16 16" ' + S + '><path d="M5 11l6-6M6 5h5v5"/></svg>'
  };
  var WIDE = { insurance_company: 1, referring_provider: 1, urgency: 1 };
  var MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
  var ORDER = ["first_name", "last_name", "dob", "phone", "insurance_company", "insurance_id", "group_number",
    "referring_provider", "npi", "referring_fax", "date_sent", "urgency"];

  function ref(id) { for (var i = 0; i < D.referrals.length; i++) if (D.referrals[i].id === id) return D.referrals[i]; return null; }
  function fieldOf(r, f) { for (var i = 0; i < r.fields.length; i++) if (r.fields[i].field === f) return r.fields[i]; return null; }
  function wentToPerson(f) { return f.outcome !== "right" && f.outcome !== "slip"; }

  // what the answer key says about a wrong field, in plain words
  function keyLine(f, r) {
    if (f.key === "unclear") return "The X sits between two boxes. The answer key says unclear.";
    if (f.cause === "day and month swapped") {
      var k = f.key.split("-"), printed = k[1] + "/" + k[2] + "/" + k[0];
      var dob = r ? fieldOf(r, "dob") : null;
      var dayFirst = dob && dob.planted && dob.planted.indexOf("day_first") >= 0;
      return (dayFirst ? "This form writes the birth date day-first, so " + printed + " could be either. " : "") +
        "The answer key says " + MONTHS[+k[1] - 1] + " " + (+k[2]) + ". The agent read " + MONTHS[+k[2] - 1] + " " + (+k[1]) + ".";
    }
    return "The answer key has " + f.key + ".";
  }

  function side() {
    var onRefs = state.view === "referral" || state.hash === "referrals";
    return '<aside class="side"><div class="pname">' + esc(D.practice) + '</div><div class="tag">Made-up practice and referrals</div>' +
      '<nav aria-label="Views"><a class="nav" href="#"' + (onRefs ? "" : ' aria-current="page"') + ">" + I.grid + "Overview</a>" +
      '<a class="nav" href="#referrals"' + (onRefs ? ' aria-current="page"' : "") + ">" + I.list + 'Referrals<span class="n">' + D.referrals.length + "</span></a></nav>" +
      '<div class="bottom"><a class="nav" href="' + REPO + '#how-it-works">' + I.eye + "How it works (GitHub)</a>" +
      '<a class="nav" href="' + REPO + '">' + I.out + "Code</a></div></aside>";
  }

  // a crop of the page around one field, never scaled above the page's own size
  function crop(r, f, wmax) {
    var b = f.box, padx = 60, pady = 44, padtop = r.kind === "typed" ? 20 : pady;
    var x0 = Math.max(0, b[0] - padx), y0 = Math.max(0, b[1] - padtop), x1 = Math.min(W, b[2] + padx * 4), y1 = Math.min(H, b[3] + padtop);
    var s = Math.min(1, wmax / (x1 - x0));
    var st = "width:" + Math.round((x1 - x0) * s) + "px;height:" + Math.round((y1 - y0) * s) + "px;background-image:url(pages/" + r.id + ".png);" +
      "background-size:" + Math.round(W * s) + "px " + Math.round(H * s) + "px;background-position:" + Math.round(-x0 * s) + "px " + Math.round(-y0 * s) + "px";
    var ml = Math.round((b[0] - x0 - 5) * s);
    var mk = "left:" + ml + "px;top:" + Math.round((b[1] - y0 - 5) * s) + "px;width:" + Math.round((b[2] - b[0] + 10) * s) +
      "px;height:" + Math.round((b[3] - b[1] + 10) * s) + "px";
    return { html: '<div class="crop" style="' + st + '" role="img" aria-label="Part of referral ' + pad(r.n) + '"><span class="mark" style="' + mk + '"></span></div>', markLeft: ml };
  }
  function cropW() { return Math.min(440, Math.max(260, window.innerWidth - (window.innerWidth > 960 ? 760 : 76))); }

  function closest() {
    var c = D.closest;
    if (!c) return '<h2>Wrong fields</h2><div class="panel"><p class="body" style="margin:0">Every field the agent read matched the answer key.</p></div>';
    var r = ref(c.id), f = fieldOf(r, c.field);
    var through = f.outcome === "slip";
    var lower = D.thresholds.filter(function (t) { return t.T <= f.rating && t.T < D.T; }).map(function (t) { return t.T; }).pop();
    var lines = [through ? "Rated " + f.rating + ", over the bar." :
      "Rated " + f.rating + ", under the bar of " + D.T + ", so it went to a person.", esc(keyLine(f, r))];
    var origin = D.bar.rests_on.filter(function (x) { return x.field === f.field; })[0];
    if (origin) lines.push("The bar was set to catch the warm-up round's one miss: this kind of mark, rated " + origin.rating + ".");
    var higher = D.thresholds.filter(function (t) { return t.T > c.max_rating; })[0];
    if (through && higher) lines.push("A bar of " + higher.T + " catches it every time (" + words(c.reads) + " reads), and " + higher.no_person + " of 30 still get no check.");
    if (!through && lower) lines.push("At a bar of " + lower + ", it would have gone through wrong.");
    var cp = f.box ? crop(r, f, cropW()) : null;
    return "<h2>" + (through ? "Wrong, not caught" : "The closest call") + '</h2><div class="panel"><div class="label" style="margin-bottom:8px">' + esc(f.label) + "</div>" +
      (cp ? cp.html + '<div class="dots" style="margin-left:' + (cp.markLeft + 14) + 'px"></div>' : "") +
      '<div class="box sel"><span>' + esc(shown(f.read)) + '</span><span class="aitag">Read by the agent</span></div>' +
      lines.map(function (l) { return '<p class="lead2">' + l + "</p>"; }).join("") +
      '<a class="open" href="#referral-' + pad(r.n) + '">Open referral ' + pad(r.n) + " " + I.arrow + "</a></div>";
  }

  function steps() {
    var ch = D.change, met = ch.result === "met";
    return "<h2>Steps</h2><ol>" +
      '<li class="done">' + I.rules + '<div class="t"><b>Rules:</b> 12 fields, written first.</div></li>' +
      '<li class="done">' + I.eye + '<div class="t"><b>Answer key</b> checked by another company\'s model: ' + D.audit.scored_agree + " of " + D.audit.scored_of + " matched.</div></li>" +
      '<li class="done">' + I.gauge + '<div class="t"><b>Bar: ' + D.T + ",</b> set on warm-up referrals.</div></li>" +
      '<li class="last">' + (met ? '<span class="check" aria-hidden="true">✓</span>' : '<span class="neutral" aria-hidden="true">' + I.swap + "</span>") +
      '<div class="t"><b>One prompt change</b> on new referrals.<br><span class="res">' + esc(ch.sentence) + "</span></div></li></ol>";
  }

  function changeTable() {
    var ch = D.change, b = ch.before, a = ch.after;
    var avg = function (xs) { return xs.reduce(function (p, q) { return p + q; }, 0) / xs.length; };
    var rise = Math.round((a.no_person_share - b.no_person_share) * 1000) / 10;
    var moved = rise > 0 ? "Fields with no check rose " + rise + " points" : rise < 0 ? "Fields with no check fell " + (-rise) + " points" : "Fields with no check stayed at " + pct(b.no_person_share);
    var wrongMore = a.slips > b.slips;
    var full = b.no_person_share >= 0.95 ? ", which left no room for a 5-point rise." : ".";
    var testMoves = ch.surer.filter(function (s) { return !s.trial; }), trialMoves = ch.surer.filter(function (s) { return s.trial; });
    var p2 = ch.surer.length ? "Ratings on the wrong fields moved both ways. " + testMoves.map(function (s) {
      return "Referral " + s.id.slice(1) + "'s " + s.label + ": " + s.before + " before, " + s.after + " after.";
    }).join(" ") + (trialMoves.length ? " On the trial referrals, " + trialMoves.map(function (s) {
      return "referral " + s.id.slice(1) + "'s " + s.label + " " + s.way + " from " + s.before + " to " + s.after + (s.way === "rose" && +s.after >= D.T ? ", over the bar" : "");
    }).join("; ") + "." : "") : "";
    return '<section class="change" id="change"><h2>One prompt change, locked, then tested on the 15 test referrals</h2>' +
      '<p class="body what">The 30 are 15 trial referrals, where the change was tried first, and 15 test referrals made after it was locked. 12 warm-up referrals set the bar.</p>' +
      '<p class="body what">Two sentences added to the prompt: rate a clear handwritten insurance ID like a typed one, and under 90 if a character reads two ways.</p>' +
      "<table><thead><tr><th>Each number: average of " + ch.reads_each + " reads</th><th>Before</th><th>After</th></tr></thead><tbody>" +
      '<tr class="goal"><td>Fields with no human check</td><td class=num>' + pct(b.no_person_share) + "</td><td class=num>" + pct(a.no_person_share) + "</td></tr>" +
      "<tr><td>Referrals with no human check (of\u00a015)</td><td class=num>" + num(b.no_person_referrals) + "</td><td class=num>" + num(a.no_person_referrals) + "</td></tr>" +
      "<tr><td>Wrong fields not caught</td><td class=num>" + num(b.slips) + "</td><td class=num>" + num(a.slips) + "</td></tr>" +
      "<tr><td>Insurance IDs read right but sent to a person</td><td class=num>" + num(avg(ch.target_needless[0])) + "</td><td class=num>" + num(avg(ch.target_needless[1])) + "</td></tr>" +
      "</tbody></table>" +
      '<div class="note"><p>Goal, set in advance: 5 points more fields with no human check, and no more wrong fields. ' + moved + full +
      (wrongMore ? " More wrong fields went through." : "") + "</p>" + (p2 ? "<p>" + p2 + "</p><p>With so few reads, that can't be told apart from run-to-run change.</p>" : "") +
      "</div></section>";
  }

  function refRows(list) {
    return '<ul class="list reflist"><li class="hdr" aria-hidden="true"><span>Referral</span><span>Kind</span><span>Outcome</span><span></span></li>' +
      list.map(function (r) {
        var names = function (fs) { return fs.map(function (f) { return inline(f.label); }).join(", "); };
        var st = r.slips ? "Wrong, not caught: " + names(r.fields.filter(function (f) { return f.outcome === "slip" && !f.contested; }))
          : r.sent ? "Sent to a person: " + names(r.fields.filter(wentToPerson)) : "No check";
        var sHtml = esc(st);
        return '<li><a href="#referral-' + pad(r.n) + '"><span class="f">Referral ' + pad(r.n) + '</span><span class="meta">' + esc(r.kind_words) +
          '</span><span class="s">' + sHtml + "</span>" + I.arrow + "</a></li>";
      }).join("") + "</ul>";
  }

  function refsSection() {
    var R = D.referrals;
    var tabs = [["all", "All", R.length], ["slip", "Wrong, not caught", R.filter(function (r) { return r.slips; }).length],
      ["sent", "Sent to a person", R.filter(function (r) { return !r.no_person; }).length], ["none", "Right, no check", R.filter(function (r) { return r.no_person && !r.slips; }).length]];
    tabs = tabs.filter(function (t) { return t[0] === "all" || t[2] > 0; });
    if (!tabs.some(function (t) { return t[0] === state.tab; })) state.tab = "all";
    var list = R.filter(function (r) {
      return state.tab === "all" || (state.tab === "slip" && r.slips) || (state.tab === "sent" && !r.no_person) || (state.tab === "none" && r.no_person && !r.slips);
    }).slice().sort(function (a, b) { return (b.slips - a.slips) || ((b.sent > 0) - (a.sent > 0)) || (a.n - b.n); });
    var k = D.by_kind;
    return '<section class="refs" id="referrals"><h2>Referrals</h2><p class="body kinds">' +
      "No human check: typed letters " + k.typed.no_person + " of 10, fax-like forms " + k.fax.no_person + " of 10, handwritten-style forms " + k.hand.no_person + ' of 10.</p><div class="tabs" role="tablist">' + tabs.map(function (t) {
      var short = { all: "All", slip: "Wrong", sent: "To a person", none: "No check" }[t[0]];
      return '<button role="tab" data-tab="' + t[0] + '" aria-selected="' + (state.tab === t[0]) + '"><span class="tl">' + t[1] + '</span><span class="ts">' + short +
        '</span> <span class="n">' + t[2] + "</span></button>";
    }).join("") + "</div>" + refRows(list) + "</section>";
  }

  function overview() {
    var h = D.headline;
    return '<div class="topbar"><span class="crumb">Referral intake</span></div><div class="wrap">' +
      "<h1>" + h.no_person + " of 30 referrals got no human check. " +
      (h.with_slip === 1 ? "One of them had a wrong field." : h.with_slip ? cap(words(h.with_slip)) + " of them had a wrong field." : "No referral had a wrong field.") + "</h1>" +
      '<p class="body">' + esc(D.model) + " read 30 made-up referrals, filling 12 fields each and rating how sure it was of each, out of 100. Fields under the bar of " + D.T +
      " went to a person (in this test, the answer key).</p>" +
      '<div class="grid2"><section class="hero">' + closest() + '</section><section class="steps">' + steps() + "</section></div>" +
      changeTable() + refsSection() + "</div>";
  }

  // the line under a field, only where it adds something
  function subLine(f, r) {
    if (f.contested) return "The checking model couldn't confirm the answer key here, so this isn't scored.";
    if (f.outcome === "slip") return keyLine(f, r);
    if (f.outcome === "caught") return keyLine(f, r);
    if (f.outcome === "rule") return "Read as not marked, so it went to a person.";
    if (f.outcome === "failed") return "The read failed, so it went to a person.";
    return "";
  }
  function statusHtml(f) {
    var rt = f.rating == null ? "" : String(f.rating);
    if (f.contested) return '<span class="st">' + rt + " · Disputed</span>";
    if (f.outcome === "right") return '<span class="st" title="Went through">' + I.ok + rt + "</span>";
    if (f.outcome === "slip") return '<span class="st"><span class="slipmark" aria-hidden="true">✕</span>Rated ' + rt + " · Wrong, not caught</span>";
    if (f.outcome === "rule") return '<span class="st">' + I.person + "Sent to a person</span>";
    return '<span class="st">' + I.person + "Rated " + rt + " · Sent to a person</span>";
  }

  function notable(r) {
    var parts = [];
    var add = function (lab, list) { if (list.length) parts.push(lab + " " + list.map(function (f) { return '<button class="jump" data-jump="' + f.field + '">' + esc(inline(f.label)) + "</button>"; }).join(", ")); };
    add("Wrong, not caught:", r.fields.filter(function (f) { return f.outcome === "slip" && !f.contested; }));
    add("Sent to a person:", r.fields.filter(function (f) { return wentToPerson(f) && !f.contested; }));
    add("Disputed:", r.fields.filter(function (f) { return f.contested; }));
    return parts.length ? '<p class="small notable">' + parts.join(". ") + ".</p>" : '<p class="small notable">No field went to a person.</p>';
  }

  function task(r) {
    var idx = D.referrals.indexOf(r), prev = D.referrals[idx - 1], next = D.referrals[idx + 1];
    var pick = function (o) { return r.fields.filter(function (f) { return f.outcome === o; })[0]; };
    var sel = (state.field && fieldOf(r, state.field)) || pick("slip") || pick("caught") || pick("needless") || pick("rule") || fieldOf(r, ORDER[0]);
    state.field = sel.field;
    var mark = sel.box ? '<span class="mark" id="mark" style="left:' + ((sel.box[0] - 5) / W * 100) + "%;top:" + ((sel.box[1] - 5) / H * 100) + "%;width:" +
      ((sel.box[2] - sel.box[0] + 10) / W * 100) + "%;height:" + ((sel.box[3] - sel.box[1] + 10) / H * 100) + '%"></span>' : "";
    var groups = ["Patient", "Insurance", "Referring office", "Referral"];
    var fh = groups.map(function (g) {
      var fs = ORDER.map(function (id) { return fieldOf(r, id); }).filter(function (f) { return f.group === g; });
      return '<div class="group"><h3>' + g + "</h3>" + fs.map(function (f) {
        var on = f.field === sel.field, sub = subLine(f, r);
        var fcrop = on && f.box ? '<span class="fcrop">' + crop(r, f, Math.min(window.innerWidth - 32, 440)).html + "</span>" : "";
        return '<button class="fbtn' + (WIDE[f.field] || (f.outcome !== "right" && !f.contested) ? " wide" : "") + '" data-field="' + f.field + '" aria-pressed="' + on + '"><span class="lab">' + esc(f.label) +
          statusHtml(f) + '</span><span class="box' + (on ? ' sel" id="selbox' : "") + '">' + esc(shown(f.read)) + "</span>" +
          (sub ? '<span class="sub">' + esc(sub) + "</span>" : "") + fcrop + "</button>";
      }).join("") + "</div>";
    }).join("");
    var nav = function (x, lab, icon) {
      return x ? '<a class="iconbtn" aria-label="' + lab + '" href="#referral-' + pad(x.n) + '">' + icon + "</a>"
        : '<span class="iconbtn" aria-disabled="true" aria-label="' + lab + '">' + icon + "</span>";
    };
    var loupe = sel.box ? crop(r, sel, Math.max(220, Math.min(460, (window.innerWidth - 248) / 2.1 - 56))).html.replace('class="crop"', 'class="crop loupe" id="loupe"').replace('class="mark"', 'class="mark" id="loupemark"') : "";
    return '<div class="topbar sticky"><a class="back" href="#referrals">' + I.back + 'All referrals</a><span class="crumb mid">Referral ' + pad(r.n) +
      '</span><span class="sp">' + nav(prev, "Previous referral", I.prev) + nav(next, "Next referral", I.next) + "</span></div>" +
      '<div class="task" id="task"><svg class="link" aria-hidden="true"><path id="linkpath" d=""/></svg>' +
      '<div class="docwell"><div class="stick">' + loupe + '<div class="doc"><img src="pages/' + r.id + '.png" alt="Referral ' + pad(r.n) + ", a made-up " + esc(r.kind_words.toLowerCase()) + '">' + mark + "</div></div></div>" +
      '<div class="fields"><div class="head"><p class="small" style="margin:0 0 6px">' + esc(r.kind_words) + " · " +
      (r.set === "test" ? "Test referral" : "Trial referral") + " · Under " + D.T + " goes to a person" +
      '</p><h1>From ' + esc(r.office) + '</h1><p class="small" style="margin:6px 0 0">Reason, as written: ' + esc(r.reason) + "</p>" +
      notable(r) + '<p class="small hint">Numbers: how sure the agent was, of 100.</p></div>' + fh + "</div></div>";
  }

  // a right-angled dotted line from the page's edge, level with the outline, to the selected field; it runs only
  // through the grey well and the column's margin, so it crosses no text
  function drawLink() {
    var t = document.getElementById("task"), m = document.getElementById("loupemark"), lp = document.getElementById("loupe"),
      b = document.getElementById("selbox"), p = document.getElementById("linkpath");
    if (!p) return;
    if (!t || !m || !lp || !b || window.innerWidth <= 960) { p.setAttribute("d", ""); return; }
    var tr = t.getBoundingClientRect(), mr = m.getBoundingClientRect(), lr = lp.getBoundingClientRect(), br = b.getBoundingClientRect();
    var top = 56, vh = window.innerHeight;
    if (br.top < top || br.bottom > vh || mr.top < top || mr.bottom > vh) { p.setAttribute("d", ""); return; }
    var btn = b.closest(".fbtn"), fr = b.closest(".fields").getBoundingClientRect(), btr = btn.getBoundingClientRect();
    var x0 = lr.right - tr.left + 3, y0 = mr.top + mr.height / 2 - tr.top;
    var x1 = fr.left - tr.left + 12, y1 = br.top + br.height / 2 - tr.top, x2 = br.left - tr.left - 2;
    var d = "M" + x0 + " " + y0 + " H" + x1;
    if (x2 - x1 > 40) {
      // a field in the right-hand column: along the gap above its row, then down the gap between the columns
      var yGap = btr.top - tr.top + 2, xGap = x2 - 8;
      d += " V" + yGap + " H" + xGap + " V" + y1 + " H" + x2;
    } else d += " V" + y1 + " H" + x2;
    p.setAttribute("d", d);
  }

  function render() {
    var main;
    if (state.view === "referral") {
      var r = ref(state.id);
      if (!r) { state.view = "overview"; main = overview(); } else main = task(r);
    } else main = overview();
    app.innerHTML = side() + '<main class="main">' + main + "</main>";
    bind();
    var img = document.querySelector(".doc img");
    if (img) { if (img.complete) drawLink(); else img.onload = drawLink; }
  }
  var overviewY = 0;
  function route() {
    var h = location.hash.replace(/^#/, "");
    if (state.view === "overview") overviewY = window.scrollY;
    state.hash = h;
    var m = /^referral-(\d{2})$/.exec(h);
    var prevId = state.id;
    if (m) { state.view = "referral"; state.id = "R" + m[1]; state.lastRef = state.id; if (state.id !== prevId) state.field = null; }
    else { state.view = "overview"; state.id = null; state.field = null; }
    render();
    if (FILM) return;
    if (h === "referrals") {
      var back = state.lastRef && document.querySelector('.reflist a[href="#referral-' + state.lastRef.slice(1) + '"]');
      if (back) { back.scrollIntoView({ block: "center" }); back.focus({ preventScroll: true }); }
      else { var el = document.getElementById("referrals"); if (el) el.scrollIntoView(); }
    } else if (h === "change") { var c = document.getElementById("change"); if (c) c.scrollIntoView(); }
    else {
      window.scrollTo(0, state.view === "overview" && h === "" ? overviewY : 0);
      var first = state.view === "referral" ? document.querySelector('.fbtn[aria-pressed="true"]') : null;
      if (first) {
        var fr = first.getBoundingClientRect();
        if (first !== document.querySelector(".fbtn")) {
          if (window.innerWidth <= 960) window.scrollTo(0, window.scrollY + fr.top - 70);
          else first.scrollIntoView({ block: "center" });
        }
        first.focus({ preventScroll: true, focusVisible: false });
        drawLink();
      }
    }
  }
  function selectField(id) {
    var old = document.querySelector('.fbtn[data-field="' + id + '"]');
    var before = old ? old.getBoundingClientRect().top : null;
    state.field = id;
    var y = window.scrollY; render(); window.scrollTo(0, y);
    var t = document.querySelector('.fbtn[data-field="' + id + '"]');
    if (t && before != null) window.scrollBy(0, t.getBoundingClientRect().top - before);
    if (t) t.focus({ preventScroll: true });
    drawLink();
  }
  function bind() {
    [].forEach.call(document.querySelectorAll(".tabs button"), function (b, k, all) {
      b.setAttribute("tabindex", b.getAttribute("aria-selected") === "true" ? "0" : "-1");
      b.onclick = function () { state.tab = b.getAttribute("data-tab"); render(); var t = document.querySelector('.tabs button[data-tab="' + state.tab + '"]'); if (t) t.focus(); };
      b.onkeydown = function (e) {
        if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
        e.preventDefault(); e.stopPropagation();
        all[(k + (e.key === "ArrowRight" ? 1 : all.length - 1)) % all.length].click();
      };
    });
    [].forEach.call(document.querySelectorAll(".jump"), function (b) {
      b.onclick = function () {
        selectField(b.getAttribute("data-jump"));
        var t = document.querySelector('.fbtn[data-field="' + b.getAttribute("data-jump") + '"]');
        if (t) { t.scrollIntoView({ block: "center" }); drawLink(); }
      };
    });
    [].forEach.call(document.querySelectorAll(".fbtn"), function (b) {
      b.onclick = function () { selectField(b.getAttribute("data-field")); };
      b.onkeydown = function (e) {
        if (e.key !== "ArrowDown" && e.key !== "ArrowUp") return;
        e.preventDefault();
        var i = ORDER.indexOf(b.getAttribute("data-field")) + (e.key === "ArrowDown" ? 1 : -1);
        if (i >= 0 && i < ORDER.length) selectField(ORDER[i]);
      };
    });
  }
  document.addEventListener("keydown", function (e) {
    if (!D || e.metaKey || e.ctrlKey || e.altKey || state.view !== "referral") return;
    if (e.target && e.target.closest && e.target.closest(".tabs")) return;
    var r = ref(state.id), i = D.referrals.indexOf(r);
    if (e.key === "Escape") location.hash = "#referrals";
    if ((e.key === "ArrowRight" || e.key === "]") && D.referrals[i + 1]) location.hash = "#referral-" + pad(D.referrals[i + 1].n);
    if ((e.key === "ArrowLeft" || e.key === "[") && D.referrals[i - 1]) location.hash = "#referral-" + pad(D.referrals[i - 1].n);
  });
  window.addEventListener("hashchange", route);
  window.addEventListener("scroll", function () { if (state.view === "referral") requestAnimationFrame(drawLink); }, { passive: true });
  var rz = null, lastW = window.innerWidth;
  window.addEventListener("resize", function () {
    if (!D || FILM) return;
    if (window.innerWidth === lastW) { drawLink(); return; }   // height-only changes (a phone's address bar) keep the page
    lastW = window.innerWidth;
    clearTimeout(rz);
    rz = setTimeout(function () {
      var y = window.scrollY, focused = document.activeElement && document.activeElement.getAttribute("data-field");
      render(); window.scrollTo(0, y);
      if (focused) { var t = document.querySelector('.fbtn[data-field="' + focused + '"]'); if (t) t.focus({ preventScroll: true }); }
    }, 150);
  });
  fetch("data/desk.json").then(function (r) { return r.json(); }).then(function (d) {
    D = d;
    route();
    if (FILM) {
      window.__app = {
        data: D,
        apply: function (s) {
          state.view = s.view || "overview"; state.id = s.id || null; state.field = s.field || null; state.tab = s.tab || "all"; state.hash = s.hash || "";
          render();
          if (s.scroll != null) window.scrollTo(0, s.scroll);
          var imgs = [].slice.call(document.images);
          return Promise.all(imgs.map(function (im) { return im.complete ? 1 : new Promise(function (res) { im.onload = im.onerror = res; }); })).then(drawLink);
        }
      };
      var sc = document.createElement("script"); sc.src = "film.js"; sc.onerror = function () {}; document.body.appendChild(sc);
    }
  }).catch(function () { app.innerHTML = '<p class="loading">The data didn’t load. <a href="">Reload</a></p>'; });
})();
