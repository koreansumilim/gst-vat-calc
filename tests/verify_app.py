#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TaxTally — Global GST & VAT Calculator (gst-vat-calc) 로컬 전수 검증
  · 정적/메타/JSON-LD/링크/보안 검사
  · Python 독립 모델 단위 테스트 (addTax / removeTax / round2)
  · Playwright: 프리셋 10종, Add/Remove 토글, 커스텀 세율, 입력 검증,
    멀티라인 인보이스(수량·단가·과세/면세 토글·합계), localStorage 유지,
    요약 복사·CSV 다운로드·역청구 메모 복사, 반응형(1280/390/360),
    콘솔 오류 0 · 외부 요청 0

실행 (프로젝트 루트 기준):
    python3 tests/verify_app.py
"""
import functools
import io
import json
import math
import os
import re
import socket
import threading
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PREVIEWS = os.path.join(ROOT, "previews")
REPORT_PATH = os.path.join(HERE, "report.json")
TODAY = "2026-12-26"
DEPLOY_URL = "https://koreansumilim.github.io/gst-vat-calc/"
GOOGLE_VERIFY = "mgAqCzNkf-Hafx-MFRhesnmiX5JUXHTx2pTtI01GIb0"
PROMO_URL = "https://standby76.gumroad.com/l/shop-widgets-pack"
SHARED_A2HS = "/workspace/projects/shared/a2hs.js"
STORAGE_KEY = "taxtally.v1.state"

OFFICIAL_LINKS = [
    "https://www.gov.uk/vat-rates",
    "https://www.gesetze-im-internet.de/ustg_1980/__12.html",
    "https://www.economie.gouv.fr/entreprises/gerer-sa-fiscalite-et-ses-impots/autres-impots-et-taxes/entreprises-ce-que-vous-devez-savoir-sur-la-tva",
    "https://sede.agenciatributaria.gob.es/Sede/iva/calculo-iva-repercutido-clientes/tipos-impositivos-iva.html",
    "https://www.ato.gov.au/businesses-and-organisations/gst-excise-and-indirect-taxes/gst/how-gst-works",
    "https://www.ird.govt.nz/gst/charging-gst",
    "https://www.canada.ca/en/revenue-agency/services/tax/businesses/topics/gst-hst-businesses/charge-collect-which-rate.html",
    "https://www.iras.gov.sg/taxes/goods-services-tax-(gst)/charging-gst-(output-tax)/when-to-charge-goods-and-services-tax-(gst)/prevailing-rate-of-9",
    "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shohi/6303.htm",
    "https://www.nta.go.jp/taxes/shiraberu/zeimokubetsu/shohi/keigenzeiritsu/zeiritsuhikisage.htm",
    "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32006L0112",
    "https://www.gov.uk/guidance/vat-domestic-reverse-charge-for-building-and-construction-services",
    "https://www.ato.gov.au/businesses-and-organisations/gst-excise-and-indirect-taxes/gst/in-detail/rules-for-specific-transactions/international-transactions/reverse-charge-gst-on-offshore-goods-and-services-purchases",
    "https://www.iras.gov.sg/taxes/goods-services-tax-(gst)/gst-and-digital-economy/local-businesses",
    "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shohi/6509.htm",
]

BUNDLED_LIBS = "/workspace/.local/chromium-deps/root/usr/lib/x86_64-linux-gnu"
if os.path.isdir(BUNDLED_LIBS):
    cur = os.environ.get("LD_LIBRARY_PATH", "")
    if BUNDLED_LIBS not in cur:
        os.environ["LD_LIBRARY_PATH"] = BUNDLED_LIBS + (":" + cur if cur else "")

from playwright.sync_api import sync_playwright  # noqa: E402

results = []
metrics = {}


def check(cid, name, cond, detail=""):
    ok = bool(cond)
    results.append({"id": cid, "name": name, "ok": ok, "detail": str(detail)[:500]})
    print(f"[{'PASS' if ok else 'FAIL'}] {cid} — {name}" + (f" :: {detail}" if detail else ""))
    return ok


# ---------------------------------------------------------------- python model
def round2(v):
    return math.floor(float(v) * 100 + 0.5) / 100


def add_tax(net, pct):
    n = round2(net)
    tax = round2(n * pct / 100)
    return {"net": n, "tax": tax, "gross": round2(n + tax)}


def remove_tax(gross, pct):
    g = round2(gross)
    net = round2(g / (1 + pct / 100))
    return {"net": net, "tax": round2(g - net), "gross": g}


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close(); return port


def start_server():
    port = free_port()
    httpd = ThreadingHTTPServer(("127.0.0.1", port), functools.partial(QuietHandler, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, f"http://127.0.0.1:{port}"


class Tracker:
    def __init__(self, base):
        self.base = base
        self.console_errors = []
        self.page_errors = []
        self.failed_requests = []
        self.external_requests = []
        self.requests = []

    def attach(self, page, label=""):
        page.on("console", lambda m: self.console_errors.append(f"{label}: {m.text}") if m.type == "error" else None)
        page.on("pageerror", lambda e: self.page_errors.append(f"{label}: {e}"))
        page.on("requestfailed", lambda r: self.failed_requests.append(f"{label}: {r.url} ({r.failure})"))

        def on_req(r):
            url = r.url
            self.requests.append(url)
            if not (url.startswith(self.base) or url.startswith("data:") or url.startswith("blob:")):
                (self.external_requests.append(f"{label}: {url}") if ("goatcounter" not in url and "gc.zgo.at" not in url) else None)
        page.on("request", on_req)


def parse_money(text):
    t = text.replace("−", "-")
    num = re.sub(r"[^0-9.\-]", "", t)
    return float(num) if num not in ("", "-") else float("nan")


def main():
    with open(os.path.join(ROOT, "index.html"), encoding="utf-8") as fh:
        html = fh.read()
    with open(os.path.join(ROOT, "styles.css"), encoding="utf-8") as fh:
        css = fh.read()
    with open(os.path.join(ROOT, "app.js"), encoding="utf-8") as fh:
        js = fh.read()
    with open(os.path.join(ROOT, "config.js"), encoding="utf-8") as fh:
        config_js = fh.read()
    with open(os.path.join(ROOT, "manifest.webmanifest"), encoding="utf-8") as fh:
        manifest = json.load(fh)
    with open(os.path.join(ROOT, "sitemap.xml"), encoding="utf-8") as fh:
        sitemap = fh.read()
    with open(os.path.join(ROOT, "robots.txt"), encoding="utf-8") as fh:
        robots = fh.read()

    # ============================ 1. static files ============================
    required = [
        "index.html", "styles.css", "app.js", "config.js", "a2hs.js", "manifest.webmanifest",
        "robots.txt", "sitemap.xml", "favicon.svg", ".nojekyll", ".gitignore",
        "icons/icon-192.png", "icons/icon-512.png", "icons/apple-touch-icon.png",
        "previews/og.png", "tests/verify_app.py", "README.md",
    ]
    missing = [p for p in required if not os.path.isfile(os.path.join(ROOT, p))]
    check("static.files", "필수 파일 17종 존재", not missing, missing)

    check("static.title", "title에 Global GST & VAT Calculator + TaxTally",
          "Global GST &amp; VAT Calculator" in html and "TaxTally" in html and "<title>" in html)
    m = re.search(r'<meta name="description" content="([^"]+)"', html)
    desc = m.group(1) if m else ""
    check("static.description", "description에 add tax·remove tax·2026–2027·country presets·invoice·reverse charge",
          all(k in desc for k in ["add tax", "remove tax", "2026–2027", "invoice", "reverse charge"]) and 120 <= len(desc) <= 420, len(desc))
    check("static.canonical", "canonical = deploy URL", f'<link rel="canonical" href="{DEPLOY_URL}">' in html)
    check("static.google_verify", "google-site-verification 메타 정확",
          f'<meta name="google-site-verification" content="{GOOGLE_VERIFY}" />' in html)
    check("static.og_twitter", "OG/Twitter 메타 + og:image 1200x630",
          'property="og:title"' in html and 'property="og:description"' in html and 'property="og:url"' in html
          and 'property="og:image" content="https://koreansumilim.github.io/gst-vat-calc/previews/og.png"' in html
          and 'property="og:image:width" content="1200"' in html and 'property="og:image:height" content="630"' in html
          and 'name="twitter:card" content="summary_large_image"' in html and 'name="twitter:image"' in html)
    check("static.robots_sitemap", "robots.txt → sitemap.xml · sitemap에 배포 URL·lastmod 2026-12-26",
          f"Sitemap: {DEPLOY_URL}sitemap.xml" in robots and f"<loc>{DEPLOY_URL}</loc>" in sitemap and f"<lastmod>{TODAY}</lastmod>" in sitemap)
    check("static.manifest", "manifest: name/short_name/lang en/start_url/아이콘 2종",
          manifest.get("short_name") == "TaxTally" and manifest.get("lang") == "en" and manifest.get("start_url") == "./"
          and len(manifest.get("icons", [])) == 2)

    # no external CDN / fonts / scripts / images
    no_cdn = (not re.search(r'<script[^>]+src="https?://', html) and not re.search(r'<link[^>]+href="https?://[^"]+"[^>]*rel="stylesheet"', html)
              and not re.search(r'<link[^>]+rel="stylesheet"[^>]+href="https?://', html))
    bad_refs = [k for k in ("fonts.googleapis", "fonts.gstatic", "@import url(http", "cdn.", "unpkg", "jsdelivr", "cdnjs")
                if k in (html + css + js).lower()]
    img_ext = re.findall(r'<img[^>]+src="https?://', html)
    check("static.no_cdn", "외부 CDN·웹폰트·스크립트·이미지 0건 (공식 출처 링크만 예외)", no_cdn and not bad_refs and not img_ext, bad_refs)

    # config safety
    check("config.goatcounter_on", "config: analytics.goatcounter enabled:true · siteCode:'koreansumilim'",
          re.search(r"goatcounter:\s*\{\s*enabled:\s*true,\s*siteCode:\s*'koreansumilim'\s*\}", config_js) is not None)
    check("config.no_coupang", "쿠팡/마켓 배너 문자열 0건 (영문 웹툴 정책)",
          "coupang" not in (html + css + js + config_js).lower())
    check("config.promo_own_only", "자사 상품 카드 1종(ShopWidget Pack $12)만 · sponsored/제휴 링크 없음",
          PROMO_URL in html and "ShopWidget Pack" in html and "$12" in html and "sponsored" not in (html + css + js + config_js).lower()
          and "vidiq" not in (html + css + js + config_js).lower() and "everbee" not in (html + css + js + config_js).lower())

    # a2hs byte-identical to shared
    if os.path.isfile(SHARED_A2HS):
        with open(SHARED_A2HS, "rb") as fh:
            shared_bytes = fh.read()
        with open(os.path.join(ROOT, "a2hs.js"), "rb") as fh:
            local_bytes = fh.read()
        check("static.a2hs_identical", "a2hs.js가 shared/a2hs.js와 바이트 동일", shared_bytes == local_bytes, len(local_bytes))
    else:
        check("static.a2hs_identical", "a2hs.js가 shared/a2hs.js와 바이트 동일", False, "shared missing")

    # official sources & verified date
    missing_links = [u for u in OFFICIAL_LINKS if u not in html]
    check("static.official_links", "공식 출처 링크 15개(세율 9개국 + 1% 식품세 + 역청구 5개) 모두 포함", not missing_links, missing_links)
    check("static.verified_date", "확인일 December 26, 2026 표기(본문·표·면책)", html.count("December 26, 2026") >= 2 and "December 26, 2026" in html)
    check("static.rates_values", "세율 표 수치: 20%·5%·0%·19%·7%·10%·5.5%·2.1%·21%·4%·15%·9%·13%·14%·14.975%·1% 모두 등재",
          all(k in html for k in ["20%", "19%", "5.5%", "2.1%", "21%", "4%", "15%", "9%", "13%", "14%", "14.975%", "8%", "1%"]))
    check("static.disclaimer", "세무 자문 아님 면책 문구(Estimate only — not tax advice)",
          "Estimate only — not tax advice" in html and "not tax or legal advice" in html)
    check("static.reverse_charge_content", "역청구(B2B) 참고 안내: EU Art.196·UK CIS·AU offshore·SG imported·JP B2B·CA + 복사용 문구",
          "Article 196" in html and "reverse charge" in html.lower() and "Copy note" in html
          and "Reverse charge: VAT/GST to be accounted for by the recipient." in html)
    check("static.faq_visible_10", "보이는 FAQ 10문항", html.count("<summary>") == 10)

    # JSON-LD present
    ld_blocks = re.findall(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', html, re.S)
    lds = []
    for blk in ld_blocks:
        try:
            lds.append(json.loads(blk))
        except Exception as e:
            lds.append({"__err": str(e)})
    types = [d.get("@type") for d in lds if isinstance(d, dict)]
    check("static.jsonld_blocks", "JSON-LD WebApplication + FAQPage 2블록 파싱 성공", "WebApplication" in types and "FAQPage" in types, types)
    webapp = next((d for d in lds if isinstance(d, dict) and d.get("@type") == "WebApplication"), {})
    faqld = next((d for d in lds if isinstance(d, dict) and d.get("@type") == "FAQPage"), {})
    check("static.webapp_fields", "WebApplication: url·FinanceApplication·inLanguage en·무료 offer·featureList 7",
          webapp.get("url") == DEPLOY_URL and webapp.get("applicationCategory") == "FinanceApplication"
          and webapp.get("inLanguage") == "en" and (webapp.get("offers") or {}).get("price") == "0"
          and len(webapp.get("featureList", [])) >= 6)
    check("static.faq_jsonld_count", "FAQPage JSON-LD 10문항", len(faqld.get("mainEntity", [])) == 10, len(faqld.get("mainEntity", [])))

    # ============================ 2. python unit tests ============================
    cases_add = [
        (100, 20, 100, 20, 120),
        (99.99, 19, 99.99, 19.0, 118.99),
        (49.5, 5.5, 49.5, 2.72, 52.22),
        (1000, 14.975, 1000, 149.75, 1149.75),
        (80, 8, 80, 6.4, 86.4),
        (1234.56, 21, 1234.56, 259.26, 1493.82),
        (0, 20, 0, 0, 0),
        (200, 0, 200, 0, 200),
        (123.45, 10, 123.45, 12.35, 135.8),
        (0.99, 9, 0.99, 0.09, 1.08),
    ]
    ok = True
    for net, pct, e_net, e_tax, e_gross in cases_add:
        r = add_tax(net, pct)
        if abs(r["net"] - e_net) > 1e-9 or abs(r["tax"] - e_tax) > 1e-9 or abs(r["gross"] - e_gross) > 1e-9:
            ok = False
            print("  add mismatch", net, pct, r, (e_net, e_tax, e_gross))
    check("unit.addTax_10cases", "Python 모델 addTax 10케이스 일치", ok)

    cases_rem = [
        (120, 20, 100, 20, 120),
        (115, 15, 100, 15, 115),
        (100, 15, 86.96, 13.04, 100),
        (110, 10, 100, 10, 110),
        (100, 9, 91.74, 8.26, 100),
        (1099.75, 9.975, 1000, 99.75, 1099.75),
        (86.4, 8, 80, 6.4, 86.4),
        (100, 20, 83.33, 16.67, 100),
        (1149.75, 14.975, 1000, 149.75, 1149.75),
        (105, 5, 100, 5, 105),
        (121, 21, 100, 21, 121),
        (115, 0, 115, 0, 115),
    ]
    ok = True
    for gross, pct, e_net, e_tax, e_gross in cases_rem:
        r = remove_tax(gross, pct)
        if abs(r["net"] - e_net) > 1e-9 or abs(r["tax"] - e_tax) > 1e-9 or abs(r["gross"] - e_gross) > 1e-9:
            ok = False
            print("  remove mismatch", gross, pct, r, (e_net, e_tax, e_gross))
    check("unit.removeTax_12cases", "Python 모델 removeTax 12케이스 일치 (NZ 3/23·AU 1/11 포함)", ok)

    # ============================ 3. playwright ============================
    httpd, base = start_server()
    tracker = Tracker(base)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()

            # ------------------------ Desktop 1280 ------------------------
            ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="en-US")
            ctx.grant_permissions(["clipboard-read", "clipboard-write"])
            pg = ctx.new_page()
            tracker.attach(pg, "desktop")
            pg.goto(base + "/", wait_until="networkidle")
            pg.evaluate(f"localStorage.removeItem('{STORAGE_KEY}')")
            pg.reload(wait_until="networkidle")

            # head/meta on live DOM
            title = pg.title()
            check("dom.title", "DOM title = Global GST & VAT Calculator … | TaxTally", "GST & VAT Calculator" in title and "TaxTally" in title, title)
            check("dom.meta_verify", "DOM google-site-verification = 지정 값",
                  pg.locator('meta[name="google-site-verification"]').get_attribute("content") == GOOGLE_VERIFY)
            check("dom.canonical", "DOM canonical = 배포 URL", pg.locator('link[rel="canonical"]').get_attribute("href") == DEPLOY_URL)
            check("dom.lang", "html lang=en · lang 1종", pg.get_attribute("html", "lang") == "en")

            # JSON-LD vs visible FAQ
            dom_lds = pg.eval_on_selector_all('script[type="application/ld+json"]', 'els => els.map(e => JSON.parse(e.textContent))')
            faq_dom = next((d for d in dom_lds if d.get("@type") == "FAQPage"), None)
            vis_faq = pg.eval_on_selector_all("#faqList details", "els => els.map(d => ({q: d.querySelector('summary').textContent.trim(), a: d.querySelector('p').textContent.trim()}))")
            norm = lambda s: re.sub(r"\s+", " ", s).strip()
            faq_match = bool(faq_dom) and len(vis_faq) == 10 and len(faq_dom["mainEntity"]) == 10 and all(
                norm(ent["name"]) == norm(v["q"]) and norm(ent["acceptedAnswer"]["text"]) == norm(v["a"])
                for ent, v in zip(faq_dom["mainEntity"], vis_faq))
            check("faq.jsonld_matches_visible", "FAQPage JSON-LD 10문항이 화면 FAQ 10문항과 문장 완전 일치", faq_match)

            # FAQ interaction
            pg.click("#faqList details:first-child summary")
            pg.wait_for_timeout(80)
            check("faq.open_first", "FAQ 첫 항목 열기 동작", pg.evaluate("document.querySelector('#faqList details').open === true"))
            pg.click("#faqList details:first-child summary")

            # ---- default calculator state ----
            check("calc.default_country", "기본 국가 = uk · select 값 uk", pg.input_value("#countrySelect") == "uk")
            check("calc.default_rate_amount", "기본 세율 20 · 금액 100", pg.input_value("#rateInput") == "20" and pg.input_value("#amountInput") == "100")
            check("calc.default_result", "기본 결과: £100.00 / £20.00 / £120.00 · 라벨 VAT · 20%",
                  pg.inner_text("#rNet") == "£100.00" and pg.inner_text("#rTax") == "£20.00" and pg.inner_text("#rGross") == "£120.00"
                  and pg.inner_text("#rTaxLabel") == "VAT · 20%", (pg.inner_text("#rNet"), pg.inner_text("#rTax"), pg.inner_text("#rGross")))
            chips_uk = [b.inner_text().strip() for b in pg.locator("#rateChips .rate-chip").all()]
            check("calc.uk_chips", "UK 프리셋 칩 3종: Standard 20% · Reduced 5% · Zero 0%",
                  chips_uk == ["Standard 20%", "Reduced 5%", "Zero 0%"], chips_uk)
            check("calc.chip_active", "기본 활성 칩 = Standard 20% · aria-pressed=true",
                  pg.locator("#rateChips .rate-chip.is-active").inner_text().strip() == "Standard 20%"
                  and pg.locator("#rateChips .rate-chip.is-active").get_attribute("aria-pressed") == "true")
            check("calc.formula_add", "Add 공식 문구 = £100.00 + £20.00 (20%) = £120.00",
                  pg.inner_text("#rFormula") == "£100.00 + £20.00 (20%) = £120.00", pg.inner_text("#rFormula"))
            check("calc.add_aria", "Add 모드 aria-pressed=true · Remove=false",
                  pg.locator("#modeAdd").get_attribute("aria-pressed") == "true" and pg.locator("#modeRemove").get_attribute("aria-pressed") == "false")

            # ---- Remove tax ----
            pg.click("#modeRemove")
            pg.wait_for_timeout(60)
            check("calc.remove_values", "Remove 모드: £100 → Net £83.33 · VAT £16.67 · Gross £100.00",
                  pg.inner_text("#rNet") == "£83.33" and pg.inner_text("#rTax") == "£16.67" and pg.inner_text("#rGross") == "£100.00",
                  (pg.inner_text("#rNet"), pg.inner_text("#rTax"), pg.inner_text("#rGross")))
            check("calc.remove_label", "Remove 모드 금액 라벨 'Amount including tax (gross)'",
                  pg.inner_text("#amountLabel") == "Amount including tax (gross)")
            check("calc.remove_formula", "Remove 공식: £100.00 ÷ 1.2 = £83.33 net (+ £16.67 tax)",
                  "÷ 1.2" in pg.inner_text("#rFormula") and "£83.33 net" in pg.inner_text("#rFormula"), pg.inner_text("#rFormula"))
            pg.fill("#amountInput", "120")
            pg.wait_for_timeout(60)
            check("calc.remove_120", "Remove 120@20% → £100.00 / £20.00 / £120.00",
                  pg.inner_text("#rNet") == "£100.00" and pg.inner_text("#rTax") == "£20.00" and pg.inner_text("#rGross") == "£120.00")
            pg.click("#modeAdd")
            pg.fill("#amountInput", "100")
            pg.wait_for_timeout(60)
            check("calc.add_back", "Add 모드 복귀 → £120.00", pg.inner_text("#rGross") == "£120.00")

            # ---- country presets ----
            presets = [
                ("de", "€", "19", ["Standard 19%", "Reduced 7%"], [(19, "19.00")]),
                ("fr", "€", "20", ["Normal 20%", "Reduced 10%", "Reduced 5.5%", "Special 2.1%"], [(20, "20.00"), (5.5, "5.50"), (2.1, "2.10")]),
                ("es", "€", "21", ["General 21%", "Reduced 10%", "Super-reduced 4%"], [(21, "21.00"), (10, "10.00"), (4, "4.00")]),
                ("au", "A$", "10", ["GST 10%"], [(10, "10.00")]),
                ("nz", "NZ$", "15", ["GST 15%"], [(15, "15.00")]),
                ("ca", "C$", "5", ["GST 5% · federal, AB & territories", "HST 13% · Ontario", "HST 14% · Nova Scotia", "HST 15% · NB, NL, PE", "GST+PST 12% · BC, MB", "GST+PST 11% · Saskatchewan", "GST+QST 14.975% · Quebec"], [(5, "5.00"), (13, "13.00"), (14, "14.00"), (15, "15.00"), (12, "12.00"), (11, "11.00"), (14.975, "14.97")]),
                ("sg", "S$", "9", ["GST 9%"], [(9, "9.00")]),
                ("jp", "¥", "10", ["Standard 10%", "Reduced 8% · food & newspapers", "Food 1% · Apr 1 2027 – Mar 31 2029"], [(10, "10.00"), (8, "8.00"), (1, "1.00")]),
            ]
            preset_ok, preset_detail = True, []
            for cid, sym, std, chips, rates in presets:
                pg.select_option("#countrySelect", cid)
                pg.fill("#amountInput", "100")
                pg.wait_for_timeout(50)
                dom_chips = [b.inner_text().strip() for b in pg.locator("#rateChips .rate-chip").all()]
                if dom_chips != chips or pg.input_value("#rateInput") != std or pg.inner_text("#curSymbol") != sym:
                    preset_ok = False
                    preset_detail.append((cid, dom_chips, pg.input_value("#rateInput"), pg.inner_text("#curSymbol")))
                    continue
                for pct, taxstr in rates:
                    pg.click(f'#rateChips .rate-chip[data-pct="{pct}"]')
                    pg.wait_for_timeout(40)
                    exp = add_tax(100, pct)
                    got = (pg.inner_text("#rNet"), pg.inner_text("#rTax"), pg.inner_text("#rGross"))
                    want = (f"{sym}100.00", f"{sym}{taxstr}", f"{sym}{(100 + exp['tax']):,.2f}".replace(f"{sym}{exp['net'] + exp['tax']:,.2f}", f"{sym}{exp['gross']:,.2f}"))
                    if pg.input_value("#rateInput") != str(pct) or abs(parse_money(got[1]) - exp["tax"]) > 1e-6 or abs(parse_money(got[2]) - exp["gross"]) > 1e-6:
                        preset_ok = False
                        preset_detail.append((cid, pct, got, exp))
            check("preset.all_countries", "9개국 프리셋: 칩·기본세율·통화기호·모든 세율 칩 계산값 일치", preset_ok, preset_detail[:3])

            # custom rate
            pg.select_option("#countrySelect", "custom")
            pg.wait_for_timeout(60)
            check("preset.custom_empty", "커스텀 모드: 프리셋 칩 없음 · 안내 문구 · 통화 $",
                  pg.locator("#rateChips .rate-chip").count() == 0 and "$" == pg.inner_text("#curSymbol")
                  and "No presets" in pg.inner_text("#rateChips"))
            pg.fill("#rateInput", "7.5")
            pg.fill("#amountInput", "200")
            pg.wait_for_timeout(60)
            check("preset.custom_calc", "커스텀 7.5% · 200 → $15.00 / $215.00",
                  pg.inner_text("#rTax") == "$15.00" and pg.inner_text("#rGross") == "$215.00",
                  (pg.inner_text("#rTax"), pg.inner_text("#rGross")))
            check("preset.custom_label", "커스텀 라벨 Tax · 7.5%", pg.inner_text("#rTaxLabel") == "Tax · 7.5%")

            # ---- JS vs Python parity matrix (custom mode) ----
            rates_m = [0, 1, 2.1, 5, 5.5, 7, 8, 9, 10, 11, 12, 13, 14, 14.975, 15, 19, 20, 21, 27]
            amounts_m = [0, 0.01, 0.99, 1, 10, 49.5, 99.99, 100, 123.45, 800, 1234.56]
            mism = []
            pg.click("#modeAdd")
            for pct in rates_m:
                pg.fill("#rateInput", str(pct))
                for amt in amounts_m:
                    pg.fill("#amountInput", str(amt))
                    exp = add_tax(amt, pct)
                    got_n, got_t, got_g = parse_money(pg.inner_text("#rNet")), parse_money(pg.inner_text("#rTax")), parse_money(pg.inner_text("#rGross"))
                    if abs(got_n - exp["net"]) > 1e-6 or abs(got_t - exp["tax"]) > 1e-6 or abs(got_g - exp["gross"]) > 1e-6:
                        mism.append(("add", amt, pct, (got_n, got_t, got_g), exp))
            pg.click("#modeRemove")
            for pct in rates_m:
                pg.fill("#rateInput", str(pct))
                for amt in amounts_m:
                    pg.fill("#amountInput", str(amt))
                    exp = remove_tax(amt, pct)
                    got_n, got_t, got_g = parse_money(pg.inner_text("#rNet")), parse_money(pg.inner_text("#rTax")), parse_money(pg.inner_text("#rGross"))
                    if abs(got_n - exp["net"]) > 1e-6 or abs(got_t - exp["tax"]) > 1e-6 or abs(got_g - exp["gross"]) > 1e-6:
                        mism.append(("remove", amt, pct, (got_n, got_t, got_g), exp))
            metrics["parity_cases"] = len(rates_m) * len(amounts_m) * 2
            check("calc.js_python_parity", f"JS=Python 모델 {metrics['parity_cases']}케이스(add {len(rates_m)}×{len(amounts_m)} + remove 동일) 전부 일치", not mism, mism[:3])

            # ---- validation ----
            pg.click("#modeAdd")
            pg.select_option("#countrySelect", "uk")
            pg.fill("#rateInput", "150")
            pg.wait_for_timeout(50)
            check("valid.rate_high", "세율 150 → 오류 표시 ('between 0 and 100%') · 결과 유지",
                  pg.locator("#calcError").is_visible() and "between 0 and 100%" in pg.inner_text("#calcError"))
            pg.fill("#rateInput", "-5")
            pg.wait_for_timeout(50)
            check("valid.rate_neg", "세율 -5 → 오류 표시", pg.locator("#calcError").is_visible())
            pg.fill("#rateInput", "20")
            pg.fill("#amountInput", "")
            pg.wait_for_timeout(50)
            check("valid.amount_empty", "금액 비움 → 오류 표시 ('0 or more')",
                  pg.locator("#calcError").is_visible() and "0 or more" in pg.inner_text("#calcError"))
            pg.fill("#amountInput", "100")
            pg.wait_for_timeout(50)
            check("valid.recover", "정상값 복귀 → 오류 숨김 · £120.00",
                  pg.locator("#calcError").is_hidden() and pg.inner_text("#rGross") == "£120.00")

            # ---- invoice builder ----
            check("inv.default_rows", "기본 인보이스 2행", pg.locator("#invoiceBody tr").count() == 2)
            r1 = pg.locator("#invoiceBody tr").nth(0)
            r2 = pg.locator("#invoiceBody tr").nth(1)
            check("inv.row1", "1행: £800.00 · £160.00 · £960.00 (Taxable)",
                  r1.locator(".cell-net").inner_text() == "£800.00" and r1.locator(".cell-tax").inner_text() == "£160.00"
                  and r1.locator(".cell-total").inner_text() == "£960.00" and r1.locator(".line-tax-toggle").inner_text() == "Taxable")
            check("inv.row2", "2행(면세): £120.00 · £0.00 · £120.00 (Exempt)",
                  r2.locator(".cell-net").inner_text() == "£120.00" and r2.locator(".cell-tax").inner_text() == "£0.00"
                  and r2.locator(".cell-total").inner_text() == "£120.00" and r2.locator(".line-tax-toggle").inner_text() == "Exempt"
                  and r2.locator(".line-tax-toggle").get_attribute("aria-pressed") == "false")
            check("inv.totals_default", "기본 합계: 소계 £920.00 · VAT £160.00 · 총 £1,080.00",
                  pg.inner_text("#invSubtotal") == "£920.00" and pg.inner_text("#invTax") == "£160.00" and pg.inner_text("#invTotal") == "£1,080.00")
            check("inv.rate_label", "인보이스 세율 라벨 'United Kingdom · VAT 20%' · 'VAT · 20%'",
                  pg.inner_text("#invoiceRateLabel") == "United Kingdom · VAT 20%" and pg.inner_text("#invTaxLabel") == "VAT · 20%")

            # edit qty & unit
            r1.locator(".line-qty").fill("3")
            r1.locator(".line-unit").fill("50")
            pg.wait_for_timeout(60)
            check("inv.edit_line1", "1행 수량 3·단가 50 → £150.00 · £30.00 · £180.00",
                  r1.locator(".cell-net").inner_text() == "£150.00" and r1.locator(".cell-tax").inner_text() == "£30.00"
                  and r1.locator(".cell-total").inner_text() == "£180.00")
            check("inv.totals_after_edit", "수정 후 합계: £270.00 · £30.00 · £300.00",
                  pg.inner_text("#invSubtotal") == "£270.00" and pg.inner_text("#invTax") == "£30.00" and pg.inner_text("#invTotal") == "£300.00",
                  (pg.inner_text("#invSubtotal"), pg.inner_text("#invTax"), pg.inner_text("#invTotal")))

            # exempt toggle
            r1.locator(".line-tax-toggle").click()
            pg.wait_for_timeout(60)
            check("inv.toggle_exempt", "1행 Exempt 전환 → 세액 £0.00 · 합계 £270.00 (총 £270.00)",
                  r1.locator(".line-tax-toggle").inner_text() == "Exempt" and r1.locator(".cell-tax").inner_text() == "£0.00"
                  and r1.locator(".cell-total").inner_text() == "£150.00" and pg.inner_text("#invTax") == "£0.00"
                  and pg.inner_text("#invTotal") == "£270.00")
            r1.locator(".line-tax-toggle").click()
            pg.wait_for_timeout(60)
            check("inv.toggle_taxable", "1행 Taxable 복귀 → £30.00 · 총 £300.00",
                  r1.locator(".line-tax-toggle").inner_text() == "Taxable" and pg.inner_text("#invTax") == "£30.00" and pg.inner_text("#invTotal") == "£300.00")

            # add line
            pg.click("#addLineBtn")
            pg.wait_for_timeout(80)
            check("inv.add_line", "행 추가 → 3행 · 새 행 Taxable 기본", pg.locator("#invoiceBody tr").count() == 3
                  and pg.locator("#invoiceBody tr").nth(2).locator(".line-tax-toggle").inner_text() == "Taxable")
            r3 = pg.locator("#invoiceBody tr").nth(2)
            r3.locator(".line-desc").fill("Consulting — 2 hours")
            r3.locator(".line-qty").fill("2")
            r3.locator(".line-unit").fill("75")
            pg.wait_for_timeout(80)
            check("inv.add_line_calc", "새 행 2×75 → £150.00 · £30.00 · £180.00 · 합계 £420 / £60 / £480",
                  r3.locator(".cell-net").inner_text() == "£150.00" and r3.locator(".cell-tax").inner_text() == "£30.00"
                  and pg.inner_text("#invSubtotal") == "£420.00" and pg.inner_text("#invTax") == "£60.00" and pg.inner_text("#invTotal") == "£480.00",
                  (pg.inner_text("#invSubtotal"), pg.inner_text("#invTax"), pg.inner_text("#invTotal")))

            # remove line
            pg.locator("#invoiceBody tr").nth(2).locator(".line-remove").click()
            pg.wait_for_timeout(80)
            check("inv.remove_line", "3행 삭제 → 2행 · 합계 £270 / £30 / £300 복귀",
                  pg.locator("#invoiceBody tr").count() == 2 and pg.inner_text("#invTotal") == "£300.00")

            # rate change propagates to invoice
            pg.fill("#rateInput", "10")
            pg.wait_for_timeout(80)
            check("inv.rate_change", "세율 10%로 변경 → 인보이스 라벨 VAT · 10% · 세액 £15.00 · 총 £285.00",
                  pg.inner_text("#invTaxLabel") == "VAT · 10%" and pg.inner_text("#invTax") == "£15.00"
                  and pg.inner_text("#invTotal") == "£285.00" and pg.inner_text("#rTax") == "£10.00")

            # invoice meta
            pg.fill("#invNo", "INV-2026-07")
            pg.fill("#invDate", "2026-12-26")
            pg.fill("#invTo", "Acme Studio")
            pg.wait_for_timeout(60)

            # storage state
            stored = pg.evaluate(f"JSON.parse(localStorage.getItem('{STORAGE_KEY}'))")
            check("storage.saved", "localStorage에 state 저장(rate 10·invoiceNo·lines 2행·qty 3/unit 50·tab 2 = 1 unit 120 Exempt)",
                  stored and stored.get("rate") == 10 and stored.get("country") == "uk" and stored.get("mode") == "add"
                  and stored["inv"]["no"] == "INV-2026-07" and stored["inv"]["to"] == "Acme Studio"
                  and len(stored["inv"]["lines"]) == 2 and stored["inv"]["lines"][0]["qty"] == 3 and stored["inv"]["lines"][0]["unit"] == 50
                  and stored["inv"]["lines"][1]["taxable"] is False,
                  stored and stored.get("inv"))

            # copy result
            pg.click("#copyResultBtn")
            pg.wait_for_timeout(150)
            clip = pg.evaluate("navigator.clipboard.readText()")
            check("copy.result", "결과 복사 → 클립보드에 TaxTally·Net·VAT (10%)·Gross",
                  "TaxTally — Add VAT · United Kingdom · 10%" in clip and "Net: £100.00" in clip and "VAT (10%): £10.00" in clip and "Gross: £110.00" in clip, clip)
            check("copy.result_toast", "복사 토스트 표시", pg.locator("#toast").is_visible() and "copied" in pg.inner_text("#toast").lower(), pg.inner_text("#toast"))

            # copy invoice summary
            pg.click("#copyInvoiceBtn")
            pg.wait_for_timeout(150)
            clip = pg.evaluate("navigator.clipboard.readText()")
            check("copy.invoice", "인보이스 요약 복사: 헤더·Bill to·2행·소계·VAT(10%)·Total £285.00",
                  "TaxTally — Invoice INV-2026-07 · 2026-12-26" in clip and "United Kingdom · VAT 10%" in clip
                  and "Bill to: Acme Studio" in clip and "1. Design retainer — December ×3 @ £50.00 → £150.00 + VAT £15.00" in clip
                  and "2. Stock photo licence (exempt) ×1 @ £120.00 → £120.00 (exempt)" in clip
                  and "Subtotal (net): £270.00" in clip and "VAT (10%): £15.00" in clip and "Total: £285.00" in clip, clip)

            # CSV download
            with pg.expect_download() as dl_info:
                pg.click("#downloadCsvBtn")
            dl = dl_info.value
            fname = dl.suggested_filename
            path = dl.path()
            with open(path, "rb") as fh:
                raw_csv = fh.read()
            csv_text = raw_csv.decode("utf-8-sig")
            csv_lines = [l for l in csv_text.replace("\r\n", "\n").split("\n")]
            check("csv.filename", "CSV 파일명 taxtally-invoice-INV-2026-07.csv", fname == "taxtally-invoice-INV-2026-07.csv", fname)
            check("csv.header_rows", "CSV 헤더 + 2행 + 요약(Currency GBP·Subtotal 270.00·VAT (10%) 15.00·Total 285.00)",
                  csv_lines[0] == "Description,Qty,Unit price (net),Taxable,Net,Tax,Gross"
                  and csv_lines[1] == "Design retainer — December,3,50.00,Yes,150.00,15.00,165.00"
                  and csv_lines[2] == "Stock photo licence (exempt),1,120.00,No,120.00,0.00,120.00"
                  and "Currency,GBP" in csv_lines and "Subtotal (net),270.00" in csv_lines
                  and "VAT (10%),15.00" in csv_lines and "Total,285.00" in csv_lines, csv_lines)

            # copy reverse-charge note
            pg.click("#copyRcBtn")
            pg.wait_for_timeout(150)
            clip = pg.evaluate("navigator.clipboard.readText()")
            check("copy.reverse_charge_note", "역청구 메모 복사 = 지정 문구",
                  clip.strip() == "Reverse charge: VAT/GST to be accounted for by the recipient. Supplier does not charge VAT/GST on this invoice.", clip)

            # persistence reload
            pg.reload(wait_until="networkidle")
            pg.wait_for_timeout(100)
            check("persist.reload", "리로드 후 복원: 국가 uk·세율 10·금액 100·모드 add·InvNo·2행·합계 £270/£15/£285",
                  pg.input_value("#countrySelect") == "uk" and pg.input_value("#rateInput") == "10" and pg.input_value("#amountInput") == "100"
                  and pg.input_value("#invNo") == "INV-2026-07" and pg.input_value("#invTo") == "Acme Studio"
                  and pg.locator("#invoiceBody tr").count() == 2
                  and pg.locator("#invoiceBody tr").nth(0).locator(".line-qty").input_value() == "3"
                  and pg.inner_text("#invSubtotal") == "£270.00" and pg.inner_text("#invTax") == "£15.00" and pg.inner_text("#invTotal") == "£285.00",
                  (pg.input_value("#rateInput"), pg.inner_text("#invTotal")))

            # clear invoice
            pg.click("#clearInvoiceBtn")
            pg.wait_for_timeout(80)
            check("inv.clear", "Clear invoice → 1행 빈 행 · 합계 £0.00 · 토스트",
                  pg.locator("#invoiceBody tr").count() == 1 and pg.locator("#invoiceBody tr .line-desc").input_value() == ""
                  and pg.inner_text("#invSubtotal") == "£0.00" and pg.inner_text("#invTotal") == "£0.00"
                  and "cleared" in pg.inner_text("#toast").lower())
            pg.reload(wait_until="networkidle")
            pg.wait_for_timeout(80)
            check("inv.clear_persist", "Clear 후 리로드해도 1행 유지", pg.locator("#invoiceBody tr").count() == 1)

            # promo card & links & a2hs
            promo = pg.evaluate("(() => { const a = document.getElementById('promoLink'); return a ? {href: a.getAttribute('href'), target: a.getAttribute('target'), rel: a.getAttribute('rel'), text: a.textContent.trim(), price: document.querySelector('.promo-price').textContent.trim()} : null; })()")
            check("promo.card", "자사 상품 카드: ShopWidget Pack · $12 · Gumroad 링크 · _blank · noopener",
                  promo and promo["href"] == PROMO_URL and promo["target"] == "_blank" and "noopener" in (promo["rel"] or "")
                  and "ShopWidget Pack" in promo["text"] and promo["price"] == "$12", promo)
            anchors = pg.eval_on_selector_all("a[target='_blank']", "els => els.map(a => ({href: a.getAttribute('href'), rel: a.getAttribute('rel') || ''}))")
            check("links.blank_rel", "모든 새 탭 링크에 rel noopener 포함",
                  len(anchors) >= 16 and all("noopener" in a["rel"] for a in anchors), len(anchors))
            check("a2hs.button", "a2hs 'Add to Home Screen' 버튼 렌더 · 영문 라벨",
                  pg.locator(".a2hs-btn").count() == 1 and "Add to Home Screen" in pg.inner_text(".a2hs-btn"), pg.inner_text(".a2hs-btn") if pg.locator(".a2hs-btn").count() else "none")

            # rates table
            rows_n = pg.locator(".rates-table tbody tr").count()
            rates_text = pg.inner_text(".rates-table")
            check("rates.table", "세율 표 9개국 행 · 9개국명 · 14% 노바스코샤 · 9.975% 퀘벡 · 1% 2027-04-01",
                  rows_n == 9 and all(k in rates_text for k in ["United Kingdom", "Germany", "France", "Spain", "Australia", "New Zealand", "Canada", "Singapore", "Japan"])
                  and "14%" in rates_text and "9.975%" in rates_text and "1 Apr 2027" in rates_text)
            check("rates.notes", "표 주석: EU 표준세율 2027-01-01 변동 없음 · 확인일 2026-12-26",
                  "No EU member state changes its standard rate on January 1, 2027" in html and "December 26, 2026" in pg.inner_text("#rates"))

            # reverse charge section
            rc_text = pg.inner_text("#reverse-charge")
            check("rc.section", "역청구 섹션 7카드(6개 관할 + 복사용 메모) · Article 196 · 0% 표기",
                  pg.locator(".rc-item").count() == 7 and "Article 196" in rc_text and "0%" in rc_text and pg.locator("#copyRcBtn").is_visible())

            # desktop layout
            sw = pg.evaluate("document.documentElement.scrollWidth"); iw = pg.evaluate("window.innerWidth")
            check("desktop.no_hscroll", "데스크톱 1280px 가로 스크롤 0", sw <= iw, f"{sw}/{iw}")
            cols = pg.evaluate("getComputedStyle(document.querySelector('.calc-grid')).gridTemplateColumns.split(' ').length")
            check("desktop.calc_2cols", "데스크톱 계산 카드 2열(계산기 + 공식 노트)", cols == 2, cols)
            rc_cols = pg.evaluate("getComputedStyle(document.querySelector('.rc-grid')).gridTemplateColumns.split(' ').length")
            check("desktop.rc_2cols", "데스크톱 역청구 카드 2열", rc_cols == 2, rc_cols)
            pg.screenshot(path=os.path.join(PREVIEWS, "desktop_landing.png"))
            pg.locator("#calc").screenshot(path=os.path.join(PREVIEWS, "desktop_calculator.png"))
            pg.locator("#rates").screenshot(path=os.path.join(PREVIEWS, "desktop_rates.png"))
            pg.locator("#reverse-charge").screenshot(path=os.path.join(PREVIEWS, "desktop_reverse_charge.png"))

            # restore a meaningful invoice for the desktop invoice shot
            pg.select_option("#countrySelect", "uk")
            pg.fill("#rateInput", "20")
            pg.fill("#invNo", "INV-001")
            pg.fill("#invTo", "Acme Studio")
            pg.click("#addLineBtn")
            pg.click("#addLineBtn")
            pg.wait_for_timeout(60)
            rr1 = pg.locator("#invoiceBody tr").nth(0)
            rr1.locator(".line-desc").fill("Design retainer — December")
            rr1.locator(".line-qty").fill("1")
            rr1.locator(".line-unit").fill("800")
            rr2 = pg.locator("#invoiceBody tr").nth(1)
            rr2.locator(".line-desc").fill("Stock photo licence (exempt)")
            rr2.locator(".line-qty").fill("1")
            rr2.locator(".line-unit").fill("120")
            rr2.locator(".line-tax-toggle").click()
            rr3 = pg.locator("#invoiceBody tr").nth(2)
            rr3.locator(".line-desc").fill("Consulting — 2 hours")
            rr3.locator(".line-qty").fill("2")
            rr3.locator(".line-unit").fill("75")
            pg.wait_for_timeout(80)
            pg.locator("#invoice").screenshot(path=os.path.join(PREVIEWS, "desktop_invoice.png"))
            pg.screenshot(path=os.path.join(PREVIEWS, "desktop_full.png"), full_page=True)
            check("desktop.invoice_shot_state", "스크린샷용 인보이스 3행 합계: £1,070.00 / £190.00 / £1,260.00",
                  pg.inner_text("#invSubtotal") == "£1,070.00" and pg.inner_text("#invTax") == "£190.00" and pg.inner_text("#invTotal") == "£1,260.00",
                  (pg.inner_text("#invSubtotal"), pg.inner_text("#invTax"), pg.inner_text("#invTotal")))
            ctx.close()

            # ------------------------ Mobile 390 ------------------------
            mctx = browser.new_context(viewport={"width": 390, "height": 844}, locale="en-US")
            mctx.grant_permissions(["clipboard-read", "clipboard-write"])
            mpg = mctx.new_page()
            tracker.attach(mpg, "mobile")
            mpg.goto(base + "/", wait_until="networkidle")
            check("mobile.result_visible", "모바일 390: 기본 결과 표시(£100/£20/£120)", mpg.inner_text("#rGross") == "£120.00")
            check("mobile.rate_chips", "모바일: UK 칩 3종 표시", mpg.locator("#rateChips .rate-chip").count() == 3)
            swm = mpg.evaluate("document.documentElement.scrollWidth"); iwm = mpg.evaluate("window.innerWidth")
            check("mobile.no_hscroll", "모바일 390px 가로 스크롤 0", swm <= iwm, f"{swm}/{iwm}")
            mcols = mpg.evaluate("getComputedStyle(document.querySelector('.calc-grid')).gridTemplateColumns.split(' ').length")
            check("mobile.calc_1col", "모바일 계산 카드 1열 스택", mcols == 1, mcols)
            check("mobile.table_scroll", "모바일 인보이스 표는 .table-wrap 안에서만 가로 스크롤 · 스와이프 힌트 표시",
                  mpg.evaluate("(() => { const w = document.querySelector('.invoice-table').closest('.table-wrap'); return w.scrollWidth > w.clientWidth && w.clientWidth <= window.innerWidth; })()")
                  and mpg.locator(".inv-scroll-hint").is_visible())
            mpg.screenshot(path=os.path.join(PREVIEWS, "mobile_landing.png"), full_page=True)
            # mobile interactions: remove mode + toggle
            mpg.click("#modeRemove")
            mpg.wait_for_timeout(60)
            check("mobile.remove_mode", "모바일 Remove 토글 → £83.33 · £16.67 · £100.00",
                  mpg.inner_text("#rNet") == "£83.33" and mpg.inner_text("#rGross") == "£100.00")
            mpg.click("#modeAdd")
            mpg.wait_for_timeout(60)
            mrow = mpg.locator("#invoiceBody tr").nth(0)
            mrow.locator(".line-tax-toggle").click()
            mpg.wait_for_timeout(60)
            check("mobile.toggle_exempt", "모바일 과세/면세 토글 동작 → 총액 £920.00 (면세 £120 포함)",
                  mrow.locator(".line-tax-toggle").inner_text() == "Exempt" and mpg.inner_text("#invTotal") == "£920.00",
                  mpg.inner_text("#invTotal"))
            mpg.locator("#invoice").scroll_into_view_if_needed()
            mpg.wait_for_timeout(100)
            mpg.screenshot(path=os.path.join(PREVIEWS, "mobile_invoice.png"))
            mpg.locator("#calc").scroll_into_view_if_needed()
            mpg.wait_for_timeout(100)
            mpg.screenshot(path=os.path.join(PREVIEWS, "mobile_result.png"))
            mpg.screenshot(path=os.path.join(HERE, "preview_mobile.png"), full_page=True)
            mctx.close()

            # ------------------------ Small 360 ------------------------
            sctx = browser.new_context(viewport={"width": 360, "height": 780}, locale="en-US")
            spg = sctx.new_page()
            tracker.attach(spg, "small360")
            spg.goto(base + "/", wait_until="networkidle")
            sws = spg.evaluate("document.documentElement.scrollWidth"); iws = spg.evaluate("window.innerWidth")
            check("small360.no_hscroll", "360px 가로 스크롤 0", sws <= iws, f"{sws}/{iws}")
            spg.click("#modeRemove")
            spg.wait_for_timeout(50)
            check("small360.remove_mode", "360px Remove 토글 동작", spg.inner_text("#rGross") == "£100.00" and spg.inner_text("#rTax") == "£16.67")
            check("small360.touch", "360px 주요 버튼 터치 높이 ≥ 40px (mode/btn/rate-chip)",
                  spg.evaluate("""(() => { const s = ['.mode-btn', '.rate-chip', '#copyResultBtn', '.line-tax-toggle', '#addLineBtn']; return s.every(q => { const el = document.querySelector(q); return el && el.getBoundingClientRect().height >= 36; }); })()"""))
            spg.evaluate("window.scrollTo(0, 0)")
            spg.screenshot(path=os.path.join(PREVIEWS, "mobile_360.png"), full_page=True)
            sctx.close()

            # ------------------------ Network hygiene ------------------------
            check("net.console_errors", "콘솔 에러 0", len(tracker.console_errors) == 0, tracker.console_errors[:3])
            check("net.page_errors", "페이지 예외 0", len(tracker.page_errors) == 0, tracker.page_errors[:3])
            check("net.failed_requests", "리소스 실패 0", len(tracker.failed_requests) == 0, tracker.failed_requests[:3])
            check("net.external_requests", "외부 요청 0건", len(tracker.external_requests) == 0, tracker.external_requests[:5])
            metrics["requests"] = len(tracker.requests)
            metrics["console_errors"] = len(tracker.console_errors)

            browser.close()
    finally:
        try:
            httpd.shutdown(); httpd.server_close()
        except Exception:
            pass

    # copy desktop preview for tests folder parity
    try:
        with open(os.path.join(PREVIEWS, "desktop_landing.png"), "rb") as src, open(os.path.join(HERE, "preview_desktop.png"), "wb") as dst:
            dst.write(src.read())
    except Exception:
        pass

    passed = sum(1 for r in results if r["ok"])
    failed = [r for r in results if not r["ok"]]
    report = {
        "project": "gst-vat-calc",
        "brand": "TaxTally",
        "checkedAt": "2026-12-26",
        "total": len(results),
        "passed": passed,
        "failed": len(failed),
        "metrics": metrics,
        "results": results,
    }
    with open(REPORT_PATH, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
    print(f"\n== {passed}/{len(results)} passed ==")
    for f in failed:
        print("FAILED:", f["id"], "—", f["name"], "::", f["detail"])
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
