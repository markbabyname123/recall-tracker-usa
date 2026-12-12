#!/usr/bin/env python3
"""Programmatic, pre-rendered pages for Recall Tracker USA (Dec 12, 2026), run by tools/sitekit.py build.
Reads the DATA block in index.html (openFDA enforcement reports + NHTSA recalls, refreshed daily by tools/update_data.py).
Every recall seen is kept in data/recall-archive.json so pages never disappear when the rolling lists move on.
Writes: recall/fda/<recall-number>/, recall/vehicle/<campaign>/, recalls/ hubs (food, drugs, vehicles, class I-III, FDA, NHTSA),
company/<firm>/ (firms with 2+ recalls), vehicle/<make>/ and vehicle/<make>/<model>/<year>/, and pre-renders the home page."""
import os, re, datetime
from entity_common import E, slug, trunc, page, crumbs, crumbhtml, faqld, faqhtml, table, Out, region_json, load_json, save_json, fill, set_links, fdate

SITE = "Recall Tracker USA"
def d8(s):
    s = str(s or "")
    return "%s-%s-%s" % (s[:4], s[4:6], s[6:8]) if len(s) == 8 else ""
def fd(s): return fdate(d8(s)) if d8(s) else "\u2014"
CLS = {"Class I": "class-i", "Class II": "class-ii", "Class III": "class-iii"}
CLSTXT = {"Class I": "the most serious FDA class: a reasonable probability that using the product will cause serious adverse health consequences or death.",
          "Class II": "use of the product may cause temporary or medically reversible health problems, or the chance of serious harm is remote.",
          "Class III": "use of the product is not likely to cause adverse health consequences (often a labeling or manufacturing-rule violation)."}

