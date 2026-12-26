#!/usr/bin/env python3
"""Builds one page per product: product/<slug>.html, share images, and sitemap.xml.

Source of truth for products: the `const P=[...]` list inside index.html
(plus the `const DL=[...]` laptop galleries). Extra detail for a product
(long title, features, spec table, intro) goes in product-extras.json,
keyed by the exact product name used in index.html.

Run from the repo root:  python3 build_products.py
"""
import html, json, os, re, sys, urllib.parse
from PIL import Image, ImageDraw

BASE = "https://www.sanfec.com"
ROOT = os.path.dirname(os.path.abspath(__file__))
os.chdir(ROOT)

src = open("index.html", encoding="utf-8").read()
P = json.loads(re.search(r"const P=(\[.*?\]);\n", src, re.S).group(1))
DL = json.loads(re.search(r"const DL=(\[.*?\]);let dl=0;", src, re.S).group(1))
EX = json.load(open("product-extras.json", encoding="utf-8")) if os.path.exists("product-extras.json") else {}


def slug(n):  # must match slug() in index.html
    return re.sub(r"^-+|-+$", "", re.sub(r"[^a-z0-9]+", "-", n.lower().replace("+", " plus ")))


def brand_of(n):  # must match brandOf() in index.html
    for rx, b in [(r"iPhone|Apple", "Apple"), (r"Samsung", "Samsung"), (r"(^|\s)HP(\s|$)", "HP"), (r"Dell", "Dell"),
                  (r"Lenovo", "Lenovo"), (r"Alienware", "Alienware"), (r"ASUS", "ASUS"), (r"Logitech", "Logitech"),
                  (r"Targus", "Targus"), (r"Riversong", "Riversong"), (r"itel", "itel"), (r"EOFE", "EOFE")]:
        if re.search(rx, n, re.I if b in ("Apple", "itel") else 0):
            return b
    return ""


E = html.escape
naira = lambda v: "₦{:,}".format(v)
CAT = {"Phone": "Phones", "Laptop": "Laptops", "Gaming": "Gaming laptops", "Desktop": "Desktops",
       "Power": "Power", "Printer": "Printers", "Accessory": "Accessories"}

CATS = [("phones", "Phones", ["Phone"], "iPhones and Samsung Galaxy phones, with delivery across Nigeria."),
        ("laptops", "Laptops", ["Laptop"], "HP, Dell and Lenovo laptops for work, study and business."),
        ("gaming", "Gaming laptops and desktops", ["Gaming", "Desktop"], "Alienware, HP OMEN, HP Victus and ASUS ROG machines for gaming and heavy work."),
        ("printers", "Printers", ["Printer"], "HP printers for the office and home."),
        ("power", "Power banks and power", ["Power"], "Power banks and backup power to keep your devices running."),
        ("accessories", "Accessories", ["Accessory"], "Mice, bags and everyday computer accessories.")]
CATSLUG = {c: s for s, _, cs, _ in CATS for c in cs}
CATTITLE = {s: t for s, t, _, _ in CATS}

slugs = [slug(p[1]) for p in P]
dups = {s for s in slugs if slugs.count(s) > 1}
if dups:
    sys.exit("Duplicate product names (slugs clash): %s" % dups)


def images_for(i):
    p = P[i]
    d = next((d for d in DL if d[1] == i), None)
    if EX.get(p[1], {}).get("images"):
        names = EX[p[1]]["images"]
    elif d:
        names = d[5] if len(d) > 5 and d[5] else [d[2] + str(k) for k in range(1, d[3] + 1)]
    else:
        names = [n for n in (p[4], p[5]) if n]
    return [n for n in names if os.path.exists("img/%s.webp" % n)]


def parse_desc(desc):
    """Split a short description into feature bullets and priced options."""
    feats, opts = [], []
    for seg in re.split(r"\s\|\s", desc):
        m = re.search(r"([^.|]*?)\s*₦([\d,]+)\s*$", seg)
        if m:
            opts.append((m.group(1).strip() or "Standard", int(m.group(2).replace(",", ""))))
            seg = seg[: m.start()].strip()
            seg = re.sub(r"[.,\s]+$", "", seg)
        for part in re.split(r"\.\s+", seg):
            part = part.strip().rstrip(".")
            if part:
                feats.append(part)
    return feats, opts


def condition(i):
    p = P[i]
    d = next((d for d in DL if d[1] == i), None)
    text = p[1] + " " + p[2] + " " + (" ".join(d[4]) if d else "")
    if re.search(r"renewed", text, re.I):
        return "RefurbishedCondition"
    if re.search(r"\bused\b", text, re.I):
        return "UsedCondition"
    return "NewCondition"


