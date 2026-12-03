/* My Money — exports (loaded only when you export something).
   Excel: styled workbook, optional password (AES-256, Excel's own encryption).
   PDF:   styled report, optional password (AES-256 via qpdf).
   CSV:   one tab; with a password it is put in an AES-256 encrypted zip.
   Everything is built on this device; nothing is sent anywhere. Uses helpers/state from app.js. */
'use strict';

const XP = {
  loaded: {},
  script(src) {
    return this.loaded[src] ||= new Promise((resolve, reject) => {
      const s = document.createElement('script');
      s.src = src;
      s.onload = resolve;
      s.onerror = () => { delete this.loaded[src]; reject(new Error('Could not load the export tools. Check your internet connection and try again.')); };
      document.head.append(s);
    });
  },
};

/* ---------- shared data ---------- */
const X_COLORS = { brand: '1F6B52', brandSoft: 'DAEDE3', zebra: 'F4F6F3', line: 'D5DBD5', out: 'B0344A', in: '16714E', sv: '2A5AA6', lend: '8E520C', borrow: '7A3E9D', muted: '5A6762' };

function periodLabel(period) {
  const [kind, val] = period.split(':');
  return kind === 'm' ? monthName(val) : kind === 'y' ? `Year ${val}` : 'All time';
}
function inPeriod(period) {
  const [kind, val] = period.split(':');
  return arr => kind === 'a' ? arr : arr.filter(r => r.Date && r.Date.startsWith(val));
}
function loanRows(k) {
  const L = LOANS[k];
  return sortDesc(S.D[L.tab]).map(l => ({ l, paid: repaidOf(l), owed: owedOf(l), ret: returnedOn(l) }));
}
const fileStamp = () => today();

