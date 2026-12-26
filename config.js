/* ==========================================================================
   TaxTally — Global GST & VAT Calculator (Add / Remove Tax + Invoice Builder)
   --------------------------------------------------------------------------
   Edit this file to change links or the analytics slot; everything else lives
   in app.js (rates, rounding, invoice logic).

   1) siteUrl — deploy URL (canonical · og:url · share text)
   2) analytics.goatcounter — visitor stats slot (GoatCounter, cookie-less, private dashboard)
      · enabled:true · siteCode:'koreansumilim' with owner approval (2026-12-26)
   3) promoCard — our own product card at the bottom (English tool: own product
      only — no marketplace banners and no third-party affiliate links)
   4) No shopping-network or marketplace banners on English tools (team policy)
   ========================================================================== */

window.TAXTALLY_CONFIG = {
  siteName: 'TaxTally — Global GST & VAT Calculator',
  publisherName: 'TaxTally',
  updated: '2026-12-26',

  /* deploy URL */
  siteUrl: 'https://koreansumilim.github.io/gst-vat-calc/',

  /* visitor analytics slot — enabled 2026-12-26 with owner approval (cookie-less, private dashboard) */
  analytics: {
    goatcounter: {
      enabled: true,
      siteCode: 'koreansumilim'
    }
  },

  /* own-product card at the bottom — own product only */
  promoCard: {
    enabled: true,
    kicker: 'Our tool · for small stores',
    title: 'ShopWidget Pack — five small storefront widgets you can drop into any shop',
    description: 'ShopWidget Pack is our one-time $12 kit of 5 copy-paste storefront widgets — countdown bar, free-shipping bar, sales toast, sticky mobile CTA and review slider — that works on any small store without code.',
    bullets: ['5 copy-paste widgets', 'Works with any store', 'One-time $12'],
    price: '$12',
    ctaLabel: 'See ShopWidget Pack ($12)',
    url: 'https://standby76.gumroad.com/l/shop-widgets-pack',
    note: 'One-time payment · Instant download · Made by Seoul Local Lab',
    rel: 'noopener'
  }
};