def og_image(i, sl, imgs):
    os.makedirs("img/og", exist_ok=True)
    canvas = Image.new("RGB", (1200, 630), "white")
    if imgs:
        im = Image.open("img/%s.webp" % imgs[0]).convert("RGBA")
        im.thumbnail((980, 540), Image.LANCZOS)
        bg = Image.new("RGBA", im.size, "white")
        bg.alpha_composite(im)
        canvas.paste(bg.convert("RGB"), ((1200 - im.width) // 2, (630 - im.height) // 2 + 10))
    logo = Image.open("img/logo.webp").convert("RGBA")
    logo.thumbnail((190, 60), Image.LANCZOS)
    canvas.paste(logo, (28, 22), logo)
    ImageDraw.Draw(canvas).rectangle((0, 618, 1200, 630), fill=(255, 100, 0))
    canvas.save("img/og/%s.jpg" % sl, quality=84, optimize=True)


SWAP_URL = "https://wa.me/2349068087130?text=" + urllib.parse.quote("Hello Sanfec, I want to swap my old phone.\nMy phone (model and storage): \nCondition: \nThe phone I want: ")
SWAP_BANNER = ('<div class="sw"><div><h2>Swap your old phone</h2><p>Send us the model and condition of your phone. We will tell you the swap price on WhatsApp.</p></div>'
               '<a class="b" href="%s" target="_blank" rel="noopener">Ask about a swap</a></div>' % SWAP_URL)

CSS = """:root{--a:#ff6400;--n:#0b0b0b;--t:#111;--m:#5f5f5f;--l:#e6e6e6;--s:#f5f5f5}
*{box-sizing:border-box;margin:0}html{scroll-behavior:smooth}
body{font:16px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:var(--t);background:#fff}
a{color:inherit;text-decoration:none}img{max-width:100%}.w{max-width:1120px;margin:auto;padding:0 20px}
.top{background:var(--n);color:#fff;text-align:center;padding:9px 14px;font-size:.85rem;font-weight:600}.top a b{color:#fff}
header{border-bottom:1px solid var(--l);background:#fff;position:sticky;top:0;z-index:20}
header .w{display:flex;align-items:center;gap:14px;height:62px}header img{height:24px;width:auto;display:block}.sp{flex:1}
.back{font-weight:600;font-size:.9rem}.back:hover{color:var(--a)}
.pill{background:#111;color:#fff;border-radius:99px;padding:9px 16px;font-weight:600;font-size:.9rem;white-space:nowrap}
.bc{font-size:.85rem;color:var(--m);padding:16px 0 10px}.bc a:hover{color:var(--a)}.bc span{margin:0 6px}
.pd{display:grid;gap:26px;grid-template-columns:minmax(0,1fr);padding-bottom:26px}
@media(min-width:860px){.pd{grid-template-columns:minmax(0,1.05fr) minmax(0,1fr);gap:44px}}
.mw{position:relative;aspect-ratio:1;border:1px solid var(--l);border-radius:16px;background:#fff;display:grid;place-items:center;overflow:hidden}
.main{width:100%;height:100%;object-fit:contain;padding:14px}
.ga{position:absolute;top:50%;transform:translateY(-50%);width:40px;height:40px;border-radius:50%;border:1px solid var(--l);background:#fff;font-size:1.5rem;line-height:1;cursor:pointer;display:none;place-items:center}
.ga:hover{border-color:var(--a);color:var(--a)}.gp{left:10px}.gn{right:10px}
.tn{display:flex;gap:10px;margin-top:12px;overflow-x:auto;padding-bottom:4px}
.tn button{flex:0 0 auto;width:70px;height:70px;border:2px solid var(--l);border-radius:10px;background:#fff;padding:4px;cursor:pointer}
.tn button[aria-current=true]{border-color:var(--a)}.tn img{width:100%;height:100%;object-fit:contain;display:block}
.inf small{display:block;color:var(--m);font-size:.74rem;font-weight:700;letter-spacing:.08em;text-transform:uppercase}
h1{font-size:1.4rem;line-height:1.3;margin:4px 0 12px}@media(min-width:860px){h1{font-size:1.65rem}}
.price{font-size:1.9rem;font-weight:800;line-height:1.1}.price s{font-size:1rem;font-weight:500;color:var(--m);margin-left:10px}
.save{display:inline-block;margin-left:8px;background:#e8f7ee;color:#0a7a35;font-size:.8rem;font-weight:700;padding:3px 9px;border-radius:99px;vertical-align:middle}
.note{color:var(--m);font-size:.9rem;margin-top:6px}
.opts{margin:16px 0 0;border:1px solid var(--l);border-radius:12px;overflow:hidden}.opts div{display:flex;justify-content:space-between;gap:12px;padding:10px 14px;border-top:1px solid var(--l)}
.opts div:first-child{border-top:0;background:var(--s);font-weight:700;font-size:.85rem}
.acts{display:grid;gap:10px;margin-top:20px}@media(min-width:520px){.acts{grid-template-columns:1fr 1fr}}
.b{display:grid;place-items:center;text-align:center;border:2px solid var(--a);background:var(--a);color:#0b0b0b;font-weight:700;border-radius:99px;padding:13px 18px;font-size:1rem;cursor:pointer;font-family:inherit}
.b:hover{background:#111;border-color:#111;color:#fff}.b.o{background:#fff;color:var(--t);border-color:#111}.b.o:hover{background:#111;color:#fff}
.b.full{grid-column:1/-1}.ok{background:#111!important;border-color:#111!important;color:#fff!important}
.tr{display:grid;gap:8px;margin-top:20px;font-size:.92rem;color:var(--m)}.tr div{display:flex;gap:10px}.tr b{color:var(--t);flex:0 0 74px}
.box{border:1px solid var(--l);border-radius:16px;padding:22px;margin-bottom:18px}
.box h2{font-size:1.15rem;margin-bottom:12px}.box p{margin-bottom:10px}
.box ul{padding-left:20px;display:grid;gap:6px}
table{width:100%;border-collapse:collapse;font-size:.95rem}td{padding:10px 12px;border-top:1px solid var(--l);vertical-align:top}
tr:first-child td{border-top:0}td:first-child{width:42%;background:var(--s);font-weight:600}
.rel{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}@media(min-width:760px){.rel{grid-template-columns:repeat(4,minmax(0,1fr))}}
.rc{border:1px solid var(--l);border-radius:14px;padding:12px;display:flex;flex-direction:column;gap:4px;transition:transform .25s,box-shadow .25s,border-color .25s}
.rc:hover{transform:translateY(-4px);box-shadow:0 12px 26px rgba(0,0,0,.1);border-color:#ffc9a3}
.rc img{width:100%;aspect-ratio:1;object-fit:contain;border-radius:8px}.rc h3{font-size:.92rem;line-height:1.35}.rc b{margin-top:auto}
footer{background:var(--n);color:#bbb;padding:44px 0 28px;margin-top:30px;font-size:.92rem}footer b{display:block;color:#fff;margin-bottom:8px}
footer .g{display:grid;gap:26px;grid-template-columns:repeat(auto-fit,minmax(210px,1fr))}footer a:hover{color:var(--a)}
.cn{border-bottom:1px solid var(--l);background:#fff}.cn .w{display:flex;gap:4px;overflow-x:auto}
.cn a{flex:0 0 auto;padding:11px 12px;font-size:.88rem;font-weight:600;white-space:nowrap;border-bottom:2px solid transparent}
.cn a:hover,.cn a[aria-current=page]{color:#c24d00;border-color:var(--a)}
.lh{padding:8px 0 6px}.lh h1{font-size:1.7rem;line-height:1.25;margin-bottom:6px}.lh p{color:var(--m);max-width:62ch}
.tb{display:flex;flex-wrap:wrap;gap:10px;align-items:center;justify-content:space-between;margin:18px 0}
.chips{display:flex;gap:8px;flex-wrap:wrap}.chips button{border:1px solid var(--l);background:#fff;border-radius:99px;padding:7px 14px;font:inherit;font-size:.88rem;cursor:pointer}
.chips button:hover{border-color:#111}.chips button[aria-pressed=true]{background:#111;color:#fff;border-color:#111}
.srt{display:flex;gap:10px;align-items:center;font-size:.88rem;color:var(--m)}.srt select{border:1px solid var(--l);border-radius:8px;padding:8px 10px;font:inherit;color:var(--t);background:#fff}
.cnt{font-size:.88rem;color:var(--m);margin-bottom:12px}
.gh{grid-column:1/-1;display:flex;gap:8px;align-items:baseline;font-size:1.15rem;font-weight:800;margin:14px 0 0;padding-bottom:8px;border-bottom:2px solid var(--a)}.gh:first-child{margin-top:0}.gh span{font-size:.85rem;font-weight:500;color:var(--m)}.gh[hidden]{display:none}
.pg{display:grid;gap:26px 14px;grid-template-columns:repeat(2,minmax(0,1fr))}@media(min-width:760px){.pg{grid-template-columns:repeat(4,minmax(0,1fr))}}
.pc{display:flex;flex-direction:column;gap:3px;position:relative}.pc[hidden]{display:none}
.pc .ph{position:relative;background:#f3f3f3;aspect-ratio:1;overflow:hidden}
.pc .ph img{position:absolute;inset:0;width:100%;height:100%;object-fit:contain;mix-blend-mode:multiply;padding:10px;transition:transform .4s}
.pc:hover .ph img{transform:scale(1.06)}
.pc .bd{position:absolute;left:0;top:0;z-index:2;background:var(--a);color:#0b0b0b;font-size:.72rem;font-weight:700;padding:4px 9px}
.pc small{margin-top:9px;font-size:.68rem;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:var(--m);min-height:1em}
.pc h3{font-size:.92rem;line-height:1.35;font-weight:600}.pc:hover h3{color:#c24d00}
.pc .pp{font-weight:800;color:#c24d00;margin-top:2px}.pc .pp s{color:var(--m);font-weight:400;font-size:.82rem;margin-left:6px}
.bc a{color:inherit}.inf small a:hover{color:#c24d00}
.sw{display:flex;flex-wrap:wrap;gap:16px 24px;align-items:center;justify-content:space-between;background:#111;color:#fff;border-radius:16px;padding:22px;margin:6px 0 4px}.sw h2{font-size:1.2rem;margin-bottom:4px}.sw p{color:#cfcfcf;max-width:52ch;margin:0}.sw .b{white-space:nowrap}.sw .b:hover{background:#fff;border-color:#fff;color:#111}
.bar{display:none}@media(max-width:859px){.bar{display:flex;gap:10px;align-items:center;position:fixed;left:0;right:0;bottom:0;z-index:30;background:#fff;border-top:1px solid var(--l);padding:10px 14px}
.bar strong{font-size:1.1rem;flex:0 0 auto}.bar .b{flex:1;padding:11px 14px}body{padding-bottom:70px}}"""

JS = """const Q="sanfec_quote",NAME=%s;
const get=()=>{try{return JSON.parse(localStorage.getItem(Q)||"[]")}catch(e){return[]}};
const n=()=>{document.querySelectorAll(".qn").forEach(e=>e.textContent=get().length)};n();
document.querySelectorAll(".addq").forEach(b=>b.onclick=()=>{const l=get();if(!l.includes(NAME))l.push(NAME);try{localStorage.setItem(Q,JSON.stringify(l))}catch(e){}
n();window.dispatchEvent(new Event("sf:changed"));document.querySelectorAll(".addq").forEach(x=>{x.textContent="Added to quote ✓";x.classList.add("ok")})});
const IM=%s,main=document.getElementById("main"),tn=document.getElementById("tn"),ga=document.querySelectorAll(".ga");let at=0;
const show=k=>{at=(k+IM.length)%%IM.length;main.src=IM[at];[...tn.children].forEach((b,j)=>b.setAttribute("aria-current",j==at))};show(0);
if(IM.length>1){ga.forEach(b=>b.style.display="grid");ga[0].onclick=()=>show(at-1);ga[1].onclick=()=>show(at+1);
tn.onclick=e=>{const b=e.target.closest("[data-k]");if(b)show(+b.dataset.k)};
let sx=0;main.addEventListener("touchstart",e=>sx=e.touches[0].clientX,{passive:true});
main.addEventListener("touchend",e=>{const d=e.changedTouches[0].clientX-sx;if(Math.abs(d)>40)show(at+(d<0?1:-1))});
document.addEventListener("keydown",e=>{if(e.key=="ArrowLeft")show(at-1);if(e.key=="ArrowRight")show(at+1)})}"""


def brand_slug(b):
    return slug(b)


def pc_card(j):
    p = P[j]
    b = brand_of(p[1])
    imgs = images_for(j)
    old = p[7] if len(p) > 7 and p[7] and p[7] > p[3] else 0
    badge = '<span class="bd">Save %s</span>' % naira(old - p[3]) if old else ""
    price = ("From " if "₦" in p[2] else "") + naira(p[3]) + ("<s>%s</s>" % naira(old) if old else "")
    return ('<a class="pc" href="/product/%s" data-n="%s" data-p="%d" data-b="%s" data-c="%s"><div class="ph"><img src="/img/%s.webp" alt="%s" loading="lazy">%s</div>'
            '<small>%s</small><h3>%s</h3><span class="pp">%s</span></a>') % (
        slugs[j], E(p[1].lower()), p[3], E(b), CATSLUG.get(p[0], ""), imgs[0] if imgs else p[4], E(p[1]), badge, E(b), E(p[1]), price)


def catnav(active=""):
    links = "".join('<a href="/category/%s"%s>%s</a>' % (s, ' aria-current="page"' if s == active else "", E(t)) for s, t, _, _ in CATS)
    return '<nav class="cn" aria-label="Product types"><div class="w">%s<a href="/#brands">Brands</a></div></nav>' % links


def page(i):
    p = P[i]
    sl = slugs[i]
    ex = EX.get(p[1], {})
    cat, name, desc, price = p[0], p[1], p[2], p[3]
    title_full = ex.get("title", name)
    brand = ex.get("brand") or brand_of(name)
    imgs = images_for(i)
    d = next((d for d in DL if d[1] == i), None)
    feats, opts = parse_desc(desc)
    if d:
        feats = list(d[4])
    if ex.get("features"):
        feats = ex["features"]
    specs = ex.get("specs", [])
    old = p[7] if len(p) > 7 and p[7] and p[7] > price else 0
    from_ = "From " if opts else ""
    url = "%s/product/%s" % (BASE, sl)
    short = re.sub(r"\s+", " ", ex.get("intro") or "%s. %s" % (name, ". ".join(feats[:4]))).strip()
    meta_desc = ("Buy %s for %s in Ilorin, Nigeria. %s Order on WhatsApp or visit Sanfec, with delivery across Nigeria."
                 % (name, naira(price), (" ".join(feats[:3]) + ".") if feats else "")).replace("..", ".")
    meta_desc = meta_desc[:300]
    page_title = "%s | %s | Sanfec" % (name, naira(price))
    og_image(i, sl, imgs)

    wa_txt = "Hello Sanfec, I am interested in: %s (%s%s). %s" % (name, from_, naira(price), url)
    wa = "https://wa.me/2349068087130?text=" + __import__("urllib.parse").parse.quote(wa_txt)

    ld = {"@context": "https://schema.org", "@type": "Product", "name": title_full,
          "image": ["%s/img/%s.webp" % (BASE, n) for n in imgs], "description": short, "sku": sl, "category": CAT.get(cat, cat),
          "offers": {"@type": "Offer", "url": url, "priceCurrency": "NGN", "price": str(price),
                     "availability": "https://schema.org/InStock", "itemCondition": "https://schema.org/" + condition(i),
                     "seller": {"@type": "Organization", "name": "Sanfec"}}}
    if brand:
        ld["brand"] = {"@type": "Brand", "name": brand}
    crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Home", "item": BASE + "/"},
        {"@type": "ListItem", "position": 2, "name": CATTITLE.get(CATSLUG.get(cat, ""), CAT.get(cat, cat)), "item": BASE + "/category/" + CATSLUG.get(cat, "")},
        {"@type": "ListItem", "position": 3, "name": name, "item": url}]}

    thumbs = "".join('<button aria-label="Photo %d" data-k="%d"><img src="/img/%s.webp" alt=""></button>' % (k + 1, k, n)
                     for k, n in enumerate(imgs)) if len(imgs) > 1 else ""
    opt_html = ""
    if opts:
        opt_html = '<div class="opts"><div><span>Option</span><span>Price</span></div>%s</div>' % "".join(
            "<div><span>%s</span><b>%s</b></div>" % (E(l), naira(v)) for l, v in opts)
    feat_html = "<ul>%s</ul>" % "".join("<li>%s</li>" % E(f) for f in feats) if feats else ""
    spec_html = ('<div class="box"><h2>Specifications</h2><table>%s</table></div>' % "".join(
        "<tr><td>%s</td><td>%s</td></tr>" % (E(k), E(v)) for k, v in specs)) if specs else ""
    intro_html = "<p>%s</p>" % E(ex["intro"]) if ex.get("intro") else ""
    uses_html = ('<div class="box"><h2>Great for</h2><ul>%s</ul></div>' % "".join("<li>%s</li>" % E(x) for x in ex["uses"])) if ex.get("uses") else ""
    box_html = ('<div class="box"><h2>What\'s in the box</h2><ul>%s</ul></div>' % "".join("<li>%s</li>" % E(x) for x in ex["box"])) if ex.get("box") else ""

    # related: same category, same brand first
    NEAR = {"Power": ["Accessory"], "Accessory": ["Power"], "Laptop": ["Gaming", "Desktop"], "Gaming": ["Laptop", "Desktop"],
            "Desktop": ["Laptop", "Gaming"], "Printer": ["Accessory"], "Phone": []}
    same = sorted([j for j in range(len(P)) if j != i and P[j][0] == cat],
                  key=lambda j: (brand_of(P[j][1]) != brand, abs(P[j][3] - price)))
    near = sorted([j for j in range(len(P)) if P[j][0] in NEAR.get(cat, [])], key=lambda j: abs(P[j][3] - price))
    rel = same + near
    rel_html = "".join(pc_card(j) for j in rel[:4])
    rel_box = '<div class="box"><h2>You may also like</h2><div class="pg">%s</div></div>' % rel_html if rel_html else ""

    return """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<meta name="description" content="{mdesc}">
<link rel="canonical" href="{url}">
<meta name="theme-color" content="#ff6400">
<meta property="og:type" content="product">
<meta property="og:site_name" content="Sanfec">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{mdesc}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{base}/img/og/{sl}.jpg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="product:price:amount" content="{price}">
<meta property="product:price:currency" content="NGN">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{title}">
<meta name="twitter:description" content="{mdesc}">
<meta name="twitter:image" content="{base}/img/og/{sl}.jpg">
<link rel="icon" type="image/png" href="/img/favicon.png">
<link rel="apple-touch-icon" href="/img/favicon.png">
<script type="application/ld+json">{ld}</script>
<script type="application/ld+json">{crumbs}</script>
<style>{css}</style>
</head>
<body>
<div class="top"><a href="tel:09068087130">Nationwide Delivery. Call to Order: <b>09068087130</b></a></div>
<header><div class="w"><a href="/"><img src="/img/logo-lockup.webp" alt="Sanfec" width="682" height="115"></a><span class="sp"></span><a class="back" href="/#shop">Shop</a><a class="pill" href="/#quote">Quote list (<span class="qn">0</span>)</a></div></header>
{catnav}
<main class="w">
<nav class="bc" aria-label="Breadcrumb"><a href="/">Home</a><span>/</span><a href="/category/{catslug}">{catname}</a><span>/</span>{name}</nav>
<div class="pd">
<div class="gal"><div class="mw"><img id="main" class="main" src="/img/{img0}.webp" alt="{name}"><button class="ga gp" aria-label="Previous photo">&#8249;</button><button class="ga gn" aria-label="Next photo">&#8250;</button></div><div class="tn" id="tn">{thumbs}</div></div>
<div class="inf">
<small>{brandlink}</small>
<h1>{h1}</h1>
<div class="price">{from_}{pricetxt}{oldtxt}</div>
<p class="note">Call or message us to confirm availability before you pay.</p>
{opts}
<div class="acts"><a class="b full" href="{wa}" target="_blank" rel="noopener">Order on WhatsApp</a><button class="b o addq" type="button">Add to quote</button><a class="b o" href="tel:09068087130">Call 09068087130</a></div>
<div class="tr"><div><b>Delivery</b><span>Across Nigeria. Cost and timing are confirmed before you pay.</span></div><div><b>Pick up</b><span>At our shop in Ilorin. Our address is at the bottom of this page.</span></div><div><b>Warranty</b><span>Terms depend on the product and are stated on your quote.</span></div>{swaprow}</div>
</div>
</div>
<div class="box"><h2>Product details</h2>{intro}{feats}</div>
{boxes}
{specs}
{rel}
</main>
<footer><div class="w"><div class="g"><div><b>Contact</b>Phone: <a href="tel:09068087130">09068087130</a>, <a href="tel:07045390372">07045390372</a><br>Email: <a href="mailto:info@sanfec.com">info@sanfec.com</a><br>Address: T&amp;K Plaza, No. 47, Taiwo Isale, adjacent ECWA Church, Ilorin, Kwara State<br>Instagram: <a href="https://www.instagram.com/sanfec_officials01" target="_blank" rel="noopener">@sanfec_officials01</a><br>Google: <a href="https://share.google/xrOroHmlfoXBeZV0s" target="_blank" rel="noopener">Find us on Google</a></div><div><b>Opening hours</b>Mon: 8:00am to 6:30pm<br>Tue to Fri: 8:30am to 6:00pm<br>Sat: 10:30am to 5:00pm<br>Sun: Closed</div><div><b>Shop</b><a href="/#shop">All products</a><br><a href="/#quote">Your quote list</a><br><a href="/#business">Corporate orders</a><br><a href="/#faq">FAQ</a></div></div><p style="margin-top:26px;font-size:.85rem">© 2026 Sanfec · <a href="/privacy">Privacy notice</a></p></div></footer>
<div class="bar"><strong>{from_}{pricetxt}</strong><a class="b" href="{wa}" target="_blank" rel="noopener">Order on WhatsApp</a></div>
<script>{js}</script>
<script src="/account.js" defer></script>
</body>
</html>
""".format(
        title=E(page_title), mdesc=E(meta_desc), url=url, base=BASE, sl=sl, price=price,
        ld=json.dumps(ld, ensure_ascii=False).replace("</", "<\\/"), crumbs=json.dumps(crumbs, ensure_ascii=False),
        css=CSS, catname=CATTITLE.get(CATSLUG.get(cat, ""), CAT.get(cat, cat)), catslug=CATSLUG.get(cat, ""), catnav=catnav(CATSLUG.get(cat, "")), name=E(name), img0=imgs[0] if imgs else p[4], thumbs=thumbs,
        brand=E(brand), brandlink=('<a href="/brand/%s">%s</a>' % (brand_slug(brand), E(brand))) if brand else "", h1=E(title_full), from_=from_, pricetxt=naira(price),
        oldtxt=('<s>%s</s><span class="save">Save %s</span>' % (naira(old), naira(old - price))) if old else "",
        opts=opt_html, swaprow=('<div><b>Swap</b><span>Have an old phone? Send us its model and condition and we will tell you the swap price. <a href="%s" target="_blank" rel="noopener" style="color:#c24d00;font-weight:600">Ask about a swap</a></span></div>' % E(SWAP_URL)) if cat == "Phone" else "", wa=E(wa), intro=intro_html, feats=feat_html, specs=spec_html, boxes=uses_html + box_html, rel=rel_box,
        js=JS % (json.dumps(name, ensure_ascii=False), json.dumps(["/img/%s.webp" % n for n in imgs])))