/* ---------- Excel ---------- */
async function buildXlsx(password) {
  await XP.script('/vendor/xlsx-populate.min.js');
  const wb = await XlsxPopulate.fromBlankAsync();
  const MONEY = '"₹"#,##0.00';
  const DATE = 'dd mmm yyyy';
  const head = { bold: true, fontColor: 'FFFFFF', fill: X_COLORS.brand, verticalAlignment: 'center', border: { bottom: { style: 'thin', color: X_COLORS.brand } } };
  const toDate = iso => iso ? new Date(iso + 'T00:00') : '';

  /* Writes a table with a styled header, zebra rows, formats, optional total row, filter and frozen header. */
  function table(sheet, { top = 1, cols, rows, total = [] }) {
    sheet.row(top).height(24);
    cols.forEach((c, i) => {
      sheet.cell(top, i + 1).value(c.h).style({ ...head, horizontalAlignment: c.fmt === 'money' || c.fmt === 'pct' ? 'right' : 'left' });
      sheet.column(i + 1).width(c.w || 16);
    });
    rows.forEach((r, ri) => {
      const rowNo = top + 1 + ri;
      cols.forEach((c, ci) => {
        const cell = sheet.cell(rowNo, ci + 1);
        let v = r[ci];
        if (c.fmt === 'date') v = toDate(v);
        cell.value(v === undefined || v === null ? '' : v);
        const st = { border: { bottom: { style: 'hair', color: X_COLORS.line } }, verticalAlignment: 'center' };
        if (ri % 2) st.fill = X_COLORS.zebra;
        if (c.fmt === 'money') { st.numberFormat = MONEY; st.horizontalAlignment = 'right'; }
        if (c.fmt === 'date') { st.numberFormat = DATE; st.horizontalAlignment = 'left'; }
        if (c.fmt === 'pct') { st.numberFormat = '0%'; st.horizontalAlignment = 'right'; }
        if (c.color) st.fontColor = typeof c.color === 'function' ? c.color(r) : c.color;
        if (c.wrap) st.wrapText = true;
        cell.style(st);
      });
    });
    const last = top + rows.length;
    if (rows.length && total.length) {
      const tr = last + 1;
      cols.forEach((c, ci) => {
        const cell = sheet.cell(tr, ci + 1);
        const col = colLetter(ci + 1);
        if (ci === 0) cell.value('Total');
        else if (total.includes(ci)) cell.formula(`SUM(${col}${top + 1}:${col}${last})`);
        cell.style({ bold: true, fill: X_COLORS.brandSoft, border: { top: { style: 'thin', color: X_COLORS.brand } }, ...(c.fmt === 'money' ? { numberFormat: MONEY, horizontalAlignment: 'right' } : {}) });
      });
    }
    if (rows.length) sheet.range(top, 1, last, cols.length).autoFilter();
    sheet.freezePanes(0, top);
  }
  const sheetFor = (i, name) => (i === 0 ? wb.sheet(0).name(name) : wb.addSheet(name));

  /* Summary */
  const sm = sheetFor(0, 'Summary');
  sm.column('A').width(26); sm.column('B').width(18); sm.column('C').width(18); sm.column('D').width(18); sm.column('E').width(18);
  sm.cell('A1').value('My Money').style({ bold: true, fontSize: 20, fontColor: X_COLORS.brand });
  sm.cell('A2').value(`Exported ${fmtDate(today())} · ${S.email}`).style({ italic: true, fontColor: X_COLORS.muted });
  const owed = sum(S.D.Lent, owedOf), owe = sum(S.D.Borrowed, owedOf), totalSaved = sum(S.D.Savings, r => r.Amount);
  const facts = [
    ['Total savings', totalSaved, X_COLORS.sv], ['Others owe you', owed, X_COLORS.lend], ['You owe others', owe, X_COLORS.borrow],
    [`Income in ${monthName(thisMonth())}`, incomeIn(thisMonth()), X_COLORS.in], [`Spent in ${monthName(thisMonth())}`, spentIn(thisMonth()), X_COLORS.out],
  ];
  sm.cell('A4').value('Right now').style({ bold: true, fontSize: 13 });
  facts.forEach(([l, v, c], i) => {
    sm.cell(5 + i, 1).value(l).style({ fontColor: X_COLORS.muted });
    sm.cell(5 + i, 2).value(v).style({ bold: true, fontColor: c, numberFormat: MONEY, horizontalAlignment: 'right' });
  });
  let r0 = 11;
  sm.cell(r0, 1).value('Goals').style({ bold: true, fontSize: 13 });
  if (S.D.Goals.length) {
    ['Goal', 'Target', 'Saved', 'Still needed', 'Progress'].forEach((t, i) => sm.cell(r0 + 1, i + 1).value(t).style({ ...head, horizontalAlignment: i ? 'right' : 'left' }));
    S.D.Goals.forEach((g, i) => {
      const r = r0 + 2 + i;
      sm.cell(r, 1).value(g.Name);
      sm.cell(r, 2).value(g.Target).style({ numberFormat: MONEY });
      sm.cell(r, 3).value(g.Saved).style({ numberFormat: MONEY, fontColor: X_COLORS.sv });
      sm.cell(r, 4).value(Math.max(0, g.Target - g.Saved)).style({ numberFormat: MONEY });
      sm.cell(r, 5).value(g.Target ? Math.min(1, g.Saved / g.Target) : 0).style({ numberFormat: '0%', bold: true, fontColor: g.Saved >= g.Target ? X_COLORS.in : X_COLORS.sv });
    });
    r0 += S.D.Goals.length + 3;
  } else { sm.cell(r0 + 1, 1).value('No goals yet').style({ italic: true, fontColor: X_COLORS.muted }); r0 += 3; }
  sm.cell(r0, 1).value('Loans').style({ bold: true, fontSize: 13 });
  [['lent', 'Lent to others', X_COLORS.lend], ['borrowed', 'Borrowed from others', X_COLORS.borrow]].forEach(([k, l, c], i) => {
    const rs = loanRows(k), r = r0 + 1 + i;
    sm.cell(r, 1).value(l).style({ fontColor: X_COLORS.muted });
    sm.cell(r, 2).value(sum(rs, x => x.l.Amount)).style({ numberFormat: MONEY });
    sm.cell(r, 3).value(sum(rs, x => x.paid)).style({ numberFormat: MONEY, fontColor: X_COLORS.in });
    sm.cell(r, 4).value(sum(rs, x => x.owed)).style({ numberFormat: MONEY, bold: true, fontColor: c });
    sm.cell(r, 5).value(`${rs.filter(x => x.owed > 0).length} open · ${rs.filter(x => x.owed <= 0).length} returned`).style({ fontColor: X_COLORS.muted, horizontalAlignment: 'right' });
  });
  sm.cell(r0, 2).value('Total').style({ bold: true, fontColor: X_COLORS.muted, horizontalAlignment: 'right' });
  sm.cell(r0, 3).value('Paid back').style({ bold: true, fontColor: X_COLORS.muted, horizontalAlignment: 'right' });
  sm.cell(r0, 4).value('Still owed').style({ bold: true, fontColor: X_COLORS.muted, horizontalAlignment: 'right' });
  const mTop = r0 + 5;
  sm.cell(mTop - 1, 1).value('Last 12 months').style({ bold: true, fontSize: 13 });
  const months = [...Array(12)].map((_, i) => addMonths(thisMonth(), -11 + i));
  table(sm, {
    top: mTop,
    cols: [{ h: 'Month', w: 26 }, { h: 'Income', fmt: 'money', color: X_COLORS.in }, { h: 'Spent', fmt: 'money', color: X_COLORS.out }, { h: 'Left over', fmt: 'money', color: r => r[3] < 0 ? X_COLORS.out : X_COLORS.in }, { h: 'Saved', fmt: 'money', color: X_COLORS.sv }],
    rows: months.map(m => [monthName(m), incomeIn(m), spentIn(m), leftInMonth(m), savedIn(m)]),
    total: [1, 2, 3, 4],
  });
  sm.freezePanes(0, 0);

  /* One sheet per tab */
  const nameW = 22, noteW = 36;
  table(sheetFor(1, 'Spent'), {
    cols: [{ h: 'Date', fmt: 'date', w: 14 }, { h: 'Category', w: 18 }, { h: 'Note', w: noteW, wrap: true }, { h: 'Amount', fmt: 'money', color: X_COLORS.out }],
    rows: sortDesc(S.D.Expenses).map(r => [r.Date, r.Category, r.Note, r.Amount]), total: [3],
  });
  table(sheetFor(2, 'Income'), {
    cols: [{ h: 'Date', fmt: 'date', w: 14 }, { h: 'Type', w: 18 }, { h: 'Note', w: noteW, wrap: true }, { h: 'Amount', fmt: 'money', color: X_COLORS.in }],
    rows: sortDesc(S.D.Income).map(r => [r.Date, r.Type, r.Note, r.Amount]), total: [3],
  });
  table(sheetFor(3, 'Saved'), {
    cols: [{ h: 'Date', fmt: 'date', w: 14 }, { h: 'Note', w: noteW, wrap: true }, { h: 'Amount', fmt: 'money', color: X_COLORS.sv }],
    rows: [...S.D.Savings].sort((a, b) => (b.Date || '0').localeCompare(a.Date || '0')).map(r => [r.Date, r.Note, r.Amount]), total: [2],
  });
  table(sheetFor(4, 'Goals'), {
    cols: [{ h: 'Goal', w: nameW }, { h: 'Target', fmt: 'money' }, { h: 'Saved', fmt: 'money', color: X_COLORS.sv }, { h: 'Still needed', fmt: 'money' }, { h: 'Progress', fmt: 'pct', w: 12 }],
    rows: S.D.Goals.map(g => [g.Name, g.Target, g.Saved, Math.max(0, g.Target - g.Saved), g.Target ? Math.min(1, g.Saved / g.Target) : 0]),
  });
  ['lent', 'borrowed'].forEach((k, i) => {
    const lent = k === 'lent';
    table(sheetFor(5 + i * 2, lent ? 'Lent' : 'Borrowed'), {
      cols: [{ h: 'Date', fmt: 'date', w: 14 }, { h: lent ? 'Lent to' : 'Borrowed from', w: nameW }, { h: 'Amount', fmt: 'money' },
        { h: 'Paid back', fmt: 'money', color: X_COLORS.in }, { h: 'Still owed', fmt: 'money', color: lent ? X_COLORS.lend : X_COLORS.borrow },
        { h: 'Status', w: 22, color: r => r[5].startsWith('Returned') ? X_COLORS.in : X_COLORS.muted }, { h: 'Note', w: noteW, wrap: true }],
      rows: loanRows(k).map(({ l, paid, owed: o, ret }) => [l.Date, l.Name, l.Amount, paid, o, o > 0 ? 'Open' : `Returned${ret ? ' ' + fmtDate(ret) : ''}`, l.Note]),
      total: [2, 3, 4],
    });
    const L = LOANS[k];
    table(sheetFor(6 + i * 2, lent ? 'Lent - got back' : 'Borrowed - paid back'), {
      cols: [{ h: 'Date', fmt: 'date', w: 14 }, { h: lent ? 'From' : 'To', w: nameW }, { h: 'Amount', fmt: 'money', color: lent ? X_COLORS.in : X_COLORS.borrow }, { h: 'Note', w: noteW, wrap: true }],
      rows: sortDesc(S.D[L.pay]).map(p => [p.Date, p.Name, p.Amount, p.Note]), total: [2],
    });
  });
  wb.activeSheet('Summary');
  return wb.outputAsync(password ? { type: 'blob', password } : { type: 'blob' });
}