def generate(root, cfg):
    p = os.path.join(root, "index.html"); h = open(p, encoding="utf-8").read()
    D = region_json(h, "DATA"); M = D.get("meta", {}); base = cfg["site_url"].rstrip("/")
    ret = M.get("retrieved") or datetime.date.today().isoformat()
    A = load_json(root, "data/recall-archive.json", {"fda": {}, "vehicles": {}})
    for r in D.get("fda", []):
        k = r["recall_number"]; A["fda"][k] = dict(r, first_seen=A["fda"].get(k, {}).get("first_seen", ret), last_seen=ret)
    for r in D.get("vehicles", []):
        k = "%s|%s|%s|%s" % (r["campaign"], r["make"], r["model"], r["year"]); A["vehicles"][k] = dict(r, first_seen=A["vehicles"].get(k, {}).get("first_seen", ret), last_seen=ret)
    save_json(root, "data/recall-archive.json", A)
    fda = sorted(A["fda"].values(), key=lambda r: (r.get("report_date") or "", r["recall_number"]), reverse=True)
    vrows = sorted(A["vehicles"].values(), key=lambda r: (r.get("report_date") or "", r["campaign"]), reverse=True)
    camp = {}
    for r in vrows: camp.setdefault(r["campaign"], []).append(r)
    o = Out(root, ["recall", "recalls", "company", "vehicle"])
    src = '<p class="mut" style="font-size:13px">Sources: FDA Enforcement Reports via the openFDA API and the NHTSA recall database, retrieved %s and refreshed automatically every day. Recall status can change \u2014 confirm any match with the FDA or NHTSA before acting. Information aid only, not medical or legal advice.</p>' % E(fdate(ret))
    firms = {}
    for r in fda: firms.setdefault(r["firm"], []).append(r)
    fslug = {f: slug(f, 70) for f in firms}
    def ftitle(r): return trunc(r["product"].split(";")[0].split(",")[0], 70)
    def fda_url(r): return "/recall/fda/%s/" % slug(r["recall_number"])
    def veh_url(c): return "/recall/vehicle/%s/" % slug(c)
    def mslug(r): return "/vehicle/%s/%s/%s/" % (slug(r["make"]), slug(r["model"]), r["year"])
    def fda_rows(rows): return table(["Product", "Firm", "Class", "Reported"], [['<a href="%s">%s</a>' % (fda_url(r), E(ftitle(r))), E(r["firm"]), E(r["classification"]), E(fd(r.get("report_date")))] for r in rows])
    def veh_rows(rows): return table(["Vehicle", "Component", "Campaign", "Reported"], [['<a href="%s">%s %s %s</a>' % (veh_url(r["campaign"]), r["year"], E(r["make"]), E(r["model"])), E(r["component"].replace(":", " \u203a ")), E(r["campaign"]), E(fd(r.get("report_date")))] for r in rows])
    # ---- FDA recall pages
    for r in fda:
        kind = "Food" if r["kind"] == "food" else "Drug"; cat = "food" if r["kind"] == "food" else "drugs"
        pt = ftitle(r); url = fda_url(r)
        title = trunc("%s Recall: %s (%s, %s)" % (r["firm"], pt, r["classification"], fd(r.get("report_date"))), 100)
        desc = trunc("%s %s recall %s by %s: %s. %s, %s." % (r["classification"], kind.lower(), r["recall_number"], r["firm"], r["reason"], r.get("status", ""), "reported " + fd(r.get("report_date"))), 158)
        items = [("Recalls", "/recalls/"), (kind + " recalls", "/recalls/%s/" % cat), (r["recall_number"], url)]
        faq = [("Why was %s recalled?" % pt, r["reason"]),
               ("How serious is this recall?", "The FDA classified it as %s \u2014 %s" % (r["classification"], CLSTXT.get(r["classification"], "classification pending."))),
               ("Which lots are affected?", r.get("code_info") or "See the product description and the FDA enforcement report."),
               ("Where was it distributed?", r.get("distribution") or "Not stated in the FDA report.")]
        same = [x for x in firms[r["firm"]] if x is not r][:10]
        body = (crumbhtml(items) + "<h1>%s recall: %s</h1>" % (E(r["firm"]), E(pt)) +
                '<div class="grid"><div class="st">Classification<b>%s</b></div><div class="st">Status<b>%s</b></div><div class="st">Reported<b>%s</b></div><div class="st">Recall started<b>%s</b></div></div>' % (E(r["classification"]), E(r.get("status") or "\u2014"), E(fd(r.get("report_date"))), E(fd(r.get("initiation_date")))) +
                '<div class="card"><p class="mut" style="margin:0">Reason for recall</p><p style="margin:6px 0 0;font-weight:700">%s</p></div>' % E(r["reason"]) +
                "<h2>Product</h2><p>%s</p>" % E(r["product"]) +
                table(["Detail", ""], [["Recall number", E(r["recall_number"])], ["Type", kind], ["Firm", '<a href="/company/%s/">%s</a>' % (fslug[r["firm"]], E(r["firm"])) if len(firms[r["firm"]]) > 1 else E(r["firm"])],
                                       ["Firm location", E(", ".join(x for x in [r.get("city"), r.get("state")] if x) or "\u2014")], ["Quantity", E(r.get("quantity") or "\u2014")],
                                       ["Lot / code info", E(r.get("code_info") or "\u2014")], ["Distribution", E(r.get("distribution") or "\u2014")], ["Initiated", E(r.get("voluntary") or "\u2014")]]) +
                "<h2>What to do</h2><p>Compare the lot code, UPC or expiration date on your package with the details above. If it matches, stop using it and return it to the store or dispose of it as instructed. Confirm on <a href=\"https://www.fda.gov/safety/recalls-market-withdrawals-safety-alerts\" target=\"_blank\" rel=\"noopener\">FDA.gov</a>.</p>" +
                faqhtml(faq) + (("<h2>Other recalls by %s</h2>" % E(r["firm"])) + fda_rows(same) if same else "") +
                '<p><a class="btn" href="/">Search all recalls</a> <a href="/recalls/%s/">Latest %s recalls</a></p>' % (cat, kind.lower()) + src)
        o.write(url, page(SITE, title, body, [faqld(faq), crumbs(base, items)]), desc)
    # ---- vehicle campaign pages
    for c, rs in camp.items():
        r = rs[0]; models = sorted(set("%s %s %s" % (x["year"], x["make"], x["model"]) for x in rs))
        comp = r["component"].replace(":", " \u203a "); url = veh_url(c)
        title = trunc("%s Recall %s: %s (%s)" % (", ".join(models[:3]), c, comp.split(" \u203a ")[0].title(), fd(r.get("report_date"))), 100)
        desc = trunc("NHTSA recall %s for %s: %s %s" % (c, ", ".join(models), r.get("summary", ""), r.get("consequence", "")), 158)
        items = [("Recalls", "/recalls/"), ("Vehicle recalls", "/recalls/vehicles/"), ("Campaign " + c, url)]
        faq = [("What is wrong with the vehicle?", r.get("summary") or comp), ("What is the safety risk?", r.get("consequence") or "See the NHTSA recall notice."),
               ("How is it fixed?", r.get("remedy") or "Contact a dealer; recall repairs are free."),
               ("Is it safe to drive?", "NHTSA lists this as a do-not-drive (park it) recall \u2014 do not drive the vehicle until it is repaired." if r.get("park_it") else ("NHTSA advises parking outside until repaired because of fire risk." if r.get("park_outside") else "This recall is not flagged as do-not-drive, but get the free repair done as soon as possible."))]
        body = (crumbhtml(items) + "<h1>%s recall: %s</h1>" % (E(", ".join(models)), E(comp)) +
                '<div class="grid"><div class="st">NHTSA campaign<b>%s</b></div><div class="st">Reported<b>%s</b></div><div class="st">Do not drive<b>%s</b></div><div class="st">Over-the-air fix<b>%s</b></div></div>' % (E(c), E(fd(r.get("report_date"))), "Yes" if r.get("park_it") else "No", "Yes" if r.get("ota") else "No") +
                '<div class="card"><p class="mut" style="margin:0">Summary</p><p style="margin:6px 0 0">%s</p></div>' % E(r.get("summary") or "") +
                "<h2>Safety risk</h2><p>%s</p><h2>Remedy</h2><p>%s</p>" % (E(r.get("consequence") or "\u2014"), E(r.get("remedy") or "\u2014")) +
                "<h2>Vehicles covered on this site</h2><p class=\"links\">" + " ".join('<a href="%s">%s %s %s</a>' % (mslug(x), x["year"], E(x["make"]), E(x["model"])) for x in rs) + "</p>" +
                '<p>Manufacturer: %s. Check your exact vehicle with the official <a href="https://www.nhtsa.gov/recalls" target="_blank" rel="noopener">NHTSA VIN lookup</a>.</p>' % E(r.get("manufacturer") or r["make"]) +
                faqhtml(faq) + '<p><a class="btn" href="/">Search all recalls</a> <a href="/vehicle/%s/">All %s recalls</a></p>' % (slug(r["make"]), E(r["make"])) + src)
        o.write(url, page(SITE, title, body, [faqld(faq), crumbs(base, items)]), desc)
    # ---- vehicle make and model-year pages
    makes = {}
    for r in vrows: makes.setdefault(r["make"], {}).setdefault((r["model"], r["year"]), []).append(r)
    for mk, mods in sorted(makes.items()):
        n = sum(len(v) for v in mods.values())
        for (md, yr), rs in sorted(mods.items()):
            url = "/vehicle/%s/%s/%s/" % (slug(mk), slug(md), yr); nm = "%s %s %s" % (yr, mk, md)
            pk = sum(1 for x in rs if x.get("park_it"))
            items = [("Recalls", "/recalls/"), (mk + " recalls", "/vehicle/%s/" % slug(mk)), (nm, url)]
            title = "%s Recalls: %d NHTSA Safety Recall%s (%s)" % (nm, len(rs), "" if len(rs) == 1 else "s", fdate(ret, True))
            desc = trunc("%d NHTSA safety recalls for the %s%s: %s. Updated %s." % (len(rs), nm, (", %d do-not-drive" % pk) if pk else "", "; ".join(sorted(set(x["component"].split(":")[0].title() for x in rs))[:5]), fdate(ret)), 158)
            faq = [("How many recalls does the %s have?" % nm, "NHTSA lists %d safety recall campaign%s for the %s in the data on this page (retrieved %s)%s." % (len(rs), "" if len(rs) == 1 else "s", nm, fdate(ret), (", including %d do-not-drive recall%s" % (pk, "" if pk == 1 else "s")) if pk else "")),
                   ("How do I check if my %s has an open recall?" % nm, "Enter your 17-character VIN at nhtsa.gov/recalls. Recall repairs are done free by dealers.")]
            body = (crumbhtml(items) + "<h1>%s recalls</h1>" % E(nm) + '<div class="grid"><div class="st">Recall campaigns<b>%d</b></div><div class="st">Do-not-drive<b>%d</b></div></div>' % (len(rs), pk) +
                    veh_rows(rs) + faqhtml(faq) + '<p class="links">Other %s models: ' % E(mk) + " ".join('<a href="/vehicle/%s/%s/%s/">%s %s</a>' % (slug(mk), slug(m2), y2, y2, E(m2)) for (m2, y2) in sorted(mods) if (m2, y2) != (md, yr)) + "</p>" + src)
            o.write(url, page(SITE, title, body, [faqld(faq), crumbs(base, items)]), desc)
        items = [("Recalls", "/recalls/"), (mk + " recalls", "/vehicle/%s/" % slug(mk))]
        body = (crumbhtml(items) + "<h1>%s recalls</h1><p>%d NHTSA recall campaigns across %d %s model-year%s tracked here.</p>" % (E(mk), n, len(mods), E(mk), "" if len(mods) == 1 else "s") +
                "".join("<h2><a href=\"/vehicle/%s/%s/%s/\">%s %s %s</a></h2>" % (slug(mk), slug(md), yr, yr, E(mk), E(md)) + veh_rows(rs) for (md, yr), rs in sorted(mods.items())) + src)
        o.write("/vehicle/%s/" % slug(mk), page(SITE, "%s Recalls: %d NHTSA Safety Recalls by Model and Year" % (mk, n), body, [crumbs(base, items)]),
                "%d NHTSA safety recalls for %s vehicles by model and year (%s), with what is wrong, the risk and the free fix. Updated %s." % (n, mk, ", ".join("%s %s" % (y, m) for (m, y) in sorted(mods)), fdate(ret)))
    # ---- company pages (2+ recalls)
    for f, rs in firms.items():
        if len(rs) < 2: continue
        items = [("Recalls", "/recalls/"), (f, "/company/%s/" % fslug[f])]
        c1 = sum(1 for x in rs if x["classification"] == "Class I")
        body = (crumbhtml(items) + "<h1>%s recalls</h1><p>%d FDA enforcement reports for %s%s, most recent reported %s.</p>" % (E(f), len(rs), E(f), (" (%d Class I)" % c1) if c1 else "", E(fd(rs[0].get("report_date")))) + fda_rows(rs) + src)
        o.write("/company/%s/" % fslug[f], page(SITE, trunc("%s Recalls: %d FDA Recall%s (%s)" % (f, len(rs), "s", fdate(ret, True)), 100), body, [crumbs(base, items)]),
                trunc("%d FDA recalls for %s: %s." % (len(rs), f, "; ".join(sorted(set(x["reason"] for x in rs))[:3])), 158))
    # ---- hubs
    hubs = [("food", "Food Recalls", [r for r in fda if r["kind"] == "food"], "FDA food recalls"), ("drugs", "Drug Recalls", [r for r in fda if r["kind"] == "drug"], "FDA drug recalls"),
            ("fda", "FDA Recalls", fda, "FDA food and drug recalls"), ("class-i", "Class I Recalls", [r for r in fda if r["classification"] == "Class I"], "Class I (most serious) FDA recalls"),
            ("class-ii", "Class II Recalls", [r for r in fda if r["classification"] == "Class II"], "Class II FDA recalls"), ("class-iii", "Class III Recalls", [r for r in fda if r["classification"] == "Class III"], "Class III FDA recalls")]
    for sl, nm, rs, what in hubs:
        items = [("Recalls", "/recalls/"), (nm, "/recalls/%s/" % sl)]
        extra = ("<p>%s is %s</p>" % (E(nm[:-8] if nm.startswith("Class") else ""), E(CLSTXT[nm[:-8]])) if nm.startswith("Class") else "")
        body = crumbhtml(items) + "<h1>Latest %s</h1>" % E(what) + extra + "<p>%d recalls, newest first, from FDA enforcement reports (last FDA update %s).</p>" % (len(rs), E(fdate(M.get("fda_updated") or ret))) + fda_rows(rs) + src
        o.write("/recalls/%s/" % sl, page(SITE, "Latest %s (%s) | %s" % (nm, fdate(ret, True), SITE), body, [crumbs(base, items)]),
                trunc("The latest %d %s from FDA enforcement reports: product, firm, reason, classification and what to do. Updated %s." % (len(rs), what, fdate(ret)), 158))
    for sl, nm in (("vehicles", "Vehicle Recalls"), ("nhtsa", "NHTSA Recalls")):
        items = [("Recalls", "/recalls/"), (nm, "/recalls/%s/" % sl)]
        body = (crumbhtml(items) + "<h1>%s</h1><p>%d NHTSA recall campaigns for %d popular model-years. By make: " % (E(nm), len(camp), len(set((r["make"], r["model"], r["year"]) for r in vrows))) +
                " ".join('<a href="/vehicle/%s/">%s</a>' % (slug(m), E(m)) for m in sorted(makes)) + "</p>" + veh_rows(vrows) + src)
        o.write("/recalls/%s/" % sl, page(SITE, "Latest %s by Make, Model & Year (%s)" % (nm, fdate(ret, True)), body, [crumbs(base, items)]),
                trunc("%d NHTSA vehicle safety recalls for popular cars, trucks and SUVs: what is wrong, the risk and the free fix. Updated %s." % (len(camp), fdate(ret)), 158))
    big = sorted([f for f in firms if len(firms[f]) > 1], key=lambda f: -len(firms[f]))
    body = ("<h1>All recalls</h1><p>FDA food and drug recalls and NHTSA vehicle recalls, refreshed daily.</p><p class=\"links\">" +
            " ".join('<a href="/recalls/%s/">%s</a>' % (s, n) for s, n in [("food", "Food"), ("drugs", "Drugs"), ("vehicles", "Vehicles"), ("class-i", "Class I"), ("class-ii", "Class II"), ("class-iii", "Class III"), ("fda", "All FDA"), ("nhtsa", "All NHTSA")]) + "</p>" +
            "<h2>Vehicle makes</h2><p class=\"links\">" + " ".join('<a href="/vehicle/%s/">%s</a>' % (slug(m), E(m)) for m in sorted(makes)) + "</p>" +
            "<h2>Companies with multiple recalls</h2><p class=\"links\">" + " ".join('<a href="/company/%s/">%s (%d)</a>' % (fslug[f], E(f), len(firms[f])) for f in big) + "</p>" +
            "<h2>Newest FDA recalls</h2>" + fda_rows(fda[:30]) + "<h2>Newest vehicle recalls</h2>" + veh_rows(vrows[:20]) + src)
    o.write("/recalls/", page(SITE, "All Recalls: Latest FDA Food, Drug & Vehicle Recalls (%s)" % fdate(ret, True), body, [crumbs(base, [("Recalls", "/recalls/")])]),
            "Browse the latest FDA food and drug recalls and NHTSA vehicle recalls by category, severity, company, make and model. Updated %s." % fdate(ret))
    prerender_home(p, h, D, fda, vrows, makes, big, fslug, fda_url, veh_url, ftitle)
    return o.pages