os.makedirs("product", exist_ok=True)
for f in os.listdir("product"):
    if f.endswith(".html"):
        os.remove(os.path.join("product", f))
for i in range(len(P)):
    open("product/%s.html" % slugs[i], "w", encoding="utf-8").write(page(i))


# ---------- category and brand listing pages ----------
sample = open("product/%s.html" % slugs[0], encoding="utf-8").read()
TOPHDR = re.search(r'<div class="top">.*?</header>', sample, re.S).group(0)
FOOT = re.search(r"<footer>.*?</footer>", sample, re.S).group(0)

LIST_JS = """const Q="sanfec_quote",qn=()=>{try{document.querySelectorAll(".qn").forEach(e=>e.textContent=JSON.parse(localStorage.getItem(Q)||"[]").length)}catch(e){}};qn();
const g=document.getElementById("pg"),orig=[...g.children],it=orig.filter(e=>e.classList.contains("pc")),hs=orig.filter(e=>e.classList.contains("gh")),so=document.getElementById("so"),ps=document.getElementById("ps"),ch=[...document.querySelectorAll(".chips button")],cn=document.getElementById("cnt");let f="all";
const by={n:(a,b)=>a.dataset.n.localeCompare(b.dataset.n),pa:(a,b)=>a.dataset.p-b.dataset.p,pd:(a,b)=>b.dataset.p-a.dataset.p};
function run(){const[lo,hi]=ps.value?ps.value.split("-").map(Number):[0,0],inr=e=>!ps.value||(+e.dataset.p>=lo&&+e.dataset.p<(hi||1e12));let v;
if(f=="all"&&!so.value){orig.forEach(e=>g.appendChild(e));it.forEach(e=>e.hidden=!inr(e));hs.forEach(h=>h.hidden=!it.some(e=>e.dataset.@KEY@==h.dataset.g&&!e.hidden));v=it.filter(e=>!e.hidden)}
else{hs.forEach(h=>h.hidden=true);it.forEach(e=>e.hidden=!((f=="all"||e.dataset.@KEY@==f)&&inr(e)));v=it.filter(e=>!e.hidden);if(so.value)v=v.slice().sort(by[so.value]);v.forEach(e=>g.appendChild(e))}
cn.textContent=v.length?v.length+(v.length==1?" product":" products"):"No products in this price range."}
so.onchange=ps.onchange=run;ch.forEach(b=>b.onclick=()=>{f=b.dataset.v;ch.forEach(x=>x.setAttribute("aria-pressed",x==b));run()});run();"""

