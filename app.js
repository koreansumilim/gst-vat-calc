/* ==========================================================================
   TaxTally — Global GST & VAT Calculator (app.js)
   --------------------------------------------------------------------------
   · No dependencies, no network calls. All state lives in localStorage.
   · Rates: see the reference table in index.html (checked 2026-12-26).
   · Formulas
       Add tax:    tax = round2(net × rate ÷ 100);  gross = net + tax
       Remove tax: net = round2(gross ÷ (1 + rate ÷ 100)); tax = gross − net
   ========================================================================== */
(function () {
  'use strict';

  var CFG = window.TAXTALLY_CONFIG || {};
  var STORAGE_KEY = 'taxtally.v1.state';

  /* ------------------------------------------------------------------ data */
  var COUNTRIES = [
    {
      id: 'uk', name: 'United Kingdom', flag: '🇬🇧', symbol: '£', currency: 'GBP', taxName: 'VAT',
      rates: [
        { chip: 'Standard 20%', pct: 20 },
        { chip: 'Reduced 5%', pct: 5 },
        { chip: 'Zero 0%', pct: 0 }
      ],
      note: 'UK VAT: standard 20% for most goods and services; reduced 5% for items such as children’s car seats and home energy; zero 0% for most food and children’s clothes.'
    },
    {
      id: 'de', name: 'Germany', flag: '🇩🇪', symbol: '€', currency: 'EUR', taxName: 'VAT',
      rates: [
        { chip: 'Standard 19%', pct: 19 },
        { chip: 'Reduced 7%', pct: 7 }
      ],
      note: 'Germany: 19% standard rate, 7% reduced rate for the goods and services listed in § 12 UStG (food, books, most restaurant meals).'
    },
    {
      id: 'fr', name: 'France', flag: '🇫🇷', symbol: '€', currency: 'EUR', taxName: 'TVA',
      rates: [
        { chip: 'Normal 20%', pct: 20 },
        { chip: 'Reduced 10%', pct: 10 },
        { chip: 'Reduced 5.5%', pct: 5.5 },
        { chip: 'Special 2.1%', pct: 2.1 }
      ],
      note: 'France: normal rate 20%, reduced rates 10% and 5.5%, special rate 2.1% (reimbursed medicines, press).'
    },
    {
      id: 'es', name: 'Spain', flag: '🇪🇸', symbol: '€', currency: 'EUR', taxName: 'IVA',
      rates: [
        { chip: 'General 21%', pct: 21 },
        { chip: 'Reduced 10%', pct: 10 },
        { chip: 'Super-reduced 4%', pct: 4 }
      ],
      note: 'Spain: general 21%, reduced 10%, super-reduced 4%. The Canary Islands use IGIC (7%) instead of IVA.'
    },
    {
      id: 'au', name: 'Australia', flag: '🇦🇺', symbol: 'A$', currency: 'AUD', taxName: 'GST',
      rates: [
        { chip: 'GST 10%', pct: 10 }
      ],
      note: 'Australia: GST is 10% — one-eleventh of the GST-inclusive price. Some food, health, education and export supplies are GST-free.'
    },
    {
      id: 'nz', name: 'New Zealand', flag: '🇳🇿', symbol: 'NZ$', currency: 'NZD', taxName: 'GST',
      rates: [
        { chip: 'GST 15%', pct: 15 }
      ],
      note: 'New Zealand: GST is 15%. The GST inside a GST-inclusive price is price × 3 ÷ 23.'
    },
    {
      id: 'ca', name: 'Canada', flag: '🇨🇦', symbol: 'C$', currency: 'CAD', taxName: 'GST/HST',
      rates: [
        { chip: 'GST 5% · federal, AB & territories', pct: 5 },
        { chip: 'HST 13% · Ontario', pct: 13 },
        { chip: 'HST 14% · Nova Scotia', pct: 14 },
        { chip: 'HST 15% · NB, NL, PE', pct: 15 },
        { chip: 'GST+PST 12% · BC, MB', pct: 12 },
        { chip: 'GST+PST 11% · Saskatchewan', pct: 11 },
        { chip: 'GST+QST 14.975% · Quebec', pct: 14.975 }
      ],
      note: 'Canada: federal GST 5%. HST provinces combine it with the provincial rate; BC, MB, SK and QC add PST/QST on the same pre-tax price (shown as the combined rate).'
    },
    {
      id: 'sg', name: 'Singapore', flag: '🇸🇬', symbol: 'S$', currency: 'SGD', taxName: 'GST',
      rates: [
        { chip: 'GST 9%', pct: 9 }
      ],
      note: 'Singapore: GST is 9% (since 1 Jan 2024). Exports and qualifying international services may be zero-rated; financial services and residential property are exempt.'
    },
    {
      id: 'jp', name: 'Japan', flag: '🇯🇵', symbol: '¥', currency: 'JPY', taxName: 'Consumption tax',
      rates: [
        { chip: 'Standard 10%', pct: 10 },
        { chip: 'Reduced 8% · food & newspapers', pct: 8 },
        { chip: 'Food 1% · Apr 1 2027 – Mar 31 2029', pct: 1 }
      ],
      note: 'Japan: standard 10%, reduced 8% (food & beverages excluding alcohol and dining out; weekly subscription newspapers). From Apr 1, 2027 to Mar 31, 2029, food & beverages drop to 1%.'
    },
    {
      id: 'custom', name: 'Custom rate', flag: '🌐', symbol: '$', currency: 'USD', taxName: 'Tax',
      rates: [],
      note: 'Custom mode: type any tax rate from 0 to 100% — for other countries, historic rates or blended rates.'
    }
  ];

  /* ---------------------------------------------------------------- helpers */
  function $(id) { return document.getElementById(id); }

  function round2(v) {
    return Math.round((Number(v) + Number.EPSILON) * 100) / 100;
  }

  function addTax(net, pct) {
    var n = round2(net);
    var tax = round2(n * pct / 100);
    return { net: n, tax: tax, gross: round2(n + tax) };
  }

  function removeTax(gross, pct) {
    var g = round2(gross);
    var net = round2(g / (1 + pct / 100));
    return { net: net, tax: round2(g - net), gross: g };
  }

  function money(v, symbol) {
    var n = Number(v);
    if (!isFinite(n)) n = 0;
    var neg = n < 0;
    var s = Math.abs(n).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    return (neg ? '−' : '') + symbol + s;
  }

  function pctText(p) {
    return String(Math.round(Number(p) * 1000) / 1000);
  }

  function qtyText(q) {
    return String(Math.round(Number(q) * 10000) / 10000);
  }

  function numOr(v, fallback) {
    var n = Number(v);
    return isFinite(n) && n >= 0 ? n : fallback;
  }

  function countryById(id) {
    for (var i = 0; i < COUNTRIES.length; i++) {
      if (COUNTRIES[i].id === id) return COUNTRIES[i];
    }
    return COUNTRIES[0];
  }

  function todayISO() {
    var d = new Date();
    var m = String(d.getMonth() + 1);
    var day = String(d.getDate());
    if (m.length < 2) m = '0' + m;
    if (day.length < 2) day = '0' + day;
    return d.getFullYear() + '-' + m + '-' + day;
  }

  /* ------------------------------------------------------------------ state */
  function defaultState() {
    return {
      mode: 'add',
      country: 'uk',
      rate: 20,
      amount: 100,
      inv: {
        no: 'INV-001',
        date: todayISO(),
        to: '',
        lines: [
          { desc: 'Design retainer — December', qty: 1, unit: 800, taxable: true },
          { desc: 'Stock photo licence (exempt)', qty: 1, unit: 120, taxable: false }
        ]
      }
    };
  }

  function loadState() {
    var d = defaultState();
    try {
      var raw = window.localStorage.getItem(STORAGE_KEY);
      if (!raw) return d;
      var s = JSON.parse(raw);
      if (!s || typeof s !== 'object') return d;
      if (s.mode === 'add' || s.mode === 'remove') d.mode = s.mode;
      if (typeof s.country === 'string' && countryById(s.country).id === s.country) d.country = s.country;
      if (typeof s.rate === 'number' && isFinite(s.rate) && s.rate >= 0 && s.rate <= 100) d.rate = s.rate;
      if (typeof s.amount === 'number' && isFinite(s.amount) && s.amount >= 0) d.amount = s.amount;
      if (s.inv && typeof s.inv === 'object') {
        if (typeof s.inv.no === 'string') d.inv.no = s.inv.no.slice(0, 24);
        if (typeof s.inv.date === 'string') d.inv.date = s.inv.date.slice(0, 10);
        if (typeof s.inv.to === 'string') d.inv.to = s.inv.to.slice(0, 80);
        if (Array.isArray(s.inv.lines)) {
          var lines = s.inv.lines.slice(0, 50).map(function (l) {
            var obj = l && typeof l === 'object' ? l : {};
            return {
              desc: typeof obj.desc === 'string' ? obj.desc.slice(0, 120) : '',
              qty: obj.qty === undefined ? 1 : numOr(obj.qty, 1),
              unit: obj.unit === undefined ? 0 : numOr(obj.unit, 0),
              taxable: obj.taxable !== false
            };
          });
          if (lines.length) d.inv.lines = lines;
        }
      }
    } catch (e) { /* unavailable storage → defaults */ }
    return d;
  }

  function saveState() {
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    } catch (e) { /* storage full or blocked — the page still works */ }
  }

  var state = loadState();
  var lineCalcs = [];

  /* -------------------------------------------------------------- DOM refs */
  var modeAdd = $('modeAdd'), modeRemove = $('modeRemove');
  var countrySelect = $('countrySelect');
  var rateChips = $('rateChips');
  var rateInput = $('rateInput');
  var amountInput = $('amountInput');
  var amountLabel = $('amountLabel');
  var curSymbol = $('curSymbol');
  var calcError = $('calcError');
  var rateNote = $('rateNote');
  var rNet = $('rNet'), rTax = $('rTax'), rGross = $('rGross');
  var rNetLabel = $('rNetLabel'), rTaxLabel = $('rTaxLabel'), rGrossLabel = $('rGrossLabel');
  var rFormula = $('rFormula');
  var copyResultBtn = $('copyResultBtn');

  var invoiceRateLabel = $('invoiceRateLabel');
  var invNo = $('invNo'), invDate = $('invDate'), invTo = $('invTo');
  var invoiceBody = $('invoiceBody');
  var addLineBtn = $('addLineBtn');
  var invSubtotal = $('invSubtotal'), invTax = $('invTax'), invTotal = $('invTotal');
  var invTaxLabel = $('invTaxLabel');
  var copyInvoiceBtn = $('copyInvoiceBtn'), downloadCsvBtn = $('downloadCsvBtn'), clearInvoiceBtn = $('clearInvoiceBtn');

  var copyRcBtn = $('copyRcBtn'), rcQuote = $('rcQuote');
  var toastEl = $('toast');

  /* ------------------------------------------------------------------ toast */
  var toastTimer = null;
  function toast(msg) {
    if (!toastEl) return;
    toastEl.textContent = msg;
    toastEl.hidden = false;
    toastEl.classList.add('is-visible');
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(function () {
      toastEl.classList.remove('is-visible');
      toastEl.hidden = true;
    }, 2200);
  }

  /* ------------------------------------------------------------------ input */
  function readRate() {
    var raw = String(rateInput.value).trim();
    if (raw === '') return NaN;
    var n = Number(raw);
    return isFinite(n) && n >= 0 && n <= 100 ? n : NaN;
  }

  function readAmount() {
    var raw = String(amountInput.value).trim();
    if (raw === '') return NaN;
    var n = Number(raw);
    return isFinite(n) && n >= 0 ? n : NaN;
  }

  function showError(msg) {
    if (!msg) {
      calcError.hidden = true;
      calcError.textContent = '';
      return;
    }
    calcError.textContent = msg;
    calcError.hidden = false;
  }

  /* ------------------------------------------------------------- rate chips */
  function renderChips() {
    var country = countryById(state.country);
    rateChips.innerHTML = '';
    if (!country.rates.length) {
      var p = document.createElement('p');
      p.className = 'rate-chips-empty';
      p.textContent = 'No presets for custom mode — type the rate in the % box.';
      rateChips.appendChild(p);
      return;
    }
    country.rates.forEach(function (r) {
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'rate-chip';
      b.setAttribute('data-pct', String(r.pct));
      var active = Math.abs(Number(state.rate) - r.pct) < 1e-9;
      if (active) b.classList.add('is-active');
      b.setAttribute('aria-pressed', active ? 'true' : 'false');
      b.textContent = r.chip;
      b.addEventListener('click', function () {
        state.rate = r.pct;
        rateInput.value = pctText(r.pct);
        renderChips();
        recalc(true);
      });
      rateChips.appendChild(b);
    });
  }

  /* --------------------------------------------------------------- calculator */
  function setMode(mode) {
    state.mode = mode === 'remove' ? 'remove' : 'add';
    var addOn = state.mode === 'add';
    modeAdd.classList.toggle('is-active', addOn);
    modeRemove.classList.toggle('is-active', !addOn);
    modeAdd.setAttribute('aria-pressed', addOn ? 'true' : 'false');
    modeRemove.setAttribute('aria-pressed', !addOn ? 'true' : 'false');
    amountLabel.textContent = addOn ? 'Amount before tax (net)' : 'Amount including tax (gross)';
  }

  function recalc(save) {
    var rate = readRate();
    var amount = readAmount();
    var errs = [];
    if (!isFinite(rate)) errs.push('Enter a tax rate between 0 and 100%.');
    if (!isFinite(amount)) errs.push('Enter an amount of 0 or more.');
    if (errs.length) {
      showError(errs.join(' '));
      return false;
    }
    showError('');

    state.rate = rate;
    state.amount = amount;

    var country = countryById(state.country);
    var symbol = country.symbol;
    var addOn = state.mode === 'add';
    var res = addOn ? addTax(amount, rate) : removeTax(amount, rate);

    rNet.textContent = money(res.net, symbol);
    rTax.textContent = money(res.tax, symbol);
    rGross.textContent = money(res.gross, symbol);

    rNetLabel.textContent = addOn ? 'Net (before tax)' : 'Net (tax removed)';
    rTaxLabel.textContent = country.taxName + ' · ' + pctText(rate) + '%';
    rGrossLabel.textContent = addOn ? 'Gross (tax included)' : 'Gross (as entered)';

    if (addOn) {
      rFormula.textContent = money(res.net, symbol) + ' + ' + money(res.tax, symbol) + ' (' + pctText(rate) + '%) = ' + money(res.gross, symbol);
    } else {
      var factor = Math.round((1 + rate / 100) * 10000) / 10000;
      rFormula.textContent = money(res.gross, symbol) + ' ÷ ' + factor + ' = ' + money(res.net, symbol) + ' net (+ ' + money(res.tax, symbol) + ' tax)';
    }

    updateInvoiceNumbers(rate);
    if (save) saveState();
    return true;
  }

  /* ------------------------------------------------------------ invoice rows */
  function makeEl(tag, cls, text) {
    var el = document.createElement(tag);
    if (cls) el.className = cls;
    if (text !== undefined && text !== null) el.textContent = text;
    return el;
  }

  function bindLineInput(input, index, key, isNumber) {
    input.addEventListener('input', function () {
      var line = state.inv.lines[index];
      if (!line) return;
      if (isNumber) line[key] = numOr(input.value, 0);
      else line[key] = input.value.slice(0, 120);
      updateInvoiceNumbers(readRate());
      saveState();
    });
  }

  function buildInvoiceRows() {
    invoiceBody.innerHTML = '';
    state.inv.lines.forEach(function (line, i) {
      var tr = document.createElement('tr');
      tr.setAttribute('data-index', String(i));

      var tdDesc = makeEl('td', 'col-desc');
      var inDesc = makeEl('input', 'line-input line-desc');
      inDesc.type = 'text';
      inDesc.value = line.desc;
      inDesc.maxLength = 120;
      inDesc.placeholder = 'Item or service';
      inDesc.setAttribute('aria-label', 'Description, line ' + (i + 1));
      inDesc.setAttribute('autocomplete', 'off');
      bindLineInput(inDesc, i, 'desc', false);
      tdDesc.appendChild(inDesc);
      tr.appendChild(tdDesc);

      var tdQty = makeEl('td', 'col-qty');
      var inQty = makeEl('input', 'line-input line-qty');
      inQty.type = 'number';
      inQty.min = '0';
      inQty.step = 'any';
      inQty.inputMode = 'decimal';
      inQty.value = qtyText(line.qty);
      inQty.setAttribute('aria-label', 'Quantity, line ' + (i + 1));
      bindLineInput(inQty, i, 'qty', true);
      tdQty.appendChild(inQty);
      tr.appendChild(tdQty);

      var tdUnit = makeEl('td', 'col-unit');
      var inUnit = makeEl('input', 'line-input line-unit');
      inUnit.type = 'number';
      inUnit.min = '0';
      inUnit.step = '0.01';
      inUnit.inputMode = 'decimal';
      inUnit.value = qtyText(line.unit);
      inUnit.setAttribute('aria-label', 'Unit price net, line ' + (i + 1));
      bindLineInput(inUnit, i, 'unit', true);
      tdUnit.appendChild(inUnit);
      tr.appendChild(tdUnit);

      var tdTax = makeEl('td', 'col-tax');
      var toggle = makeEl('button', 'line-tax-toggle ' + (line.taxable ? 'is-taxable' : 'is-exempt'), line.taxable ? 'Taxable' : 'Exempt');
      toggle.type = 'button';
      toggle.setAttribute('aria-pressed', line.taxable ? 'true' : 'false');
      toggle.setAttribute('aria-label', 'Tax treatment, line ' + (i + 1));
      toggle.addEventListener('click', function () {
        var ln = state.inv.lines[i];
        if (!ln) return;
        ln.taxable = !ln.taxable;
        toggle.textContent = ln.taxable ? 'Taxable' : 'Exempt';
        toggle.className = 'line-tax-toggle ' + (ln.taxable ? 'is-taxable' : 'is-exempt');
        toggle.setAttribute('aria-pressed', ln.taxable ? 'true' : 'false');
        updateInvoiceNumbers(readRate());
        saveState();
      });
      tdTax.appendChild(toggle);
      tr.appendChild(tdTax);

      tr.appendChild(makeEl('td', 'num-col cell-net', ''));
      tr.appendChild(makeEl('td', 'num-col cell-tax', ''));
      tr.appendChild(makeEl('td', 'num-col cell-total', ''));

      var tdRm = makeEl('td', 'col-remove');
      var rm = makeEl('button', 'line-remove', '×');
      rm.type = 'button';
      rm.setAttribute('aria-label', 'Remove line ' + (i + 1));
      rm.addEventListener('click', function () {
        if (state.inv.lines.length <= 1) {
          state.inv.lines = [{ desc: '', qty: 1, unit: 0, taxable: true }];
        } else {
          state.inv.lines.splice(i, 1);
        }
        buildInvoiceRows();
        updateInvoiceNumbers(readRate());
        saveState();
      });
      tdRm.appendChild(rm);
      tr.appendChild(tdRm);

      invoiceBody.appendChild(tr);
    });
    updateInvoiceNumbers(readRate());
  }

  function calcLines(rate) {
    var r = isFinite(rate) ? rate : 0;
    lineCalcs = state.inv.lines.map(function (line) {
      var net = round2(line.qty * line.unit);
      var tax = line.taxable ? round2(net * r / 100) : 0;
      return { net: net, tax: tax, total: round2(net + tax) };
    });
    var subtotal = 0, taxTotal = 0;
    lineCalcs.forEach(function (c) { subtotal = round2(subtotal + c.net); taxTotal = round2(taxTotal + c.tax); });
    return { lines: lineCalcs, subtotal: subtotal, tax: taxTotal, total: round2(subtotal + taxTotal) };
  }

  function updateInvoiceNumbers(rate) {
    var country = countryById(state.country);
    var symbol = country.symbol;
    var r = isFinite(rate) ? rate : state.rate;
    var calc = calcLines(r);

    var rows = invoiceBody.querySelectorAll('tr');
    for (var i = 0; i < rows.length; i++) {
      var c = calc.lines[i] || { net: 0, tax: 0, total: 0 };
      var cellNet = rows[i].querySelector('.cell-net');
      var cellTax = rows[i].querySelector('.cell-tax');
      var cellTotal = rows[i].querySelector('.cell-total');
      if (cellNet) cellNet.textContent = money(c.net, symbol);
      if (cellTax) cellTax.textContent = money(c.tax, symbol);
      if (cellTotal) cellTotal.textContent = money(c.total, symbol);
    }

    invSubtotal.textContent = money(calc.subtotal, symbol);
    invTax.textContent = money(calc.tax, symbol);
    invTotal.textContent = money(calc.total, symbol);
    invTaxLabel.textContent = country.taxName + ' · ' + pctText(r) + '%';
    invoiceRateLabel.textContent = country.name + ' · ' + country.taxName + ' ' + pctText(r) + '%';
  }

  /* ------------------------------------------------------------- copy & csv */
  function copyText(text, okMsg) {
    function fallback() {
      var ta = document.createElement('textarea');
      ta.value = text;
      ta.setAttribute('readonly', '');
      ta.style.position = 'fixed';
      ta.style.top = '-1000px';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.focus();
      ta.select();
      var ok = false;
      try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
      ta.remove();
      toast(ok ? okMsg : 'Copy failed — select the text and copy it manually.');
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () { toast(okMsg); }, fallback);
    } else {
      fallback();
    }
  }

  function buildResultText() {
    var rate = readRate(), amount = readAmount();
    if (!isFinite(rate) || !isFinite(amount)) return '';
    var country = countryById(state.country);
    var addOn = state.mode === 'add';
    var res = addOn ? addTax(amount, rate) : removeTax(amount, rate);
    return [
      'TaxTally — ' + (addOn ? 'Add ' : 'Remove ') + country.taxName + ' · ' + country.name + ' · ' + pctText(rate) + '%',
      'Net: ' + money(res.net, country.symbol),
      country.taxName + ' (' + pctText(rate) + '%): ' + money(res.tax, country.symbol),
      'Gross: ' + money(res.gross, country.symbol)
    ].join('\n');
  }

  function buildInvoiceText() {
    var country = countryById(state.country);
    var rate = readRate();
    if (!isFinite(rate)) rate = state.rate;
    var calc = calcLines(rate);
    var symbol = country.symbol;
    var out = [];
    out.push('TaxTally — Invoice ' + (state.inv.no || 'DRAFT') + ' · ' + (state.inv.date || ''));
    out.push(country.name + ' · ' + country.taxName + ' ' + pctText(rate) + '%');
    if (state.inv.to) out.push('Bill to: ' + state.inv.to);
    state.inv.lines.forEach(function (line, i) {
      var c = calc.lines[i];
      var head = (i + 1) + '. ' + (line.desc || 'Item') + ' ×' + qtyText(line.qty) + ' @ ' + money(line.unit, symbol) + ' → ' + money(c.net, symbol);
      if (line.taxable) head += ' + ' + country.taxName + ' ' + money(c.tax, symbol);
      else head += ' (exempt)';
      out.push(head);
    });
    out.push('Subtotal (net): ' + money(calc.subtotal, symbol));
    out.push(country.taxName + ' (' + pctText(rate) + '%): ' + money(calc.tax, symbol));
    out.push('Total: ' + money(calc.total, symbol));
    return out.join('\n');
  }

  function csvCell(v) {
    var s = String(v === undefined || v === null ? '' : v);
    if (/[",\n\r]/.test(s)) return '"' + s.replace(/"/g, '""') + '"';
    return s;
  }

  function buildCsv() {
    var country = countryById(state.country);
    var rate = readRate();
    if (!isFinite(rate)) rate = state.rate;
    var calc = calcLines(rate);
    var rows = [];
    rows.push(['Description', 'Qty', 'Unit price (net)', 'Taxable', 'Net', 'Tax', 'Gross'].map(csvCell).join(','));
    state.inv.lines.forEach(function (line, i) {
      var c = calc.lines[i];
      rows.push([
        line.desc || '',
        qtyText(line.qty),
        c.net && line.qty ? (Number(line.unit)).toFixed(2) : (Number(line.unit) || 0).toFixed(2),
        line.taxable ? 'Yes' : 'No',
        c.net.toFixed(2),
        c.tax.toFixed(2),
        c.total.toFixed(2)
      ].map(csvCell).join(','));
    });
    rows.push('');
    rows.push(['Currency', country.currency].map(csvCell).join(','));
    rows.push(['Subtotal (net)', calc.subtotal.toFixed(2)].map(csvCell).join(','));
    rows.push([country.taxName + ' (' + pctText(rate) + '%)', calc.tax.toFixed(2)].map(csvCell).join(','));
    rows.push(['Total', calc.total.toFixed(2)].map(csvCell).join(','));
    return rows.join('\r\n') + '\r\n';
  }

  function downloadCsv() {
    var csv = buildCsv();
    var base = String(state.inv.no || 'draft').replace(/[^a-z0-9._-]+/gi, '-').replace(/^-+|-+$/g, '') || 'draft';
    var filename = 'taxtally-invoice-' + base + '.csv';
    var blob = new Blob(['\uFEFF' + csv], { type: 'text/csv;charset=utf-8' });
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 1500);
    toast('CSV downloaded — ' + filename);
  }

  /* ----------------------------------------------------------------- events */
  modeAdd.addEventListener('click', function () { setMode('add'); recalc(true); });
  modeRemove.addEventListener('click', function () { setMode('remove'); recalc(true); });

  countrySelect.addEventListener('change', function () {
    var id = countrySelect.value;
    var country = countryById(id);
    state.country = id;
    if (id !== 'custom') {
      state.rate = country.rates[0].pct;
      rateInput.value = pctText(state.rate);
    }
    curSymbol.textContent = country.symbol;
    rateNote.textContent = country.note;
    renderChips();
    recalc(true);
  });

  rateInput.addEventListener('input', function () {
    var r = readRate();
    if (isFinite(r)) state.rate = r;
    renderChips();
    recalc(false);
    saveState();
  });

  amountInput.addEventListener('input', function () {
    recalc(false);
    var a = readAmount();
    if (isFinite(a)) state.amount = a;
    saveState();
  });

  invNo.addEventListener('input', function () { state.inv.no = invNo.value.slice(0, 24); saveState(); });
  invDate.addEventListener('input', function () { state.inv.date = invDate.value; saveState(); });
  invTo.addEventListener('input', function () { state.inv.to = invTo.value.slice(0, 80); saveState(); });

  addLineBtn.addEventListener('click', function () {
    state.inv.lines.push({ desc: '', qty: 1, unit: 0, taxable: true });
    buildInvoiceRows();
    saveState();
    var inputs = invoiceBody.querySelectorAll('.line-desc');
    var last = inputs[inputs.length - 1];
    if (last) { last.focus(); if (last.scrollIntoView) last.scrollIntoView({ block: 'nearest', inline: 'nearest' }); }
  });

  copyResultBtn.addEventListener('click', function () {
    var text = buildResultText();
    if (!text) { toast('Fix the highlighted field first.'); return; }
    copyText(text, 'Result copied to clipboard');
  });

  copyInvoiceBtn.addEventListener('click', function () {
    copyText(buildInvoiceText(), 'Invoice summary copied to clipboard');
  });

  downloadCsvBtn.addEventListener('click', downloadCsv);

  clearInvoiceBtn.addEventListener('click', function () {
    state.inv.lines = [{ desc: '', qty: 1, unit: 0, taxable: true }];
    buildInvoiceRows();
    saveState();
    toast('Invoice lines cleared');
  });

  copyRcBtn.addEventListener('click', function () {
    copyText(rcQuote ? rcQuote.textContent.trim() : '', 'Reverse charge note copied');
  });

  /* ---------- Analytics (goatcounter) — enabled:true일 때만 ---------- */
  function initAnalytics() {
    var a = CFG.analytics && CFG.analytics.goatcounter;
    if (!a || a.enabled !== true || !a.siteCode) return;
    var s = document.createElement('script');
    s.async = true;
    s.setAttribute('data-goatcounter', 'https://' + a.siteCode + '.goatcounter.com/count');
    s.src = 'https://gc.zgo.at/count.js';
    document.head.appendChild(s);
  }

  /* ------------------------------------------------------------------- init */
  function init() {
    initAnalytics();
    modeAdd.classList.toggle('is-active', state.mode === 'add');
    modeRemove.classList.toggle('is-active', state.mode === 'remove');
    modeAdd.setAttribute('aria-pressed', state.mode === 'add' ? 'true' : 'false');
    modeRemove.setAttribute('aria-pressed', state.mode === 'remove' ? 'true' : 'false');
    amountLabel.textContent = state.mode === 'add' ? 'Amount before tax (net)' : 'Amount including tax (gross)';

    countrySelect.value = state.country;
    var country = countryById(state.country);
    curSymbol.textContent = country.symbol;
    rateNote.textContent = country.note;

    rateInput.value = pctText(state.rate);
    amountInput.value = qtyText(state.amount);
    invNo.value = state.inv.no;
    invDate.value = state.inv.date;
    invTo.value = state.inv.to;

    renderChips();
    buildInvoiceRows();
    recalc(false);
  }

  init();

  /* small public surface for tests and future pages */
  window.TaxTally = {
    COUNTRIES: COUNTRIES,
    STORAGE_KEY: STORAGE_KEY,
    addTax: addTax,
    removeTax: removeTax,
    round2: round2,
    money: money
  };
})();