/* ---------- PDF ---------- */
async function loadPdfTools() {
  await XP.script('/vendor/jspdf.umd.min.js');
  await XP.script('/vendor/jspdf.plugin.autotable.min.js');
}
async function addFonts(doc) {
  for (const [file, style] of [['DejaVuSans-subset.ttf', 'normal'], ['DejaVuSans-Bold-subset.ttf', 'bold']]) {
    XP.fonts ||= {};
    if (!XP.fonts[file]) {
      const r = await fetch('/vendor/fonts/' + file);
      if (!r.ok) throw new Error('Could not load the PDF font.');
      const u = new Uint8Array(await r.arrayBuffer());
      let bin = '';
      for (let i = 0; i < u.length; i += 0x8000) bin += String.fromCharCode.apply(null, u.subarray(i, i + 0x8000));
      XP.fonts[file] = btoa(bin);
    }
    doc.addFileToVFS(file, XP.fonts[file]);
    doc.addFont(file, 'DejaVu', style);
  }
  doc.setFont('DejaVu', 'normal');
}
const rgb = hex => [parseInt(hex.slice(0, 2), 16), parseInt(hex.slice(2, 4), 16), parseInt(hex.slice(4, 6), 16)];

async function buildPdf(period) {
  await loadPdfTools();
  const { jsPDF } = window.jspdf;
  const doc = new jsPDF({ unit: 'mm', format: 'a4', compress: true });
  await addFonts(doc);
  const W = doc.internal.pageSize.getWidth(), M = 14;
  const label = periodLabel(period), P = inPeriod(period);
  const E = P(S.D.Expenses), Inc = P(S.D.Income), Sv = P(S.D.Savings);
  const spent = sum(E, r => r.Amount), inc = sum(Inc, r => r.Amount), saved = sum(Sv, r => r.Amount);
  doc.setProperties({ title: `My Money — ${label}`, author: 'My Money', creator: 'My Money' });

  /* Header band */
  doc.setFillColor(...rgb(X_COLORS.brand)); doc.rect(0, 0, W, 30, 'F');
  doc.setTextColor(255); doc.setFont('DejaVu', 'bold'); doc.setFontSize(20); doc.text('My Money', M, 14);
  doc.setFont('DejaVu', 'normal'); doc.setFontSize(12); doc.text(label, M, 22);
  doc.setFontSize(9); doc.text(`Generated ${fmtDate(today())}`, W - M, 14, { align: 'right' }); doc.text(S.email || '', W - M, 20, { align: 'right' });

  /* Summary boxes */
  let y = 38;
  const short = period.startsWith('m:') ? monthName(period.slice(2), true) : period.startsWith('y:') ? period.slice(2) : 'total';
  const boxes = [[`Income${short === 'total' ? '' : ' in ' + short}`, inc, X_COLORS.in], [`Spent${short === 'total' ? '' : ' in ' + short}`, spent, X_COLORS.out],
    ['Left over', leftFrom(P), leftFrom(P) < 0 ? X_COLORS.out : X_COLORS.in], [`Saved${short === 'total' ? ' (dated)' : ' in ' + short}`, saved, X_COLORS.sv]];
  const bw = (W - M * 2 - 9) / 4;
  boxes.forEach(([l, v, c], i) => {
    const x = M + i * (bw + 3);
    doc.setFillColor(244, 246, 243); doc.setDrawColor(...rgb(X_COLORS.line)); doc.roundedRect(x, y, bw, 20, 2.5, 2.5, 'FD');
    doc.setTextColor(...rgb(X_COLORS.muted)); doc.setFont('DejaVu', 'normal'); doc.setFontSize(8.5); doc.text(l, x + 4, y + 7);
    doc.setTextColor(...rgb(c)); doc.setFont('DejaVu', 'bold'); doc.setFontSize(13); doc.text(money(v), x + 4, y + 15);
  });
  y += 24;
  doc.setFont('DejaVu', 'bold'); doc.setFontSize(9); doc.setTextColor(...rgb(X_COLORS.muted)); doc.text('AS OF TODAY', M, y + 3);
  y += 5;
  const gT = sum(S.D.Goals, g => g.Target), gS = sum(S.D.Goals, g => Math.min(g.Saved, g.Target || g.Saved));
  const boxes2 = [['Total savings', money(sum(S.D.Savings, r => r.Amount)), X_COLORS.sv],
    ['Goals', S.D.Goals.length ? `${Math.round(gT ? gS / gT * 100 : 0)}% of ${money(gT)}` : 'None yet', X_COLORS.sv],
    ['Others owe you', money(sum(S.D.Lent, owedOf)), X_COLORS.lend], ['You owe others', money(sum(S.D.Borrowed, owedOf)), X_COLORS.borrow]];
  boxes2.forEach(([l, v, c], i) => {
    const x = M + i * (bw + 3);
    doc.setFillColor(255, 255, 255); doc.setDrawColor(...rgb(X_COLORS.line)); doc.roundedRect(x, y, bw, 18, 2.5, 2.5, 'FD');
    doc.setTextColor(...rgb(X_COLORS.muted)); doc.setFont('DejaVu', 'normal'); doc.setFontSize(8.5); doc.text(l, x + 4, y + 6.5);
    doc.setTextColor(...rgb(c)); doc.setFont('DejaVu', 'bold'); doc.setFontSize(v.length > 14 ? 9.5 : 12); doc.text(v, x + 4, y + 13.5);
  });
  y += 24;

  const base = {
    styles: { font: 'DejaVu', fontSize: 9, cellPadding: 2.4, textColor: [22, 32, 28], lineColor: rgb(X_COLORS.line), lineWidth: 0.1 },
    headStyles: { font: 'DejaVu', fontStyle: 'bold', fillColor: rgb(X_COLORS.brand), textColor: 255 },
    alternateRowStyles: { fillColor: [244, 246, 243] },
    margin: { left: M, right: M, top: 16, bottom: 16 },
    theme: 'grid',
  };
  const heading = (text) => {
    if (y > doc.internal.pageSize.getHeight() - 60) { doc.addPage(); y = 18; }
    doc.setFont('DejaVu', 'bold'); doc.setFontSize(12.5); doc.setTextColor(...rgb(X_COLORS.brand)); doc.text(text, M, y + 6); y += 9;
  };
  const after = () => { y = doc.lastAutoTable.finalY + 8; };
  const noneLine = text => { doc.setFont('DejaVu', 'normal'); doc.setFontSize(10); doc.setTextColor(...rgb(X_COLORS.muted)); doc.text(text, M, y + 3); y += 10; };

  /* Spending by category, with bars */
  if (spent) {
    heading('Spending by category');
    const by = {};
    E.forEach(r => { const k = r.Category || 'Other'; by[k] = (by[k] || 0) + r.Amount; });
    const cats = Object.entries(by).sort((a, b) => b[1] - a[1]);
    doc.autoTable({
      ...base, startY: y,
      head: [['Category', 'Amount', 'Share', '']],
      body: cats.map(([k, v]) => [k, money(v), `${Math.round(v / spent * 100)}%`, '']),
      columnStyles: { 1: { halign: 'right' }, 2: { halign: 'right', cellWidth: 18 }, 3: { cellWidth: 60 } },
      didDrawCell: d => {
        if (d.section === 'body' && d.column.index === 3) {
          const share = cats[d.row.index][1] / spent;
          doc.setFillColor(...rgb(X_COLORS.out));
          doc.roundedRect(d.cell.x + 2, d.cell.y + d.cell.height / 2 - 1.6, Math.max(0.8, (d.cell.width - 4) * share), 3.2, 1, 1, 'F');
        }
      },
    });
    after();
  }

  /* Income by type */
  if (inc) {
    heading('Income by type');
    const byT = {};
    Inc.forEach(r => { const k = r.Type || 'Other'; byT[k] = (byT[k] || 0) + r.Amount; });
    const types = Object.entries(byT).sort((a, b) => b[1] - a[1]);
    doc.autoTable({
      ...base, startY: y,
      head: [['Type', 'Amount', 'Share', '']],
      body: types.map(([k, v]) => [k, money(v), `${Math.round(v / inc * 100)}%`, '']),
      columnStyles: { 1: { halign: 'right' }, 2: { halign: 'right', cellWidth: 18 }, 3: { cellWidth: 60 } },
      didDrawCell: d => {
        if (d.section === 'body' && d.column.index === 3) {
          doc.setFillColor(...rgb(X_COLORS.in));
          doc.roundedRect(d.cell.x + 2, d.cell.y + d.cell.height / 2 - 1.6, Math.max(0.8, (d.cell.width - 4) * types[d.row.index][1] / inc), 3.2, 1, 1, 'F');
        }
      },
    });
    after();
  }

  /* Month by month for year / all-time reports */
  if (!period.startsWith('m:')) {
    const all = [...new Set([...S.D.Income, ...S.D.Expenses, ...S.D.Savings].map(r => (r.Date || '').slice(0, 7)).filter(m => /^\d{4}-\d{2}$/.test(m)))].sort();
    const ms = period.startsWith('y:') ? [...Array(12)].map((_, i) => `${period.slice(2)}-${pad(i + 1)}`) : all;
    if (ms.length) {
      heading('Month by month');
      doc.autoTable({
        ...base, startY: y,
        head: [['Month', 'Income', 'Spent', 'Left over', 'Saved']],
        body: ms.map(m => [monthName(m), money(incomeIn(m)), money(spentIn(m)), money(leftInMonth(m)), money(savedIn(m))]),
        foot: [['Total', money(sum(ms, incomeIn)), money(sum(ms, spentIn)), money(sum(ms, leftInMonth)), money(sum(ms, savedIn))]],
        footStyles: { font: 'DejaVu', fontStyle: 'bold', fillColor: rgb(X_COLORS.brandSoft), textColor: [22, 32, 28] },
        columnStyles: { 1: { halign: 'right', textColor: rgb(X_COLORS.in) }, 2: { halign: 'right', textColor: rgb(X_COLORS.out) }, 3: { halign: 'right' }, 4: { halign: 'right', textColor: rgb(X_COLORS.sv) } },
      });
      after();
    }
  }

  /* Savings: all of it (undated savings included), newest first */
  heading('Savings');
  const svAll = [...S.D.Savings].sort((a, b) => (b.Date || '0').localeCompare(a.Date || '0'));
  if (svAll.length) {
    doc.autoTable({
      ...base, startY: y,
      head: [['Date', 'Note', 'Amount']],
      body: svAll.map(r => [r.Date ? fmtDate(r.Date) : 'No date', r.Note || '', money(r.Amount)]),
      foot: [['Total savings', '', money(sum(svAll, r => r.Amount))]],
      footStyles: { font: 'DejaVu', fontStyle: 'bold', fillColor: rgb(X_COLORS.brandSoft), textColor: rgb(X_COLORS.sv) },
      columnStyles: { 0: { cellWidth: 28 }, 2: { halign: 'right', cellWidth: 34, textColor: rgb(X_COLORS.sv) } },
    });
    after();
  } else noneLine('No savings recorded yet.');

  /* Goals with progress bars */
  heading('Goals');
  if (S.D.Goals.length) {
    doc.autoTable({
      ...base, startY: y,
      head: [['Goal', 'Target', 'Saved', 'Still needed', 'Progress', '']],
      body: S.D.Goals.map(g => [g.Name, money(g.Target), money(g.Saved), money(Math.max(0, g.Target - g.Saved)), `${g.Target ? Math.min(100, Math.round(g.Saved / g.Target * 100)) : 0}%`, '']),
      columnStyles: { 1: { halign: 'right' }, 2: { halign: 'right', textColor: rgb(X_COLORS.sv) }, 3: { halign: 'right' }, 4: { halign: 'right', cellWidth: 22, fontStyle: 'bold' }, 5: { cellWidth: 32 } },
      didDrawCell: d => {
        if (d.section === 'body' && d.column.index === 5) {
          const g = S.D.Goals[d.row.index], pct = g.Target ? Math.min(1, g.Saved / g.Target) : 0;
          const x = d.cell.x + 2, w = d.cell.width - 4, yy = d.cell.y + d.cell.height / 2 - 1.6;
          doc.setFillColor(228, 232, 228); doc.roundedRect(x, yy, w, 3.2, 1, 1, 'F');
          doc.setFillColor(...rgb(pct >= 1 ? X_COLORS.in : X_COLORS.sv)); if (pct > 0) doc.roundedRect(x, yy, Math.max(1, w * pct), 3.2, 1, 1, 'F');
        }
      },
    });
    after();
  } else noneLine('No goals yet.');

  /* Loans: every loan in both directions, with status, then the payment history */
  for (const k of ['lent', 'borrowed']) {
    const lent = k === 'lent', rs = loanRows(k), L = LOANS[k];
    heading(lent ? 'Money you lent' : 'Money you borrowed');
    if (!rs.length) { noneLine(lent ? 'Nothing lent yet.' : 'Nothing borrowed yet.'); continue; }
    doc.autoTable({
      ...base, startY: y,
      head: [[lent ? 'Lent to' : 'Borrowed from', 'Date', 'Amount', 'Paid back', 'Still owed', 'Status']],
      body: rs.map(({ l, paid, owed: o, ret }) => [l.Name + (l.Note ? `\n${l.Note}` : ''), fmtDate(l.Date), money(l.Amount), money(paid), money(o), o > 0 ? 'Open' : `Returned${ret ? '\n' + fmtDate(ret) : ''}`]),
      foot: [['Total', '', money(sum(rs, x => x.l.Amount)), money(sum(rs, x => x.paid)), money(sum(rs, x => x.owed)), '']],
      footStyles: { font: 'DejaVu', fontStyle: 'bold', fillColor: rgb(X_COLORS.brandSoft), textColor: [22, 32, 28] },
      columnStyles: { 1: { cellWidth: 26 }, 2: { halign: 'right' }, 3: { halign: 'right', textColor: rgb(X_COLORS.in) }, 4: { halign: 'right', fontStyle: 'bold' }, 5: { cellWidth: 26 } },
      didParseCell: d => {
        if (d.section !== 'body') return;
        const x = rs[d.row.index];
        if (d.column.index === 4) d.cell.styles.textColor = rgb(x.owed > 0 ? (lent ? X_COLORS.lend : X_COLORS.borrow) : X_COLORS.muted);
        if (d.column.index === 5) d.cell.styles.textColor = rgb(x.owed > 0 ? X_COLORS.muted : X_COLORS.in);
      },
    });
    after();
    const pays = sortDesc(S.D[L.pay]);
    if (pays.length) {
      doc.setFont('DejaVu', 'bold'); doc.setFontSize(10); doc.setTextColor(...rgb(X_COLORS.muted));
      if (y > doc.internal.pageSize.getHeight() - 30) { doc.addPage(); y = 18; }
      doc.text(lent ? 'Money you got back' : 'Money you paid back', M, y + 2); y += 4;
      doc.autoTable({
        ...base, startY: y,
        head: [['Date', lent ? 'From' : 'To', 'Note', 'Amount']],
        body: pays.map(p => [p.Date ? fmtDate(p.Date) : 'No date', p.Name, p.Note || '', money(p.Amount)]),
        columnStyles: { 0: { cellWidth: 28 }, 3: { halign: 'right', cellWidth: 32, textColor: rgb(lent ? X_COLORS.in : X_COLORS.borrow) } },
      });
      after();
    }
  }

  /* Every entry in the period */
  const rows = sortDesc([
    ...E.map(r => ({ Date: r.Date, kind: 'Spent', what: [r.Category, r.Note].filter(Boolean).join(' · '), amt: -r.Amount, c: X_COLORS.out })),
    ...Inc.map(r => ({ Date: r.Date, kind: 'Income', what: [r.Type, r.Note].filter(Boolean).join(' · '), amt: r.Amount, c: X_COLORS.in })),
    ...Sv.map(r => ({ Date: r.Date, kind: 'Saved', what: r.Note, amt: r.Amount, c: X_COLORS.sv })),
    ...P(S.D.Lent).map(r => ({ Date: r.Date, kind: 'Lent', what: `To ${r.Name}${r.Note ? ' · ' + r.Note : ''}`, amt: r.Amount, c: X_COLORS.lend })),
    ...P(S.D.Repayments).map(r => ({ Date: r.Date, kind: 'Got back', what: `From ${r.Name}${r.Note ? ' · ' + r.Note : ''}`, amt: r.Amount, c: X_COLORS.in })),
    ...P(S.D.Borrowed).map(r => ({ Date: r.Date, kind: 'Borrowed', what: `From ${r.Name}${r.Note ? ' · ' + r.Note : ''}`, amt: r.Amount, c: X_COLORS.borrow })),
    ...P(S.D.Paybacks).map(r => ({ Date: r.Date, kind: 'Paid back', what: `To ${r.Name}${r.Note ? ' · ' + r.Note : ''}`, amt: r.Amount, c: X_COLORS.borrow })),
  ]);
  heading(`All entries (${rows.length})`);
  if (rows.length) {
    doc.autoTable({
      ...base, startY: y,
      head: [['Date', 'Type', 'Details', 'Amount']],
      body: rows.map(r => [fmtDate(r.Date), r.kind, r.what || '', money(r.amt)]),
      columnStyles: { 0: { cellWidth: 26 }, 1: { cellWidth: 22 }, 3: { halign: 'right', cellWidth: 30, fontStyle: 'bold' } },
      didParseCell: d => { if (d.section === 'body' && d.column.index === 3) d.cell.styles.textColor = rgb(rows[d.row.index].c); },
    });
  } else {
    doc.setFont('DejaVu', 'normal'); doc.setFontSize(10); doc.setTextColor(...rgb(X_COLORS.muted)); doc.text('No entries in this period.', M, y + 4);
  }

  /* Footer on every page */
  const n = doc.getNumberOfPages(), Hh = doc.internal.pageSize.getHeight();
  for (let i = 1; i <= n; i++) {
    doc.setPage(i);
    doc.setFont('DejaVu', 'normal'); doc.setFontSize(8); doc.setTextColor(...rgb(X_COLORS.muted));
    doc.text('My Money · private', M, Hh - 8);
    doc.text(`Page ${i} of ${n}`, W - M, Hh - 8, { align: 'right' });
  }
  return new Uint8Array(doc.output('arraybuffer'));
}