def prerender_home(p, h, D, fda, vrows, makes, big, fslug, fda_url, veh_url, ftitle):
    M = D.get("meta", {}); cur = D.get("fda", []); vs = D.get("vehicles", [])
    h = fill(h, "stat-fda", str(len(cur))); h = fill(h, "stat-class1", str(sum(1 for r in cur if r["classification"] == "Class I")))
    h = fill(h, "stat-veh", str(len(vs))); h = fill(h, "stat-models", str(len(set((r["make"], r["model"], r["year"]) for r in vs))))
    if M: h = fill(h, "asof", "Data as of %s &middot; FDA Enforcement Reports via openFDA (last updated %s) &middot; NHTSA recall database" % (fdate(M.get("retrieved")), fdate(M.get("fda_updated"))))
    items = sorted([("f", r.get("report_date") or "", r) for r in cur] + [("v", r.get("report_date") or "", r) for r in vs], key=lambda x: x[1], reverse=True)[:25]
    cards = []
    for t, d, r in items:
        if t == "f": cards.append('<article class="card"><h3><a href="%s">%s</a></h3><p>%s \u00b7 %s \u00b7 %s</p><p>%s</p></article>' % (fda_url(r), E(r["firm"] + ": " + ftitle(r)), E(r["classification"]), "Food" if r["kind"] == "food" else "Drug", fd(d), E(r["reason"])))
        else: cards.append('<article class="card"><h3><a href="%s">%s %s %s: %s</a></h3><p>NHTSA campaign %s \u00b7 %s</p><p>%s</p></article>' % (veh_url(r["campaign"]), r["year"], E(r["make"]), E(r["model"]), E(r["component"].replace(":", " \u203a ")), E(r["campaign"]), fd(d), E(trunc(r.get("summary"), 220))))
    h = fill(h, "results", "".join(cards))
    links = ('<section class="panel" aria-label="Browse recalls"><h2>Browse recalls</h2><p>' +
             " \u00b7 ".join('<a href="/recalls/%s/">%s</a>' % (s, n) for s, n in [("food", "Food recalls"), ("drugs", "Drug recalls"), ("vehicles", "Vehicle recalls"), ("class-i", "Class I recalls"), ("fda", "All FDA recalls"), ("nhtsa", "All NHTSA recalls")]) + "</p><p>" +
             " \u00b7 ".join('<a href="/vehicle/%s/">%s recalls</a>' % (slug(m), E(m)) for m in sorted(makes)) + "</p><p>" +
             " \u00b7 ".join('<a href="/vehicle/%s/%s/%s/">%s %s %s</a>' % (slug(m), slug(md), y, y, E(m), E(md)) for m in sorted(makes) for (md, y) in sorted(makes[m])) + "</p><p>" +
             " \u00b7 ".join('<a href="/company/%s/">%s</a>' % (fslug[f], E(f)) for f in big[:20]) + '</p><p><a href="/recalls/">All recall pages</a></p></section>')
    h = set_links(h, links, "\n  <h2>What the FDA classes mean</h2>")
    open(p, "w", encoding="utf-8").write(h)
