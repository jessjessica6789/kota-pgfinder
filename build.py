#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build.py - Kota PG & Hostel Finder static site generator.

Reads data.csv (10,000 rows) and writes a static site into dist/ locked to
https://kota-pgfinder.cv  (standard library only).

Expected data.csv columns (aliases in brackets are also accepted):
  slug, name [pg_name,title], locality [area], pincode, price_min [min_price],
  price_max [max_price], landmark, turnaround, service [category,type],
  locality_slug (optional - generated from locality if missing)
Missing optional columns fall back to sensible defaults.

Usage:  python build.py
"""
import csv
import os
import json
import html
import datetime
from collections import defaultdict, OrderedDict

# ----------------------------------------------------------------------------
# LOCKED CONFIGURATION
# ----------------------------------------------------------------------------
SITE_URL = "https://kota-pgfinder.cv"
GOOGLE_VERIFICATION_TAG = '<meta name="google-site-verification" content="yIjmIL7VyWv1AfncLgDC-C9HbVwCG0ZxlBsvd3A3eLY" />'          # NO trailing slash
SITE_NAME = "Kota PG & Hostel Finder – Verified Hostels, PG & Rooms Index"
SITE_SHORT = "Kota PG & Hostel Finder"
CITY_NAME = "Kota"
STATE_NAME = "Rajasthan"
DEFAULT_PHONE = "919827060887"                         # WhatsApp + calls (+91 98270 60887)
VIP_COUPON = "VIP150KOTA"
RENT_RANGE_TEXT = "₹3,500 to ₹24,000 / month"

DATA_FILE = "data.csv"
OUT_DIR = "dist"
SITEMAP_FILES = 4                                      # sitemap-1.xml ... sitemap-4.xml

# Sister portals shown on the homepage: [("Name", "https://url/"), ...]
SISTER_PORTALS = []

TODAY = datetime.date.today()
TODAY_ISO = TODAY.isoformat()
TODAY_HUMAN = TODAY.strftime("%d %B %Y")

SPONSORS_JS = """/* Area-Exclusive Sponsor overrides - edit this file only (no rebuild needed).
   Key = locality slug. Phone = country code + number, digits only.
   Example:
   window.SPONSORS = {
     "rajeev-gandhi-nagar": {name: "Shree Ram Boys PG", phone: "919999999999"}
   };
*/
window.SPONSORS = {};
"""


# ----------------------------------------------------------------------------
# HELPERS
# ----------------------------------------------------------------------------
def h(s):
    return html.escape(str(s), quote=True)


def slugify(text):
    out, dash = [], False
    for ch in str(text).lower():
        if ch.isalnum():
            out.append(ch)
            dash = False
        elif not dash and out:
            out.append("-")
            dash = True
    return "".join(out).strip("-")


def to_int(v, default):
    try:
        return int(float(str(v).replace(",", "").replace("₹", "").strip()))
    except (ValueError, TypeError):
        return default


def get(row, keys, default=""):
    for k in keys:
        v = row.get(k)
        if v is not None and str(v).strip() != "":
            return str(v).strip()
    return default


def inr(n):
    return "₹{:,}".format(n)


def page_url(slug):
    return "{}/{}/".format(SITE_URL, slug)


def write(path, content):
    d = os.path.dirname(path)
    if d:
        os.makedirs(d, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)


def clean_dir(path):
    if not os.path.isdir(path):
        return
    for root, dirs, files in os.walk(path, topdown=False):
        for fn in files:
            os.remove(os.path.join(root, fn))
        for dn in dirs:
            os.rmdir(os.path.join(root, dn))


def jsonld(obj):
    return ('<script type="application/ld+json">'
            + json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
            + "</script>")


# ----------------------------------------------------------------------------
# SHARED ASSETS (kept external so every HTML file stays light)
# ----------------------------------------------------------------------------
CSS = """
*{box-sizing:border-box}body{margin:0;font:16px/1.55 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;color:#1c2430;background:#f6f8fb;padding-bottom:70px}
a{color:#0b5fd7}.w{max-width:860px;margin:0 auto;padding:0 14px}
header.top{background:#0b2a55;color:#fff;padding:10px 0}header.top a{color:#fff;text-decoration:none;font-weight:700}
.bc{font-size:13px;margin:12px 0;color:#5a6676}.bc a{text-decoration:none}
h1{font-size:24px;line-height:1.25;margin:6px 0}h2{font-size:19px;margin:0 0 8px}
.badge{display:inline-block;background:#e3f6ea;color:#127a3b;border-radius:99px;padding:3px 10px;font-size:12px;font-weight:600;margin:2px 4px 2px 0}
.card{background:#fff;border:1px solid #e1e6ee;border-radius:12px;padding:14px;margin:14px 0}
.qa{border-left:5px solid #0b5fd7;background:#eef4ff}
.row{display:flex;flex-wrap:wrap;gap:8px;margin:8px 0}
.opt,.btn{border:1px solid #b9c5d8;background:#fff;border-radius:10px;padding:10px 12px;font:inherit;cursor:pointer}
.opt.on{background:#0b5fd7;color:#fff;border-color:#0b5fd7}
.btn{display:inline-block;text-decoration:none;text-align:center;font-weight:700;background:#16a34a;color:#fff;border-color:#16a34a}
.btn.alt{background:#0b5fd7;border-color:#0b5fd7}.btn.warn{background:#d97706;border-color:#d97706}
label{display:block;font-weight:600;margin:10px 0 4px}input[type=range]{width:100%}select,input[type=search]{width:100%;padding:10px;border:1px solid #b9c5d8;border-radius:10px;font:inherit}
.tot{font-size:22px;font-weight:800;color:#0b2a55}.mut{color:#5a6676;font-size:13px}
.b2b{background:#fff7e6;border:2px dashed #d97706}
table{width:100%;border-collapse:collapse;font-size:14px}th,td{border:1px solid #e1e6ee;padding:8px;text-align:left}th{background:#f0f3f8}
.cp{display:none;background:#e3f6ea;border:2px dashed #16a34a;border-radius:10px;padding:10px;margin-top:10px;font-weight:700}
ul.l{padding-left:18px;margin:6px 0}ul.l li{margin:4px 0}ul.g{list-style:none;padding:0;margin:0;columns:2;column-gap:14px}ul.g li{break-inside:avoid;margin:5px 0;font-size:14px}
.stick{position:fixed;left:0;right:0;bottom:0;display:flex;gap:8px;padding:8px;background:#fff;border-top:1px solid #d5dbe6;z-index:9}
.stick a{flex:1;padding:12px;border-radius:10px;text-align:center;font-weight:700;text-decoration:none;color:#fff}
.stick .c{background:#0b5fd7}.stick .wa{background:#16a34a}
#res{list-style:none;padding:0;margin:6px 0}#res li a{display:block;padding:8px 10px;background:#fff;border:1px solid #e1e6ee;margin-top:4px;border-radius:8px;text-decoration:none}
footer{font-size:13px;color:#5a6676;padding:18px 0 30px}
@media(min-width:700px){ul.g{columns:3}body{padding-bottom:0}.stick{display:none}}
"""

APP_JS = r"""(function(){
var d=document,B=d.body;
function q(s){return d.querySelector(s)}function qa(s){return d.querySelectorAll(s)}
var DEF=B.getAttribute('data-phone'),COUPON=B.getAttribute('data-coupon');
var S=(window.SPONSORS||{})[B.getAttribute('data-locslug')]||null;
var PHONE=(S&&S.phone)?String(S.phone).replace(/\D/g,''):DEF;
var coupon=false,gender='',when='',quote='';
var M=['January','February','March','April','May','June','July','August','September','October','November','December'];
var n=new Date(),ds=('0'+n.getDate()).slice(-2)+' '+M[n.getMonth()]+' '+n.getFullYear();
qa('.js-date').forEach(function(e){e.textContent=ds});
function wa(msg,phone){if(coupon)msg+='\nCoupon: '+COUPON+' (Zero Brokerage + Rs.500 first-month discount)';
return 'https://wa.me/'+(phone||PHONE)+'?text='+encodeURIComponent(msg)}
var NAME=B.getAttribute('data-name')||'',LOC=B.getAttribute('data-loc')||'',URL=location.href;
function refresh(){
 qa('.js-wa').forEach(function(a){a.href=wa('Hi, I saw '+NAME+' ('+LOC+', Kota) on '+URL+'. Is a room available?')});
 qa('.js-call').forEach(function(a){a.href='tel:+'+PHONE});
 var g=q('#lead-go');
 if(g){var m='Hi, I am looking for a '+(gender||'PG/Hostel')+' in '+LOC+', Kota. Move-in: '+(when||'flexible')+'. Ref: '+URL;g.href=wa(m)}
 var c=q('#calc-wa');if(c&&quote){c.href=wa(quote)}
}
if(S){qa('.js-b2b').forEach(function(e){e.style.display='none'});
 qa('.js-spon').forEach(function(e){e.style.display='block';var t=e.querySelector('b');if(t)t.textContent=S.name||''})}
qa('[data-g]').forEach(function(b){b.onclick=function(){qa('[data-g]').forEach(function(x){x.classList.remove('on')});b.classList.add('on');gender=b.getAttribute('data-g');refresh()}});
qa('[data-t]').forEach(function(b){b.onclick=function(){qa('[data-t]').forEach(function(x){x.classList.remove('on')});b.classList.add('on');when=b.getAttribute('data-t');refresh()}});
var R=q('#rent');
if(R){
 var SH={single:1.4,double:1,triple:0.85},FOOD=3000;
 function fmt(v){return '\u20B9'+Math.round(v).toLocaleString('en-IN')}
 function calc(){
  var base=+R.value,sh=q('#share').value,food=q('#food').checked;
  var rent=Math.round(base*SH[sh]/100)*100+(food?FOOD:0),dep=rent;
  var disc=coupon?500:0,tot=rent+dep-disc;
  q('#o-base').textContent=fmt(base);q('#o-rent').textContent=fmt(rent);q('#o-dep').textContent=fmt(dep);
  q('#o-disc').textContent=disc?'- '+fmt(disc):'-';q('#o-tot').textContent=fmt(tot);
  quote='Hi, rent quote for '+NAME+' ('+LOC+', Kota): '+sh+' sharing'+(food?' with food':'')+', rent '+fmt(rent)+'/month, deposit '+fmt(dep)+(disc?', coupon -'+fmt(disc):'')+'. Total move-in '+fmt(tot)+'. Is this available?';
  refresh();
 }
 ['input','change'].forEach(function(ev){R.addEventListener(ev,calc);q('#share').addEventListener(ev,calc);q('#food').addEventListener(ev,calc)});
 calc();
}
var sb=q('#share-btn');
if(sb){sb.onclick=function(){
 var t='Kota PG & Hostel rate guide - direct owner rooms, zero brokerage: '+URL;
 window.open('https://wa.me/?text='+encodeURIComponent(t),'_blank');
 sb.disabled=true;sb.textContent='Unlocking your coupon...';
 setTimeout(function(){coupon=true;var c=q('#cp');c.style.display='block';c.innerHTML='Unlocked: <span>'+COUPON+'</span> - Zero Brokerage + \u20B9500 First-Month Discount (auto-added to your WhatsApp enquiry)';sb.textContent='Coupon unlocked';if(R)R.dispatchEvent(new Event('change'));refresh()},2500)}}
var qi=q('#q'),res=q('#res'),idx=null;
if(qi){
 function load(cb){if(idx)return cb();fetch('/assets/search.json').then(function(r){return r.json()}).then(function(j){idx=j;cb()}).catch(function(){idx=[];cb()})}
 qi.addEventListener('input',function(){
  var v=qi.value.trim().toLowerCase();res.innerHTML='';if(v.length<2)return;
  load(function(){var k=0;for(var i=0;i<idx.length&&k<8;i++){var e=idx[i];
   if((e[0]+' '+e[2]+' '+e[3]).toLowerCase().indexOf(v)>-1){k++;var li=d.createElement('li'),a=d.createElement('a');a.href='/'+e[1]+'/';a.textContent=e[0]+' - '+e[2]+' ('+e[3]+')';li.appendChild(a);res.appendChild(li)}}
   if(!k){res.innerHTML='<li><a href="#localities">No match - browse all localities below</a></li>'}})})}
refresh();
})();
"""


# ----------------------------------------------------------------------------
# PAGE SHELL
# ----------------------------------------------------------------------------
def shell(title, desc, canonical, body, schemas, body_attrs="", robots="index,follow"):
    return (
        '<!DOCTYPE html>\n<html lang="en-IN"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        "<title>{t}</title>"
        '<meta name="description" content="{d}">'
        '<meta name="robots" content="{rb}">'
        '<link rel="canonical" href="{c}" />'
        '<meta property="og:type" content="website">'
        '<meta property="og:site_name" content="{sn}">'
        '<meta property="og:title" content="{t}">'
        '<meta property="og:description" content="{d}">'
        '<meta property="og:url" content="{c}">'
        '<meta property="og:locale" content="en_IN">'
        '<meta name="twitter:card" content="summary">'
        '<link rel="stylesheet" href="/assets/app.css">'
        "{s}</head><body {ba}>"
        '<header class="top"><div class="w"><a href="/">{sh}</a></div></header>'
        '<main class="w">{b}</main>'
        '<footer class="w"><div>© {y} {sh} · {st}. Listings are community-submitted; always inspect a room before paying.</div>'
        '<div><a href="/">Home</a> · <a class="js-call" href="tel:+{p}">Call +91 98270 60887</a></div></footer>'
        '<div class="stick"><a class="c js-call" href="tel:+{p}">📞 Call Now</a>'
        '<a class="wa js-wa" href="https://wa.me/{p}">💬 WhatsApp</a></div>'
        '<script src="/assets/sponsors.js"></script><script src="/assets/app.js" defer></script>'
        "</body></html>"
    ).format(
        t=h(title), d=h(desc), c=h(canonical), rb=robots, sn=h(SITE_NAME),
        s="".join(schemas), ba=body_attrs, sh=h(SITE_SHORT), b=body,
        y=TODAY.year, st=h(STATE_NAME), p=DEFAULT_PHONE,
    )


def breadcrumb_html(items):
    parts = []
    for label, url in items:
        parts.append('<a href="{}">{}</a>'.format(h(url), h(label)) if url else "<span>{}</span>".format(h(label)))
    return '<nav class="bc" aria-label="Breadcrumb">' + " › ".join(parts) + "</nav>"


def breadcrumb_ld(items):
    return jsonld({
        "@context": "https://schema.org", "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": label,
             **({"item": SITE_URL + url} if url else {})}
            for i, (label, url) in enumerate(items)
        ],
    })


# ----------------------------------------------------------------------------
# LANDING PAGE
# ----------------------------------------------------------------------------
def build_landing(r, same_loc, nearby):
    name, loc, pin = r["name"], r["locality"], r["pincode"]
    pmin, pmax = r["price_min"], r["price_max"]
    service, landmark, turn = r["service"], r["landmark"], r["turnaround"]
    url = page_url(r["slug"])
    title = "{} – {} in {}, Kota | {}–{}".format(name, service, loc, inr(pmin), inr(pmax))
    desc = ("{} in {}, {} ({}): {} rent {} to {}/month near {}. Zero brokerage, direct owner on WhatsApp. Updated {}."
            .format(name, loc, CITY_NAME, pin, service, inr(pmin), inr(pmax), landmark, TODAY_HUMAN))

    crumbs = [("Home", "/"), (loc, "/{}/".format(r["locality_slug"])), (service, None)]

    faq = [
        ("What is the rent of {} in {}, Kota?".format(name, loc),
         "Rent starts from {} and goes up to {} per month depending on sharing type and food inclusion.".format(inr(pmin), inr(pmax))),
        ("Is there any brokerage?",
         "No. You contact the owner directly on WhatsApp, so brokerage is zero."),
        ("What should parents check before booking?",
         "Police verification and ID of the owner, a written mess and refund policy, and a physical or video room inspection."),
    ]
    schemas = [
        jsonld({"@context": "https://schema.org", "@type": "FAQPage",
                "mainEntity": [{"@type": "Question", "name": q,
                                "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}),
        jsonld({"@context": "https://schema.org", "@type": "LocalBusiness", "name": name,
                "url": url, "telephone": "+" + DEFAULT_PHONE,
                "description": desc, "priceRange": "{}-{}".format(inr(pmin), inr(pmax)),
                "address": {"@type": "PostalAddress", "streetAddress": landmark,
                            "addressLocality": loc + ", " + CITY_NAME,
                            "addressRegion": STATE_NAME, "postalCode": pin, "addressCountry": "IN"}}),
        breadcrumb_ld([("Home", "/"), (loc, "/{}/".format(r["locality_slug"])), (name, "/{}/".format(r["slug"]))]),
    ]

    mid = (pmin + pmax) // 2 // 100 * 100
    if pmax <= pmin:
        pmax = pmin + 1000

    same_html = "".join('<li><a href="/{}/">{}</a> – {}</li>'.format(h(x["slug"]), h(x["name"]), h(x["service"])) for x in same_loc)
    near_html = "".join('<li><a href="/{}/">{}</a> – {}</li>'.format(h(x["slug"]), h(x["name"]), h(x["locality"])) for x in nearby)

    body = (
        breadcrumb_html(crumbs)
        + "<h1>{n} – {sv} in {l}, Kota</h1>"
        '<span class="badge">✔ Verified listing</span><span class="badge">Updated: <span class="js-date">{td}</span></span>'
        '<span class="badge">Zero brokerage</span>'

        '<section class="card qa"><h2>Quick Answer</h2>'
        "<p><b>{n}</b> in <b>{l}</b> ({pin}) offers {sv} from <b>{pr}</b> per month, near <b>{lm}</b>. "
        "Contact the owner directly – <b>zero brokerage</b>, typical response: <b>{tu}</b>.</p>"
        '<ul class="l"><li>Price range: {pr} / month</li><li>Landmark: {lm}</li><li>Pincode: {pin}</li>'
        "<li>Turnaround: {tu}</li><li>Direct owner · Zero brokerage</li></ul></section>"

        '<section class="card js-spon" style="display:none"><h2>Sponsored Owner</h2>'
        "<p>Official partner for {l}: <b></b> – contact directly via the buttons below.</p></section>"

        '<section class="card"><h2>Live PG Rent &amp; Deposit Calculator</h2>'
        '<label for="rent">Monthly rent (double sharing base): <b id="o-base"></b></label>'
        '<input type="range" id="rent" min="{pmin}" max="{pmax}" step="100" value="{mid}">'
        '<label for="share">Sharing type</label>'
        '<select id="share"><option value="single">Single</option><option value="double" selected>Double</option><option value="triple">Triple</option></select>'
        '<label><input type="checkbox" id="food"> Food / mess included (+₹3,000)</label>'
        '<table><tr><td>Monthly rent</td><td id="o-rent"></td></tr><tr><td>Security deposit (1 month)</td><td id="o-dep"></td></tr>'
        '<tr><td>Coupon discount</td><td id="o-disc">-</td></tr></table>'
        '<p>First-month move-in cost: <span class="tot" id="o-tot"></span></p>'
        '<p class="mut">Estimate only – final rent and deposit are set by the owner.</p>'
        '<a class="btn" id="calc-wa" href="https://wa.me/{p}">Send Calculated Rent Quote on WhatsApp</a></section>'

        '<section class="card"><h2>Get Owner Details on WhatsApp</h2>'
        "<b>Step 1: Who is it for?</b>"
        '<div class="row"><button class="opt" data-g="Boys PG">Boys PG</button><button class="opt" data-g="Girls Hostel">Girls Hostel</button>'
        '<button class="opt" data-g="Co-Living">Co-Living</button><button class="opt" data-g="1RK Flat">1RK Flat</button></div>'
        "<b>Step 2: Move-in time</b>"
        '<div class="row"><button class="opt" data-t="Immediate">Immediate</button><button class="opt" data-t="This Week">This Week</button>'
        '<button class="opt" data-t="Next Month">Next Month</button></div>'
        '<a class="btn" id="lead-go" href="https://wa.me/{p}">Send Enquiry on WhatsApp</a></section>'

        '<section class="card b2b js-b2b"><h2>🏠 Hostel / PG Owner in {l}?</h2>'
        "<p>⚠ ONLY 1 EXCLUSIVE SPOT LEFT FOR {l} — {l} ke saare 200 pages ka monopoly aapke naam. "
        "Direct student &amp; parent leads seedha WhatsApp par, zero commission.</p>"
        '<a class="btn warn" href="https://wa.me/{p}?text={claim}">Claim {l} Exclusive Spot</a></section>'

        '<section class="card"><h2>Direct Owner vs Broker</h2>'
        "<table><tr><th>Check</th><th>Direct Owner</th><th>Broker</th></tr>"
        "<tr><td>Brokerage</td><td>Zero</td><td>Usually 1 month rent</td></tr>"
        "<tr><td>Food hygiene</td><td>Ask owner &amp; inspect kitchen</td><td>Often unknown</td></tr>"
        "<tr><td>Owner verification</td><td>Meet &amp; verify ID</td><td>Middle-man only</td></tr></table>"
        '<h2 style="margin-top:12px">3-Point Parent Safety Checklist</h2>'
        '<ol class="l"><li>Police verification &amp; ID of owner / warden</li><li>Written mess &amp; refund policy</li>'
        "<li>Physical or video room inspection before payment</li></ol></section>"

        '<section class="card"><h2>🎁 Unlock Viral Coupon</h2>'
        "<p>Share this Kota PG rate guide in your WhatsApp groups to unlock <b>{cp}</b> – Zero Brokerage + ₹500 First-Month Discount.</p>"
        '<button class="btn alt" id="share-btn">Share on WhatsApp Groups to Unlock</button>'
        '<div class="cp" id="cp"></div></section>'

        '<section class="card"><h2>More Hostels &amp; PGs in and around {l}</h2>'
        '<b>In {l}</b><ul class="l">{same}</ul><b>Nearby areas</b><ul class="l">{near}</ul>'
        '<p><a href="/{ls}/">All {l} hostels &amp; PGs</a> · <a href="/pincode-{pin}/">All PGs in pincode {pin}</a></p></section>'
    ).format(
        n=h(name), sv=h(service), l=h(loc), pin=h(pin), pr="{} – {}".format(inr(pmin), inr(pmax)),
        lm=h(landmark), tu=h(turn), td=TODAY_HUMAN, pmin=pmin, pmax=pmax, mid=mid, p=DEFAULT_PHONE,
        claim=("Hi, I own a hostel/PG in {} Kota and want the exclusive sponsor spot.".format(loc)
               .replace(" ", "%20").replace("&", "%26")),
        cp=VIP_COUPON, same=same_html, near=near_html, ls=h(r["locality_slug"]),
    )

    attrs = 'data-phone="{}" data-coupon="{}" data-name="{}" data-loc="{}" data-locslug="{}"'.format(
        DEFAULT_PHONE, VIP_COUPON, h(name), h(loc), h(r["locality_slug"]))
    return shell(title, desc, url, body, schemas, attrs)


# ----------------------------------------------------------------------------
# HUB PAGES
# ----------------------------------------------------------------------------
def build_hub(kind, key, label, rows, canonical, others):
    title = "{} in {} – {} Hostels, PG & Rooms ({} listings)".format(
        label if kind == "loc" else "PG & Hostels in pincode " + key, CITY_NAME, CITY_NAME, len(rows)) \
        if kind == "pin" else "Hostels & PG in {}, {} – {} Verified Listings".format(label, CITY_NAME, len(rows))
    desc = "Browse {} PG, hostel and room listings in {}, {} ({}). Direct owners, zero brokerage, WhatsApp enquiry. Updated {}.".format(
        len(rows), label if kind == "loc" else "pincode " + key, CITY_NAME, RENT_RANGE_TEXT, TODAY_HUMAN)
    crumbs = [("Home", "/"), (label if kind == "loc" else "Pincode " + key, None)]
    ld = [breadcrumb_ld([("Home", "/"), (label if kind == "loc" else "Pincode " + key, canonical.replace(SITE_URL, ""))]),
          jsonld({"@context": "https://schema.org", "@type": "CollectionPage", "name": title, "url": canonical})]
    items = "".join('<li><a href="/{}/">{}</a> – {} ({}–{})</li>'.format(
        h(x["slug"]), h(x["name"]), h(x["service"]), inr(x["price_min"]), inr(x["price_max"])) for x in rows)
    oth = "".join('<li><a href="{}">{}</a></li>'.format(h(u), h(t)) for t, u in others)
    body = (breadcrumb_html(crumbs)
            + "<h1>{}</h1>".format(h(title))
            + '<span class="badge">Updated: <span class="js-date">{}</span></span><span class="badge">{} listings</span>'.format(TODAY_HUMAN, len(rows))
            + '<section class="card"><p>Compare {} options in {}. Tap any listing to calculate move-in cost and message the owner on WhatsApp.</p></section>'.format(
                len(rows), h(label if kind == "loc" else "pincode " + key))
            + '<section class="card"><h2>All listings</h2><ul class="g">{}</ul></section>'.format(items)
            + '<section class="card"><h2>Other areas</h2><ul class="g">{}</ul></section>'.format(oth))
    attrs = 'data-phone="{}" data-coupon="{}" data-name="{}" data-loc="{}" data-locslug="{}"'.format(
        DEFAULT_PHONE, VIP_COUPON, h(SITE_SHORT), h(label if kind == "loc" else CITY_NAME),
        h(rows[0]["locality_slug"]) if kind == "loc" else "")
    return shell(title, desc, canonical, body, ld, attrs)


def build_home(localities, pincodes, categories, total):
    title = SITE_NAME
    desc = ("Find verified PG, hostels and rooms in Kota, Rajasthan: {} listings across {} localities. Rent {}. "
            "Direct owner, zero brokerage, WhatsApp enquiry.").format(total, len(localities), RENT_RANGE_TEXT)
    ld = [jsonld({"@context": "https://schema.org", "@type": "WebSite", "name": SITE_NAME, "url": SITE_URL + "/"}),
          jsonld({"@context": "https://schema.org", "@type": "Organization", "name": SITE_SHORT, "url": SITE_URL + "/",
                  "contactPoint": {"@type": "ContactPoint", "telephone": "+" + DEFAULT_PHONE, "contactType": "customer service"}})]
    loc_html = "".join('<li><a href="/{}/">{}</a> ({})</li>'.format(h(s), h(n), len(rs)) for s, n, rs in localities)
    pin_html = "".join('<li><a href="/pincode-{0}/">Pincode {0}</a> ({1})</li>'.format(h(p), len(rs)) for p, rs in pincodes)
    cat_html = "".join('<span class="badge">{} ({})</span>'.format(h(c), n) for c, n in categories)
    sis = ""
    if SISTER_PORTALS:
        sis = '<section class="card"><h2>Sister Portals</h2><ul class="g">{}</ul></section>'.format(
            "".join('<li><a href="{}" rel="noopener">{}</a></li>'.format(h(u), h(t)) for t, u in SISTER_PORTALS))
    body = (
        "<h1>Kota PG, Hostel &amp; Room Finder</h1>"
        '<span class="badge">✔ Verified listings</span><span class="badge">Updated: <span class="js-date">{td}</span></span>'
        '<section class="card qa"><h2>Quick Answer</h2><p>PG and hostel rent in Kota ranges from <b>{rr}</b>. '
        "Browse {tot} listings across {nl} localities and contact owners directly – zero brokerage.</p></section>"
        '<section class="card"><h2>Search locality or hostel</h2>'
        '<input type="search" id="q" placeholder="Try: Rajeev Gandhi Nagar, Boys PG, Landmark City…" autocomplete="off">'
        '<ul id="res"></ul></section>'
        '<section class="card"><h2>Top PG Categories</h2>{cat}</section>'
        '<section class="card" id="localities"><h2>{nl} Locality Hubs</h2><ul class="g">{loc}</ul></section>'
        '<section class="card"><h2>{npn} Pincode Hubs</h2><ul class="g">{pin}</ul></section>'
        "{sis}"
        '<section class="card"><h2>Hostel / PG owner?</h2><p>List your property and get direct student &amp; parent leads on WhatsApp.</p>'
        '<a class="btn warn" href="https://wa.me/{p}?text=Hi%2C%20I%20want%20to%20list%20my%20Kota%20PG%2FHostel">Contact Us on WhatsApp</a></section>'
    ).format(td=TODAY_HUMAN, rr=RENT_RANGE_TEXT, tot=total, nl=len(localities), npn=len(pincodes),
             cat=cat_html, loc=loc_html, pin=pin_html, sis=sis, p=DEFAULT_PHONE)
    attrs = 'data-phone="{}" data-coupon="{}" data-name="{}" data-loc="{}" data-locslug=""'.format(
        DEFAULT_PHONE, VIP_COUPON, h(SITE_SHORT), CITY_NAME)
    return shell(title, desc, SITE_URL + "/", body, ld, attrs)


# ----------------------------------------------------------------------------
# MAIN
# ----------------------------------------------------------------------------
def load_rows():
    rows, used = [], set()
    with open(DATA_FILE, newline="", encoding="utf-8-sig") as f:
        for i, raw in enumerate(csv.DictReader(f), start=1):
            row = {(k or "").strip().lower(): v for k, v in raw.items()}
            loc = get(row, ["locality", "area"], "Kota")
            name = get(row, ["name", "pg_name", "title"], "PG {}".format(i))
            service = get(row, ["service", "category", "type"], "PG & Hostel")
            slug = slugify(get(row, ["slug"], "")) or slugify("{} {} {}".format(name, loc, i))
            if slug in used:
                slug = "{}-{}".format(slug, i)
            used.add(slug)
            pmin = to_int(get(row, ["price_min", "min_price"], ""), 3500)
            pmax = to_int(get(row, ["price_max", "max_price"], ""), 24000)
            if pmax < pmin:
                pmin, pmax = pmax, pmin
            rows.append({
                "slug": slug, "name": name, "locality": loc,
                "locality_slug": slugify(get(row, ["locality_slug"], "")) or slugify(loc),
                "pincode": get(row, ["pincode", "pin", "zip"], "324005"),
                "price_min": pmin, "price_max": pmax,
                "landmark": get(row, ["landmark"], loc),
                "turnaround": get(row, ["turnaround"], "Same day"),
                "service": service,
            })
    return rows


def main():
    rows = load_rows()
    if not rows:
        raise SystemExit("data.csv has no rows")
    clean_dir(OUT_DIR)

    by_loc, by_pin = OrderedDict(), OrderedDict()
    loc_names = {}
    for r in rows:
        by_loc.setdefault(r["locality_slug"], []).append(r)
        by_pin.setdefault(r["pincode"], []).append(r)
        loc_names[r["locality_slug"]] = r["locality"]
    loc_keys = sorted(by_loc)
    pin_keys = sorted(by_pin)
    reserved = set(loc_keys) | {"pincode-" + p for p in pin_keys} | {"assets"}
    clash = [r["slug"] for r in rows if r["slug"] in reserved]
    if clash:
        raise SystemExit("Slug collides with a hub/asset path: {}".format(clash[:5]))

    # assets
    write(os.path.join(OUT_DIR, "assets", "app.css"), CSS.strip())
    write(os.path.join(OUT_DIR, "assets", "app.js"), APP_JS)
    write(os.path.join(OUT_DIR, "assets", "sponsors.js"), SPONSORS_JS)
    write(os.path.join(OUT_DIR, "assets", "search.json"),
          json.dumps([[r["name"], r["slug"], r["locality"], r["service"]] for r in rows],
                     ensure_ascii=False, separators=(",", ":")))

    # landing pages
    nk = len(loc_keys)
    for ls in loc_keys:
        group = by_loc[ls]
        li = loc_keys.index(ls)
        neighbours = [loc_keys[(li + d) % nk] for d in (1, -1, 2, -2) if nk > 1]
        for pos, r in enumerate(group):
            same = [group[(pos + d) % len(group)] for d in (1, 2, 3, 4)] if len(group) > 1 else []
            seen, same_u = {r["slug"]}, []
            for x in same:
                if x["slug"] not in seen:
                    seen.add(x["slug"])
                    same_u.append(x)
            near, seen_n = [], set()
            for nb in neighbours:
                if nb == ls or nb in seen_n:
                    continue
                seen_n.add(nb)
                g = by_loc[nb]
                near.append(g[pos % len(g)])
            write(os.path.join(OUT_DIR, r["slug"], "index.html"), build_landing(r, same_u, near[:4]))

    # locality hubs
    loc_links = [(loc_names[k], "/{}/".format(k)) for k in loc_keys]
    for k in loc_keys:
        others = [x for x in loc_links if x[1] != "/{}/".format(k)]
        write(os.path.join(OUT_DIR, k, "index.html"),
              build_hub("loc", k, loc_names[k], by_loc[k], page_url(k), others))

    # pincode hubs
    pin_links = [("Pincode " + p, "/pincode-{}/".format(p)) for p in pin_keys]
    for p in pin_keys:
        others = [x for x in pin_links if x[1] != "/pincode-{}/".format(p)]
        write(os.path.join(OUT_DIR, "pincode-" + p, "index.html"),
              build_hub("pin", p, "Pincode " + p, by_pin[p], page_url("pincode-" + p), others))

    # homepage
    cats = {}
    for r in rows:
        cats[r["service"]] = cats.get(r["service"], 0) + 1
    cat_list = sorted(cats.items(), key=lambda x: -x[1])[:8]
    write(os.path.join(OUT_DIR, "index.html"),
          build_home([(k, loc_names[k], by_loc[k]) for k in loc_keys], [(p, by_pin[p]) for p in pin_keys],
                     cat_list, len(rows)))

    # 404
    write(os.path.join(OUT_DIR, "404.html"),
          shell("Page not found – " + SITE_SHORT, "Page not found.", SITE_URL + "/404.html",
                '<h1>Page not found</h1><p><a href="/">Go to homepage</a></p>', [],
                'data-phone="{}" data-coupon="{}"'.format(DEFAULT_PHONE, VIP_COUPON), robots="noindex"))

    # sitemaps (URLs identical to canonicals; split evenly into SITEMAP_FILES files)
    urls = [SITE_URL + "/"] + [page_url(k) for k in loc_keys] + [page_url("pincode-" + p) for p in pin_keys] \
        + [page_url(r["slug"]) for r in rows]
    size = -(-len(urls) // SITEMAP_FILES)
    index = ['<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for n in range(SITEMAP_FILES):
        chunk = urls[n * size:(n + 1) * size]
        if not chunk:
            continue
        name = "sitemap-{}.xml".format(n + 1)
        xml = ['<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
        for u in chunk:
            xml.append("<url><loc>{}</loc><lastmod>{}</lastmod></url>".format(h(u), TODAY_ISO))
        xml.append("</urlset>")
        write(os.path.join(OUT_DIR, name), "\n".join(xml))
        index.append("<sitemap><loc>{}/{}</loc><lastmod>{}</lastmod></sitemap>".format(SITE_URL, name, TODAY_ISO))
    index.append("</sitemapindex>")
    write(os.path.join(OUT_DIR, "sitemap.xml"), "\n".join(index))
    write(os.path.join(OUT_DIR, "robots.txt"),
          "User-agent: *\nAllow: /\n\nSitemap: {}/sitemap.xml\n".format(SITE_URL))

    print("Built {} landing pages, {} locality hubs, {} pincode hubs + home → {}/".format(
        len(rows), len(loc_keys), len(pin_keys), OUT_DIR))
    print("{} URLs in {} sitemap files".format(len(urls), SITEMAP_FILES))


if __name__ == "__main__":
    main()




# GOOGLE SITE VERIFICATION INJECTION
from pathlib import Path as _gsv_Path

_gsv_tag = GOOGLE_VERIFICATION_TAG
_gsv_count = 0

for _gsv_f in _gsv_Path(OUT_DIR).rglob("*.html"):
    _gsv_t = _gsv_f.read_text(encoding="utf-8")
    if _gsv_tag not in _gsv_t and "</head>" in _gsv_t.lower():
        _gsv_pos = _gsv_t.lower().find("</head>")
        _gsv_t = _gsv_t[:_gsv_pos] + _gsv_tag + "\\n" + _gsv_t[_gsv_pos:]
        _gsv_f.write_text(_gsv_t, encoding="utf-8")
        _gsv_count += 1

print("Google verification injected into {} HTML pages".format(_gsv_count))