LIST_TPL = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>@TITLE@</title>
<meta name="description" content="@DESC@">
<link rel="canonical" href="@URL@">
<meta name="theme-color" content="#ff6400">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Sanfec">
<meta property="og:title" content="@TITLE@">
<meta property="og:description" content="@DESC@">
<meta property="og:url" content="@URL@">
<meta property="og:image" content="@BASE@/img/og.jpg">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" type="image/png" href="/img/favicon.png">
<link rel="apple-touch-icon" href="/img/favicon.png">
<script type="application/ld+json">@LD@</script>
<style>@CSS@</style>
</head>
<body>
@TOPHDR@
@CATNAV@
<main class="w">
<nav class="bc" aria-label="Breadcrumb"><a href="/">Home</a><span>/</span>@CRUMB@</nav>
<div class="lh"><h1>@H1@</h1><p>@INTRO@</p></div>
@BANNER@
<div class="tb"><div class="chips" aria-label="Filter">@CHIPS@</div><label class="srt">Price <select id="ps" aria-label="Filter by price"><option value="">Any price</option><option value="0-50000">Under ₦50K</option><option value="50000-150000">₦50K to ₦150K</option><option value="150000-300000">₦150K to ₦300K</option><option value="300000-500000">₦300K to ₦500K</option><option value="500000-">₦500K and above</option></select></label><label class="srt">Sort <select id="so" aria-label="Sort products"><option value="">Featured</option><option value="n">Name, A to Z</option><option value="pa">Price, low to high</option><option value="pd">Price, high to low</option></select></label></div>
<p class="cnt" id="cnt"></p>
<div class="pg" id="pg">@CARDS@</div>
</main>
@FOOT@
<script>@JS@</script>
<script src="/account.js" defer></script>
</body>
</html>
"""


def listing(path, title, desc, h1, intro, crumb, groups, chip_key, active_cat="", banner=""):
    ids = [j for _, _, g_ in groups for j in g_]
    chip_items = [(v, lbl, len(g_)) for v, lbl, g_ in groups]
    url = "%s/%s" % (BASE, path)
    chips = ""
    if len(chip_items) > 1:
        chips = '<button data-v="all" aria-pressed="true">All (%d)</button>' % len(ids) + "".join(
            '<button data-v="%s" aria-pressed="false">%s (%d)</button>' % (E(v), E(lbl), n) for v, lbl, n in chip_items)
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": BASE + "/"},
            {"@type": "ListItem", "position": 2, "name": h1, "item": url}]},
        {"@type": "CollectionPage", "name": h1, "url": url, "mainEntity": {"@type": "ItemList", "itemListElement": [
            {"@type": "ListItem", "position": k + 1, "url": "%s/product/%s" % (BASE, slugs[j]), "name": P[j][1]} for k, j in enumerate(ids)]}}]}
    out = (LIST_TPL.replace("@TITLE@", E(title)).replace("@DESC@", E(desc)).replace("@URL@", url).replace("@BASE@", BASE)
           .replace("@LD@", json.dumps(ld, ensure_ascii=False).replace("</", "<\\/")).replace("@CSS@", CSS)
           .replace("@TOPHDR@", TOPHDR).replace("@CATNAV@", catnav(active_cat)).replace("@CRUMB@", crumb)
           .replace("@BANNER@", banner).replace("@H1@", E(h1)).replace("@INTRO@", E(intro)).replace("@CHIPS@", chips)
           .replace("@CARDS@", "".join(("" if len(groups) < 2 else '<h2 class="gh" data-g="%s">%s <span>%d</span></h2>' % (E(v), E(lbl), len(g_))) + "".join(pc_card(j) for j in g_) for v, lbl, g_ in groups)).replace("@FOOT@", FOOT)
           .replace("@JS@", LIST_JS.replace("@KEY@", chip_key)))
    d = os.path.dirname(path)
    os.makedirs(d, exist_ok=True)
    open(path + ".html", "w", encoding="utf-8").write(out)


import collections
for d_ in ("category", "brand"):
    os.makedirs(d_, exist_ok=True)
    for f_ in os.listdir(d_):
        if f_.endswith(".html"):
            os.remove(os.path.join(d_, f_))

for s_, title_, cats_, intro_ in CATS:
    ids = [j for j in range(len(P)) if P[j][0] in cats_]
    bc = collections.Counter(brand_of(P[j][1]) or "Other" for j in ids)
    groups_ = [(b, b, [j for j in ids if (brand_of(P[j][1]) or "Other") == b]) for b, _ in bc.most_common()]
    top = ", ".join(b for b, _ in bc.most_common(4) if b != "Other")
    listing("category/" + s_, "%s for sale in Ilorin, Nigeria | Sanfec" % title_,
            "Shop %d %s at Sanfec in Ilorin%s. Prices in naira, delivery across Nigeria and ordering on WhatsApp." % (len(ids), title_.lower(), (", including " + top) if top else ""),
            title_, intro_, E(title_), groups_, "b", s_, SWAP_BANNER if s_ == "phones" else "")

bcount = collections.Counter(brand_of(p[1]) for p in P if brand_of(p[1]))
for b_, n_ in bcount.most_common():
    ids = [j for j in range(len(P)) if brand_of(P[j][1]) == b_]
    groups_ = [(s, CATTITLE[s], [j for j in ids if CATSLUG.get(P[j][0], "") == s]) for s, _, _, _ in CATS]
    groups_ = [g for g in groups_ if g[2]]
    kinds = ", ".join(CATTITLE[s].lower() for s, _, _ in groups_)
    listing("brand/" + brand_slug(b_), "%s products in Ilorin, Nigeria | Sanfec" % b_,
            "Shop %d %s products at Sanfec in Ilorin, including %s. Prices in naira, delivery across Nigeria and ordering on WhatsApp." % (n_, b_, kinds),
            "%s products" % b_, "Shop %s at Sanfec in Ilorin, with delivery across Nigeria. Order on WhatsApp or visit our shop." % kinds,
            '<a href="/#brands">Brands</a><span>/</span>%s' % E(b_), groups_, "c", "", SWAP_BANNER if b_ in ("Apple", "Samsung") else "")


# ---------- account, privacy and staff pages ----------
ACC_CSS = """.acc{max-width:520px;padding-top:18px;padding-bottom:30px}.acc h1{font-size:1.6rem;margin-bottom:14px}.acc h2{font-size:1.1rem;margin-bottom:10px}
.card{border:1px solid var(--l);border-radius:16px;padding:20px;margin-bottom:16px;background:#fff}
.tabs{display:flex;gap:8px;margin-bottom:6px}.tabs button{flex:1;border:1px solid var(--l);background:#fff;border-radius:99px;padding:10px;font:inherit;font-weight:600;cursor:pointer;color:var(--t)}.tabs button[aria-pressed=true]{background:#111;color:#fff;border-color:#111}
.f label{display:block;font-weight:600;font-size:.9rem;margin:14px 0 5px}.f input,.f textarea{width:100%;border:1px solid #cfcfcf;border-radius:10px;padding:12px;font:inherit;background:#fff;color:var(--t)}
.f input:focus,.f textarea:focus{outline:2px solid var(--a);border-color:var(--a)}.f[hidden],#sf-off[hidden],#sf-out[hidden],#sf-in[hidden],#del-box[hidden],.card[hidden]{display:none}
.pw{position:relative}.pw input{padding-right:70px}.pw button{position:absolute;right:6px;top:50%;transform:translateY(-50%);border:0;background:none;font:inherit;font-weight:600;color:#c24d00;cursor:pointer;padding:8px}
.f .b{width:100%;margin-top:16px}.f .chk{display:flex;gap:10px;align-items:flex-start;margin-top:16px;font-size:.9rem;font-weight:500}.f .chk input{width:20px;height:20px;flex:0 0 20px;margin:0}
.msg{margin-top:12px;padding:10px 12px;border-radius:10px;background:#fdecea;color:#8a1f11;font-size:.9rem}.msg.good{background:#e8f7ee;color:#0a6b30}.msg[hidden]{display:none}
.lnk{border:0;background:none;color:#c24d00;font:inherit;font-weight:600;cursor:pointer;padding:4px 0;text-decoration:underline}
.ql{list-style:none;padding:0;margin:0 0 12px}.ql li{display:flex;justify-content:space-between;gap:12px;align-items:center;padding:10px 0;border-top:1px solid var(--l)}
.note{color:var(--m);font-size:.9rem;margin-bottom:6px}.hello{font-size:1.1rem;font-weight:700;margin-bottom:12px}.row{display:flex;gap:12px;flex-wrap:wrap;align-items:center}.row .b{width:auto;margin:0}
.doc h2{font-size:1.1rem;margin:22px 0 6px}.doc p,.doc li{color:#333;margin-bottom:8px}.doc ul{padding-left:20px}"""

STATIC_TPL = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>@TITLE@</title>
<meta name="description" content="@DESC@">
<meta name="robots" content="@ROBOTS@">
<link rel="canonical" href="@URL@">
<meta name="theme-color" content="#ff6400">
<link rel="icon" type="image/png" href="/img/favicon.png">
<style>@CSS@</style>
</head>
<body>
@TOPHDR@
<main class="w @CLS@">
@BODY@
</main>
@FOOT@
<script>try{document.querySelectorAll(".qn").forEach(function(e){e.textContent=JSON.parse(localStorage.getItem("sanfec_quote")||"[]").length})}catch(e){}</script>
@SCRIPTS@
<script src="/account.js" defer></script>
</body>
</html>
"""


def static_page(path, title, desc, body, scripts="", index=True, cls="acc"):
    out = (STATIC_TPL.replace("@TITLE@", E(title)).replace("@DESC@", E(desc)).replace("@ROBOTS@", "index,follow" if index else "noindex,nofollow")
           .replace("@URL@", "%s/%s" % (BASE, path)).replace("@CSS@", CSS + ACC_CSS).replace("@TOPHDR@", TOPHDR)
           .replace("@CLS@", cls).replace("@BODY@", body).replace("@FOOT@", FOOT).replace("@SCRIPTS@", scripts))
    open(path + ".html", "w", encoding="utf-8").write(out)


def pwfield(i, label, ac, extra=""):
    return ('<label for="%s">%s</label><div class="pw"><input id="%s" type="password" autocomplete="%s" required minlength="8" maxlength="128"%s>'
            '<button type="button" data-eye="%s">Show</button></div>') % (i, label, i, ac, extra, i)


ACCOUNT_BODY = """<h1>My account</h1>
<div id="sf-off" class="card" hidden><p>Customer accounts are not available yet. You can still order on WhatsApp or send us a quote request.</p>
<p style="margin-top:12px"><a class="b" href="https://wa.me/2349068087130" target="_blank" rel="noopener">Chat on WhatsApp</a></p></div>
<div id="sf-out" class="card" hidden>
<div class="tabs"><button type="button" data-tab="login" aria-pressed="true">Sign in</button><button type="button" data-tab="reg" aria-pressed="false">Create account</button></div>
<form id="f-login" class="f" novalidate>
<label for="l-email">Email address</label><input id="l-email" type="email" autocomplete="email" inputmode="email" required>
""" + pwfield("l-pass", "Password", "current-password") + """
<div class="msg" id="login-msg" hidden></div>
<button class="b" id="login-btn" type="submit">Sign in</button>
<p class="note" style="margin-top:12px"><a id="forgot" class="lnk" href="https://wa.me/2349068087130" target="_blank" rel="noopener">Forgot your password? Message us on WhatsApp</a></p>
</form>
<form id="f-reg" class="f" hidden novalidate>
<label for="r-name">Full name</label><input id="r-name" type="text" autocomplete="name" required maxlength="80">
<label for="r-phone">Phone number (WhatsApp)</label><input id="r-phone" type="tel" autocomplete="tel" inputmode="tel" required maxlength="20">
<label for="r-email">Email address</label><input id="r-email" type="email" autocomplete="email" inputmode="email" required>
""" + pwfield("r-pass", "Password (at least 8 characters)", "new-password") + """
<label class="chk"><input id="r-consent" type="checkbox"><span>I agree to the <a class="lnk" href="/privacy" target="_blank">privacy notice</a>.</span></label>
<div class="msg" id="reg-msg" hidden></div>
<button class="b" id="reg-btn" type="submit">Create account</button>
</form>
</div>
<div id="sf-in" hidden>
<p class="hello" id="hello"></p>
<div class="card"><h2>My details</h2><p class="note">Email: <span id="p-email"></span></p>
<form id="f-prof" class="f" novalidate>
<label for="p-name">Full name</label><input id="p-name" type="text" autocomplete="name" maxlength="80">
<label for="p-phone">Phone number (WhatsApp)</label><input id="p-phone" type="tel" autocomplete="tel" inputmode="tel" maxlength="20">
<label for="p-addr">Delivery address (optional)</label><textarea id="p-addr" rows="3" autocomplete="street-address" maxlength="300"></textarea>
<div class="msg" id="prof-msg" hidden></div>
<button class="b" id="prof-btn" type="submit">Save details</button></form></div>
<div class="card"><h2>My quote list</h2>
<p class="note" id="q-empty">Your quote list is empty. Add products from the shop.</p>
<ul class="ql" id="q-list"></ul>
<button class="b" id="q-send" type="button">Send quote on WhatsApp</button>
<p class="note" style="margin-top:10px">Your quote list is saved to your account, so it is here on every phone or computer you sign in on.</p></div>
<div class="card"><h2>Change password</h2><form id="f-pass" class="f" novalidate>
""" + pwfield("c-old", "Current password", "current-password") + pwfield("c-new", "New password (at least 8 characters)", "new-password") + """
<div class="msg" id="pass-msg" hidden></div>
<button class="b" id="pass-btn" type="submit">Change password</button></form></div>
<div class="card"><div class="row"><button class="b o" id="out-btn" type="button">Sign out</button><button class="lnk" id="del-open" type="button">Delete my account</button></div>
<div id="del-box" hidden><p class="note" style="margin-top:14px">This permanently deletes your account and the details we saved. Enter your password to confirm.</p>
<form id="f-del" class="f" novalidate>""" + pwfield("d-pass", "Password", "current-password") + """
<div class="msg" id="del-msg" hidden></div><button class="b" id="del-btn" type="submit">Yes, delete my account</button></form></div></div>
</div>"""
static_page("account", "My account | Sanfec", "Sign in or create a Sanfec account to save your quote list.", ACCOUNT_BODY,
            '<script src="/account-page.js" defer></script>', index=False)

PRIVACY_BODY = """<h1>Privacy notice</h1><p class="note">Last updated: December 2026</p><div class="doc">
<h2>Who we are</h2><p>Sanfec, T&amp;K Plaza, No. 47, Taiwo Isale, adjacent ECWA Church, Ilorin, Kwara State. Email <a class="lnk" href="mailto:info@sanfec.com">info@sanfec.com</a> or call 09068087130.</p>
<h2>If you do not create an account</h2><p>We do not collect personal details on this website. Your quote list stays on your own phone or computer. If you message or call us, we receive what you send us.</p>
<h2>If you create an account</h2><p>We keep:</p><ul><li>your name, phone number and email address;</li><li>your delivery address, only if you add it;</li><li>your password, stored only in a scrambled form that we cannot read;</li><li>the products you add to your quote list.</li></ul>
<h2>Why we keep it</h2><p>To let you sign in, to keep your quote list on every device you use, to fill in your details when you ask us for a quote, and to contact you about your quote or order.</p>
<h2>Who sees it</h2><p>Only Sanfec. We do not sell your details and we do not share them with advertisers. They are stored in a secure cloud database run by our hosting providers.</p>
<h2>Cookies</h2><p>When you sign in we use one cookie that keeps you signed in for up to 30 days. At the time of writing this website does not use advertising cookies. If that changes, we will update this notice.</p>
<h2>Your choices</h2><p>You can see and change your details, or delete your account, at any time in <a class="lnk" href="/account">My account</a>. You can also email us and we will delete your account. We keep your details until you delete your account.</p>
</div>"""
static_page("privacy", "Privacy notice | Sanfec", "How Sanfec handles the personal details of customers who create an account.", PRIVACY_BODY, cls="acc doc")

STAFF_BODY = """<h1>Staff: reset a customer password</h1>
<div class="card"><p class="note">Enter the admin code and the customer's email. You will get a temporary password to send to the customer on WhatsApp. Ask them to change it after signing in.</p>
<form id="f-staff" class="f" novalidate>
<label for="s-token">Admin code</label><input id="s-token" type="password" autocomplete="off" required>
<label for="s-email">Customer email</label><input id="s-email" type="email" autocomplete="off" required>
<div class="msg" id="s-msg" hidden></div><button class="b" id="s-btn" type="submit">Reset password</button></form></div>"""
STAFF_JS = """<script>document.getElementById("f-staff").addEventListener("submit",function(e){e.preventDefault();var m=document.getElementById("s-msg"),b=document.getElementById("s-btn");m.hidden=true;b.disabled=true;
fetch("/api/staffreset",{method:"POST",credentials:"same-origin",headers:{"Content-Type":"application/json"},body:JSON.stringify({token:document.getElementById("s-token").value,email:document.getElementById("s-email").value})}).then(function(r){return r.json().then(function(d){return{ok:r.ok,d:d}})}).then(function(r){b.disabled=false;m.hidden=false;
if(r.ok){m.className="msg good";m.textContent="Temporary password: "+r.d.temporaryPassword}else{m.className="msg";m.textContent=r.d.error||"Something went wrong."}}).catch(function(){b.disabled=false;m.hidden=false;m.className="msg";m.textContent="Could not reach the server."})});</script>"""
static_page("staff-reset", "Staff | Sanfec", "Staff only.", STAFF_BODY, STAFF_JS, index=False)

urls = [BASE + "/", BASE + "/privacy"] + ["%s/category/%s" % (BASE, s) for s, _, _, _ in CATS] + ["%s/brand/%s" % (BASE, brand_slug(b)) for b, _ in bcount.most_common()] + ["%s/product/%s" % (BASE, s) for s in slugs]
with open("sitemap.xml", "w") as f:
    f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
    for k, u in enumerate(urls):
        f.write("  <url><loc>%s</loc><changefreq>%s</changefreq><priority>%s</priority></url>\n" % (
            u, "weekly" if k == 0 else "monthly", "1.0" if k == 0 else ("0.9" if "/product/" not in u else "0.8")))
    f.write("</urlset>\n")
print("Built %d product pages, share images and sitemap." % len(P))
