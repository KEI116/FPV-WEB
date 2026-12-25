import json, re, html, time, datetime, pathlib, urllib.request

SHOPS = {"RaceDayQuads": "https://www.racedayquads.com", "Pyrodrone": "https://pyrodrone.com",
         "BETAFPV": "https://betafpv.com", "NewBeeDrone": "https://newbeedrone.com"}
BAHAMUT = ["https://snwhoopers.base.ec/categories/5863322", "https://snwhoopers.base.ec/categories/7292538"]
# 上から順に判定。完成機とフレーム(Bahamut以外)は載せない
SKIP = r"\b(rtf|bnf|pnp|drone kit|quadcopter|frames?|shirt|sticker|gift card)\b"
CATS = [("ゴーグル", r"goggle"), ("送信機", r"transmitter|radio controller"), ("充電器", r"charger"),
        ("バッテリー", r"lipo|li-ion|battery\b"), ("プロペラ", r"\bprops?\b|propeller"),
        ("アンテナ", r"antenna"), ("受信機", r"receiver|\brx\b"), ("VTX", r"\bvtx\b|video transmitter|air unit"),
        ("カメラ", r"camera"), ("FC / ESC", r"\besc\b|flight controller|\bstack\b|\baio\b"),
        ("モーター", r"\bmotors?\b"), ("GPS", r"\bgps\b")]

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (personal price list)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")

def classify(title, ptype):
    text = f"{title} {ptype}".lower()
    if re.search(SKIP, text):
        return None
    # ショップの商品タイプを優先し、次に商品名で判定
    for target in (ptype.lower(), title.lower()):
        for name, pat in CATS:
            if re.search(pat, target):
                return name
    return "その他"

def shopify(shop, base):
    out = []
    for page in range(1, 61):
        products = json.loads(get(f"{base}/products.json?limit=250&page={page}"))["products"]
        if not products:
            break
        for p in products:
            prices = [float(v["price"]) for v in p["variants"] if v.get("available")]
            cat = classify(p["title"], p.get("product_type") or "")
            if prices and cat and min(prices) > 0:
                img = p["images"][0]["src"] if p.get("images") else ""
                out.append(dict(c=cat, n=p["title"], p=min(prices), cur="USD", s=shop,
                                u=f"{base}/products/{p['handle']}", i=img))
        time.sleep(1)
    return out

def bahamut(pages):
    found = {}
    for page in pages:
        for url, body in re.findall(r'<a[^>]+href="([^"]*/items/\d+)"[^>]*>(.*?)</a>', get(page), re.S):
            text = html.unescape(re.sub(r"<[^>]+>", " ", body))
            m = re.search(r"(?:JPY|¥)\s*([\d,]+)", text)
            if not m or "SOLD OUT" in text:
                continue
            img = re.search(r'(?:data-src|src)="(https://[^"]+)"', body)
            url = urllib.request.urljoin(page, url)
            found[url] = dict(c="Bahamut", n=" ".join(text[:m.start()].split()), p=int(m[1].replace(",", "")),
                              cur="JPY", s="104 archit.", u=url, i=img[1] if img else "")
    return list(found.values())

def main():
    items, errors = [], []
    jobs = [(n, lambda n=n, b=b: shopify(n, b)) for n, b in SHOPS.items()]
    jobs.append(("104 archit.", lambda: bahamut(BAHAMUT)))
    for name, job in jobs:
        try:
            got = job()
            print(name, len(got))
            items += got
            if not got:
                errors.append(name)
        except Exception as e:
            print(name, "失敗:", e)
            errors.append(name)
    if not items:
        raise SystemExit("1件も取得できないため、前のサイトを残します")
    try:
        rate = json.loads(get("https://api.frankfurter.app/latest?from=USD&to=JPY"))["rates"]["JPY"]
    except Exception:
        rate = 162
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9)))
    pathlib.Path("site").mkdir(exist_ok=True)
    data = dict(updated=now.strftime("%Y-%m-%d %H:%M"), rate=rate, errors=errors, items=items)
    pathlib.Path("site/data.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    pathlib.Path("site/index.html").write_text(pathlib.Path("template.html").read_text(encoding="utf-8"), encoding="utf-8")

if __name__ == "__main__":
    main()