/* AES-256 password protection using qpdf (WebAssembly). */
async function encryptPdf(bytes, password) {
  await XP.script('/vendor/qpdf.js');
  const q = await window.Module({ locateFile: () => '/vendor/qpdf.wasm', noInitialRun: true, print: () => {}, printErr: () => {} });
  q.FS.writeFile('/in.pdf', bytes);
  const owner = Array.from(crypto.getRandomValues(new Uint8Array(24)), b => b.toString(16).padStart(2, '0')).join('');
  try {
    q.callMain(['--encrypt', `--user-password=${password}`, `--owner-password=${owner}`, '--bits=256', '--', '/in.pdf', '/out.pdf']);
  } catch (e) { /* qpdf exits through an exception in WebAssembly; the output file decides success */ }
  let out;
  try { out = q.FS.readFile('/out.pdf'); } catch { out = null; }
  if (!out || out.length < 100) throw new Error('Could not add the password to the PDF.');
  return out;
}

/* ---------- CSV ---------- */
function csvText(t) {
  const cols = SCHEMA[t].filter(c => !/ID$/.test(c));
  const cell = v => {
    if (typeof v === 'number') return String(v);
    let s = String(v ?? '');
    if (/^[=+\-@\t\r]/.test(s)) s = "'" + s; // never runs as a formula in Excel
    return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };
  return '﻿' + [cols.join(','), ...sortDesc(S.D[t]).map(r => cols.map(c => cell(r[c])).join(','))].join('\r\n');
}
async function zipWithPassword(name, text, password) {
  await XP.script('/vendor/zip.min.js');
  zip.configure({ useWebWorkers: false });
  const w = new zip.ZipWriter(new zip.BlobWriter('application/zip'), { password, encryptionStrength: 3 });
  await w.add(name, new zip.TextReader(text));
  return w.close();
}

window.MMExport = {
  async excel(password) {
    const blob = await buildXlsx(password);
    saveBlob(blob, `My Money ${fileStamp()}.xlsx`);
  },
  async pdf(period, password) {
    let bytes = await buildPdf(period);
    if (password) bytes = await encryptPdf(bytes, password);
    const name = periodLabel(period).replace(/[^A-Za-z0-9 ]/g, '');
    saveBlob(new Blob([bytes], { type: 'application/pdf' }), `My Money ${name} ${fileStamp()}.pdf`);
  },
  async csv(t, label, password) {
    const text = csvText(t), base = `My Money - ${label} ${fileStamp()}`;
    if (!password) return saveBlob(new Blob([text], { type: 'text/csv;charset=utf-8' }), base + '.csv');
    saveBlob(await zipWithPassword(base + '.csv', text, password), base + '.zip');
  },
};
