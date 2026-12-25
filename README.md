# TaxTally — Global GST & VAT Calculator (Add / Remove Tax + Invoice Builder)

Free web tool. GitHub Pages `koreansumilim/gst-vat-calc` → https://koreansumilim.github.io/gst-vat-calc/

## Layout

- `index.html` — soft coral · pale teal · cream · dusty lilac **invoice / note card** layout. `<head>` has `google-site-verification`, OG/Twitter, JSON-LD (WebApplication + FAQPage 10 questions matching the visible FAQ).
- `styles.css` — receipt-style result note (dashed paper + tape), invoice table, rate table, pastel system-font design; 1280 / 390 / 360px safe.
- `app.js` — `window.TaxTally` engine. `COUNTRIES` holds the 2026–2027 presets (UK, DE, FR, ES, AU, NZ, CA, SG, JP, custom), `addTax` / `removeTax` / `round2` / `money`. Invoice builder state is saved to `localStorage` under `taxtally.v1.state`.
- `config.js` — `window.TAXTALLY_CONFIG` (siteUrl, GoatCounter slot `enabled:false, siteCode:''`, own product card only — no marketplace banners and no affiliate links).
- `a2hs.js` — byte-identical to `projects/shared/a2hs.js` (Add to Home Screen button). `favicon.svg`, `manifest.webmanifest`, `icons/`.
- `tests/verify_app.py` — local Playwright + Python-model verification (98 checks) → `tests/report.json`.
- `previews/` — og.png (1200×630) + desktop/mobile screenshots.
- `robots.txt`, `sitemap.xml` (lastmod 2026-12-26), `.nojekyll`.

## Formulas

- **Add tax**: `tax = round2(net × rate ÷ 100)`, `gross = net + tax`
- **Remove tax**: `net = round2(gross ÷ (1 + rate ÷ 100))`, `tax = gross − net`
- Invoice line: `net = round2(qty × unit)`, `tax = taxable ? round2(net × rate ÷ 100) : 0` — rounded per line, then summed (half-up to the cent).

## Rates (verified 2026-12-26 from official tax authorities)

| Country | Tax | Standard | Reduced / other | Source |
| --- | --- | --- | --- | --- |
| United Kingdom | VAT | 20% | 5% · 0% (zero-rated; some exempt) | gov.uk/vat-rates |
| Germany | VAT (USt) | 19% | 7% (§ 12 UStG list) | gesetze-im-internet.de UStG § 12 |
| France | TVA | 20% | 10% · 5.5% · 2.1% special | economie.gouv.fr — TVA |
| Spain | IVA | 21% | 10% · 4% (Canary Islands IGIC 7%) | sede.agenciatributaria.gob.es |
| Australia | GST | 10% | 1/11 of the GST-inclusive price; GST-free supplies | ato.gov.au — How GST works |
| New Zealand | GST | 15% | price × 3 ÷ 23 | ird.govt.nz — Charging GST |
| Canada | GST/HST | 5% federal | ON HST 13% · NS HST 14% (from 1 Apr 2025) · NB/NL/PE 15% · BC & MB 5%+7% · SK 5%+6% · QC 5%+9.975% QST · AB & territories 5% | canada.ca — GST/HST rates |
| Singapore | GST | 9% (since 1 Jan 2024) | 0% zero-rated exports; financial & residential exempt | iras.gov.sg — Prevailing GST rate |
| Japan | Consumption tax | 10% | 8% food & newspapers; **1% food from 1 Apr 2027 to 31 Mar 2029** (law passed 14 Dec 2026) | nta.go.jp No.6303 · 1% food rate |

No EU member state changes its standard rate on 1 January 2027 (TEDB check, Dec 2026).

## Reverse charge reference

EU Article 196 (2006/112/EC) · UK construction CIS reverse charge · Australia offshore reverse charge · Singapore imported services (from 1 Jan 2020) · Japan B2B digital services from non-residents · Canada (no general reverse charge). Copyable invoice note: “Reverse charge: VAT/GST to be accounted for by the recipient. Supplier does not charge VAT/GST on this invoice.”

## Monetization

| Slot | State | Placement |
| --- | --- | --- |
| ShopWidget Pack ($12) card | enabled | bottom `#promoCard`, `https://standby76.gumroad.com/l/shop-widgets-pack` (own product only) |
| Marketplace banners / affiliate links | none | — |
| GoatCounter | off | `config.js` `analytics.goatcounter { enabled:false, siteCode:'' }` until owner confirms |

## Verify

```bash
python3 tests/verify_app.py   # 98/98
```
