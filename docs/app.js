/* Olist E-Commerce Live Executive & ML Dashboard (100% Real Data) */
let DATA = null;
let CHARTS = {};
let stateSort = { key: 'orders', dir: -1 };
let lang = 'en';

const I18N = {
  en: {
    tab_overview: '01 · Executive & Forecast',
    tab_sla: '02 · SLA & Brazil States',
    tab_pareto: '03 · Categories & Sellers',
    tab_ml: '04 · LightGBM ML & Queue',
    k_gmv: 'DELIVERED GMV',
    k_sla: 'SLA BREACH RISK',
    k_repeat: 'TRUE REPEAT RATE',
    k_mape: 'GMV FORECAST MAPE',
    k_roi: 'CS ML RECOVERY LIFT',
    k_qa: 'SQL STAR SCHEMA QA',
    ov_eyebrow: 'TIME-SERIES · 20 COMPLETE MONTHS + 3M RIDGE FORECAST',
    ov_title: 'Monthly GMV Trajectory & 80% Confidence Interval',
    sla_trend_eyebrow: 'OPERATIONAL CORRELATION',
    sla_trend_title: 'Monthly Late Delivery % vs Bad Reviews %',
    qa_title: 'Zero-Fanout Warehouse & Forward 3-Month GMV Forecast',
    sim_sla_title: 'What-If SLA Reduction & CS Recovery Simulator',
    state_chart_title: 'Late Delivery % vs Bad Review % by Brazilian State',
  },
  ar: {
    tab_overview: '01 · الأداء التنفيذي والتوقعات',
    tab_sla: '02 · التأخير والولايات البرازيلية',
    tab_pareto: '03 · الفئات وباريتو البائعين',
    tab_ml: '04 · نموذج LightGBM وقائمة CS',
    k_gmv: 'إجمالي المبيعات المسلمة',
    k_sla: 'خطر التأخير على التقييم',
    k_repeat: 'معدل الشراء المتكرر الحقيقي',
    k_mape: 'دقة توقع المبيعات (MAPE)',
    k_roi: 'عائد نموذج خدمة العملاء',
    k_qa: 'جودة SQL Star Schema',
    ov_eyebrow: 'السلاسل الزمنية · 20 شهراً مكتملاً + توقع 3 أشهر بـ Ridge',
    ov_title: 'مسار المبيعات الشهرية ونطاق الثقة 80%',
    sla_trend_eyebrow: 'الارتباط التشغيلي',
    sla_trend_title: 'نسبة التأخير الشهرية مقابل التقييمات السيئة',
    qa_title: 'تدقيق قاعدة البيانات وتوقعات الـ 3 أشهر القادمة',
    sim_sla_title: 'محاكي What-If لتقليل التأخير واسترداد العملاء',
    state_chart_title: 'نسبة التأخير والتقييم السيئ في أكبر 12 ولاية برازيلية',
  },
};

function fmtBRL(n) {
  if (n == null) return '—';
  if (n >= 1e6) return `R$${(n / 1e6).toFixed(2)}M`;
  if (n >= 1e3) return `R$${(n / 1e3).toFixed(1)}K`;
  return `R$${Number(n).toFixed(0)}`;
}

function chartColors() {
  const light = document.documentElement.getAttribute('data-theme') === 'light';
  return {
    text: light ? '#334155' : '#94a3b8',
    grid: light ? 'rgba(15,23,42,0.08)' : 'rgba(255,255,255,0.07)',
    cyan: light ? '#0284c7' : '#00e5ff',
    violet: light ? '#7c3aed' : '#a78bfa',
    emerald: light ? '#059669' : '#10b981',
    amber: light ? '#d97706' : '#f59e0b',
    rose: light ? '#e11d48' : '#f43f5e',
  };
}

function makeOrReplace(id, cfg) {
  if (CHARTS[id]) CHARTS[id].destroy();
  const ctx = document.getElementById(id);
  if (!ctx) return;
  CHARTS[id] = new Chart(ctx, cfg);
}

function renderOverview(mode = 'forecast') {
  const c = chartColors();
  const fullMonths = DATA.monthly.filter((m) => m.order_month >= '2017-01' && m.order_month <= '2018-08');

  if (mode === 'forecast') {
    const fc = DATA.forecast;
    const labels = fc.map((r) => r.order_month);
    makeOrReplace('chartMonthlyGmv', {
      type: 'line',
      data: {
        labels,
        datasets: [
          {
            label: 'Upper 80% CI',
            data: fc.map((r) => r.upper_80_brl),
            borderColor: 'transparent',
            backgroundColor: 'rgba(16,185,129,0.14)',
            pointRadius: 0,
            fill: '+1',
            tension: 0.25,
          },
          {
            label: 'Lower 80% CI',
            data: fc.map((r) => r.lower_80_brl),
            borderColor: 'transparent',
            pointRadius: 0,
            fill: false,
            tension: 0.25,
          },
          {
            label: 'Actual GMV (R$)',
            data: fc.map((r) => r.actual_gmv_brl),
            borderColor: c.cyan,
            backgroundColor: 'rgba(0,229,255,0.12)',
            borderWidth: 2.5,
            pointRadius: 3.5,
            tension: 0.25,
          },
          {
            label: 'Ridge Damped-Trend Forecast',
            data: fc.map((r) => r.forecast_gmv_brl),
            borderColor: c.emerald,
            borderDash: [6, 4],
            borderWidth: 2.4,
            pointRadius: 3,
            tension: 0.25,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: 'index', intersect: false },
        plugins: {
          legend: { labels: { color: c.text, filter: (item) => !item.text.includes('CI') } },
          tooltip: {
            callbacks: {
              label: (ctx) => `${ctx.dataset.label}: ${fmtBRL(ctx.parsed.y)}`,
            },
          },
        },
        scales: {
          x: { ticks: { color: c.text, maxRotation: 45 }, grid: { color: c.grid } },
          y: {
            ticks: { color: c.text, callback: (v) => fmtBRL(v) },
            grid: { color: c.grid },
          },
        },
      },
    });
  } else {
    makeOrReplace('chartMonthlyGmv', {
      type: 'bar',
      data: {
        labels: fullMonths.map((r) => r.order_month),
        datasets: [
          {
            label: 'Delivered Orders',
            data: fullMonths.map((r) => r.delivered_orders),
            backgroundColor: 'rgba(0,229,255,0.72)',
            borderRadius: 6,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { labels: { color: c.text } } },
        scales: {
          x: { ticks: { color: c.text, maxRotation: 45 }, grid: { color: c.grid } },
          y: { ticks: { color: c.text }, grid: { color: c.grid } },
        },
      },
    });
  }

  // Monthly Late % vs Bad Review %
  makeOrReplace('chartMonthlySla', {
    type: 'line',
    data: {
      labels: fullMonths.map((r) => r.order_month),
      datasets: [
        {
          label: 'Late Delivery %',
          data: fullMonths.map((r) => r.late_delivery_pct),
          borderColor: c.amber,
          backgroundColor: 'rgba(245,158,11,0.12)',
          borderWidth: 2.3,
          pointRadius: 3,
          tension: 0.28,
        },
        {
          label: 'Bad Review % (1–2★)',
          data: fullMonths.map((r) => r.bad_review_pct),
          borderColor: c.rose,
          backgroundColor: 'rgba(244,63,94,0.12)',
          borderWidth: 2.3,
          pointRadius: 3,
          tension: 0.28,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { mode: 'index', intersect: false },
      plugins: { legend: { labels: { color: c.text } } },
      scales: {
        x: { ticks: { color: c.text, maxRotation: 45 }, grid: { color: c.grid } },
        y: { ticks: { color: c.text, callback: (v) => `${v}%` }, grid: { color: c.grid } },
      },
    },
  });

  // QA + Forward Forecast Cards
  const qa = DATA.metrics.qa_audit;
  const fwd = DATA.metrics.gmv_forecast.forward_3m_forecast;
  const qaItems = [
    ['Raw Orders Audited', qa.total_orders_raw.toLocaleString(), `${qa.delivered_orders.toLocaleString()} delivered · ${qa.canceled_or_unavailable.toLocaleString()} canceled`],
    ['Unique Real Buyers', qa.unique_real_customers.toLocaleString(), `vs ${qa.total_customer_order_keys.toLocaleString()} order-level customer_id keys`],
    ['Multi-Review Orders Resolved', qa.multi_review_orders.toLocaleString(), `Pre-aggregated at order_id grain (zero fan-out)`],
    ['Sellers & Products', `${qa.total_sellers.toLocaleString()} / ${qa.total_products.toLocaleString()}`, `${qa.total_order_item_lines.toLocaleString()} item lines`],
    ...fwd.map((f) => [
      `Forecast ${f.order_month}`,
      fmtBRL(f.forecast_gmv_brl),
      `80% CI: ${fmtBRL(f.lower_80_brl)} – ${fmtBRL(f.upper_80_brl)}`,
    ]),
    ['Statistical Proof (Late→Bad)', 'Chi² = 12,696.5', '5.88x Relative Risk · p < 1e-300'],
  ];
  document.getElementById('qaGrid').innerHTML = qaItems
    .map(([k, v, s]) => `<div class="qa-box mono"><span>${k}</span><strong class="cyan">${v}</strong><small>${s}</small></div>`)
    .join('');
}

function updateSlaSimulator() {
  const cutPct = Number(document.getElementById('slLateCut').value);
  const voucherCost = Number(document.getElementById('slCost').value);
  const savedLtv = Number(document.getElementById('slLtv').value);

  document.getElementById('valLateCut').textContent = `${cutPct}%`;
  document.getElementById('valCost').textContent = `R$${voucherCost}`;
  document.getElementById('valLtv').textContent = `R$${savedLtv}`;

  const st = DATA.metrics.statistical_tests;
  const ordersShifted = Math.round(st.late_orders_count * (cutPct / 100));
  const riskDrop = (st.bad_review_rate_late_pct - st.bad_review_rate_ontime_pct) / 100; // 0.448
  const badReviewsPrevented = Math.round(ordersShifted * riskDrop);
  const ratingGain = (ordersShifted * (st.avg_rating_ontime - st.avg_rating_late)) / DATA.metrics.executive_kpis.delivered_enriched_orders;
  const newAvgRating = (DATA.metrics.executive_kpis.avg_review_score + ratingGain).toFixed(3);
  const programCost = ordersShifted * voucherCost;
  const grossSaved = badReviewsPrevented * savedLtv;
  const netImpact = grossSaved - programCost;
  const roiPct = programCost > 0 ? ((netImpact / programCost) * 100).toFixed(1) : '0.0';

  document.getElementById('simNetBadge').textContent = `${netImpact >= 0 ? '+' : ''}${fmtBRL(netImpact)} (${roiPct}% ROI)`;
  document.getElementById('slaSimResults').innerHTML = [
    ['Late Orders Prevented', ordersShifted.toLocaleString(), 'cyan'],
    ['1–2★ Bad Reviews Avoided', badReviewsPrevented.toLocaleString(), 'emerald'],
    ['Projected Avg Star Rating', `${newAvgRating}★ (+${ratingGain.toFixed(3)})`, 'amber'],
    ['Net Financial Impact', `${netImpact >= 0 ? '+' : ''}${fmtBRL(netImpact)}`, netImpact >= 0 ? 'emerald' : 'rose'],
  ]
    .map(([l, v, col]) => `<div class="sim-kpi mono"><span>${l}</span><strong class="${col}">${v}</strong></div>`)
    .join('');
}

function renderStates() {
  const c = chartColors();
  const top12 = DATA.states.slice(0, 12);
  makeOrReplace('chartStates', {
    type: 'bar',
    data: {
      labels: top12.map((s) => s.customer_state),
      datasets: [
        { label: 'Late Delivery %', data: top12.map((s) => s.late_delivery_pct), backgroundColor: c.amber, borderRadius: 5 },
        { label: 'Bad Review %', data: top12.map((s) => s.bad_review_pct), backgroundColor: c.rose, borderRadius: 5 },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { labels: { color: c.text } } },
      scales: {
        x: { ticks: { color: c.text }, grid: { color: c.grid } },
        y: { ticks: { color: c.text, callback: (v) => `${v}%` }, grid: { color: c.grid } },
      },
    },
  });
  renderStateTable();
}

function renderStateTable() {
  const q = (document.getElementById('stateSearch')?.value || '').trim().toLowerCase();
  const rows = DATA.states
    .filter((s) => !q || s.customer_state.toLowerCase().includes(q))
    .sort((a, b) => {
      const av = a[stateSort.key];
      const bv = b[stateSort.key];
      return typeof av === 'string' ? av.localeCompare(bv) * stateSort.dir : (av - bv) * stateSort.dir;
    });

  document.querySelector('#stateTable tbody').innerHTML = rows
    .map(
      (s) => `
      <tr>
        <td><strong>${s.customer_state}</strong></td>
        <td>${s.orders.toLocaleString()}</td>
        <td class="cyan">${fmtBRL(s.gmv_brl)}</td>
        <td>${s.avg_delivery_days.toFixed(1)}d</td>
        <td class="${s.late_delivery_pct >= 10 ? 'rose' : 'amber'}">${s.late_delivery_pct.toFixed(2)}%</td>
        <td>${s.same_state_pct.toFixed(1)}%</td>
        <td>${s.avg_freight_ratio_pct.toFixed(1)}%</td>
        <td>${s.avg_review_score.toFixed(2)}★</td>
        <td class="${s.bad_review_pct >= 15 ? 'rose' : ''}">${s.bad_review_pct.toFixed(2)}%</td>
      </tr>`
    )
    .join('');
}

function renderPareto() {
  const c = chartColors();
  const top12 = DATA.categories.slice(0, 12);
  makeOrReplace('chartCatPareto', {
    data: {
      labels: top12.map((r) => r.category_en.replace(/_/g, ' ')),
      datasets: [
        {
          type: 'bar',
          label: 'GMV (R$)',
          data: top12.map((r) => r.gmv_brl),
          backgroundColor: 'rgba(0,229,255,0.75)',
          borderRadius: 5,
          yAxisID: 'y',
        },
        {
          type: 'line',
          label: 'Cumulative GMV %',
          data: top12.map((r) => r.cum_gmv_share_pct),
          borderColor: c.emerald,
          borderWidth: 2.5,
          pointRadius: 3.5,
          yAxisID: 'y1',
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { labels: { color: c.text } } },
      scales: {
        x: { ticks: { color: c.text, maxRotation: 38, font: { size: 10 } }, grid: { color: c.grid } },
        y: { ticks: { color: c.text, callback: (v) => fmtBRL(v) }, grid: { color: c.grid } },
        y1: { position: 'right', min: 0, max: 100, ticks: { color: c.emerald, callback: (v) => `${v}%` }, grid: { drawOnChartArea: false } },
      },
    },
  });

  const sq = DATA.seller_quintiles;
  makeOrReplace('chartSellerQuintile', {
    type: 'bar',
    data: {
      labels: sq.map((q) => `Q${q.gmv_quintile} (${q.gmv_quintile === 1 ? 'Top 20%' : `${q.sellers} sellers`})`),
      datasets: [
        {
          label: 'Share of Active Seller GMV (%)',
          data: sq.map((q) => q.gmv_share_pct),
          backgroundColor: [c.violet, c.cyan, '#38bdf8', '#64748b', '#475569'],
          borderRadius: 6,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { labels: { color: c.text } } },
      scales: {
        x: { ticks: { color: c.text }, grid: { color: c.grid } },
        y: { ticks: { color: c.text, callback: (v) => `${v}%` }, grid: { color: c.grid } },
      },
    },
  });

  renderCatTable();
}

function renderCatTable() {
  const q = (document.getElementById('catSearch')?.value || '').trim().toLowerCase();
  const rows = DATA.categories.filter((r) => !q || r.category_en.toLowerCase().includes(q));
  document.querySelector('#catTable tbody').innerHTML = rows
    .map(
      (r) => `
      <tr>
        <td><strong>${r.category_en}</strong></td>
        <td>${r.orders.toLocaleString()}</td>
        <td class="cyan">${fmtBRL(r.gmv_brl)}</td>
        <td>R$${r.avg_order_value.toFixed(0)}</td>
        <td>${r.avg_freight_ratio_pct.toFixed(1)}%</td>
        <td>${r.avg_delivery_days.toFixed(1)}d</td>
        <td class="${r.late_delivery_pct >= 10 ? 'amber' : ''}">${r.late_delivery_pct.toFixed(2)}%</td>
        <td>${r.avg_review_score.toFixed(2)}★</td>
        <td class="${r.bad_review_pct >= 15 ? 'rose' : ''}">${r.bad_review_pct.toFixed(2)}%</td>
        <td class="emerald">${r.cum_gmv_share_pct.toFixed(1)}%</td>
      </tr>`
    )
    .join('');
}

function renderML() {
  const c = chartColors();
  const ml = DATA.metrics.bad_review_ml;
  const sel = ml.selected_model;

  document.querySelector('#mlBenchTable tbody').innerHTML = Object.entries(ml.models)
    .map(([name, m]) => {
      const isWin = name === sel;
      return `
        <tr class="${isWin ? 'row-hi' : ''}">
          <td><strong>${name}${isWin ? ' ★' : ''}</strong></td>
          <td>${m.val_roc_auc.toFixed(4)}</td>
          <td>${m.val_pr_auc.toFixed(4)}</td>
          <td class="cyan">${m.test_roc_auc.toFixed(4)} [${m.test_roc_auc_ci95[0].toFixed(3)}, ${m.test_roc_auc_ci95[1].toFixed(3)}]</td>
          <td class="emerald">${m.test_pr_auc.toFixed(4)}</td>
          <td>${m.test_brier.toFixed(4)}</td>
        </tr>`;
    })
    .join('');

  const roi = ml.roi_optimization;
  document.getElementById('roiCompareBox').innerHTML = `
    <div class="roi-card mono">
      <span>DEFAULT THRESHOLD (0.50)</span>
      <strong>R$${roi.default_050_test.net_profit_brl.toLocaleString()}</strong>
      <small>${roi.default_050_test.flagged_orders} flagged · ${roi.default_050_test.true_bad_caught} bad caught (${roi.default_050_test.recall_pct}% recall)</small>
    </div>
    <div class="roi-card win mono">
      <span>VAL-OPTIMIZED THRESHOLD (${roi.val_optimized_test.threshold}) · +${roi.net_profit_lift_pct}% LIFT</span>
      <strong class="emerald">R$${roi.val_optimized_test.net_profit_brl.toLocaleString()}</strong>
      <small>${roi.val_optimized_test.flagged_orders} flagged · ${roi.val_optimized_test.true_bad_caught} bad caught (${roi.val_optimized_test.recall_pct}% recall)</small>
    </div>`;

  // SHAP Chart
  const shap = [...ml.top_shap_features].reverse();
  makeOrReplace('chartShap', {
    type: 'bar',
    data: {
      labels: shap.map((s) => s.feature),
      datasets: [
        {
          label: 'Mean |SHAP|',
          data: shap.map((s) => s.mean_abs_shap),
          backgroundColor: shap.map((s) => (s.direction === 'increases_risk' ? c.rose : c.emerald)),
          borderRadius: 5,
        },
      ],
    },
    options: {
      indexAxis: 'y',
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        x: { ticks: { color: c.text }, grid: { color: c.grid } },
        y: { ticks: { color: c.text, font: { size: 11 } }, grid: { display: false } },
      },
    },
  });

  // Populate Queue Filters once
  const stSel = document.getElementById('qStateFilter');
  if (stSel.options.length === 1) {
    const uniqSt = [...new Set(DATA.queue.map((r) => r.customer_state))].sort();
    uniqSt.forEach((s) => stSel.insertAdjacentHTML('beforeend', `<option value="${s}">${s}</option>`));
    const uniqCat = [...new Set(DATA.queue.map((r) => r.category_en))].sort();
    const catSel = document.getElementById('qCatFilter');
    uniqCat.forEach((cat) => catSel.insertAdjacentHTML('beforeend', `<option value="${cat}">${cat}</option>`));
  }
  renderQueueTable();
}

function renderQueueTable() {
  const st = document.getElementById('qStateFilter').value;
  const cat = document.getElementById('qCatFilter').value;
  const lateOnly = document.getElementById('qLateOnly').checked;
  const minP = Number(document.getElementById('qMinProb').value);
  document.getElementById('qMinProbVal').textContent = minP.toFixed(2);

  const filtered = DATA.queue.filter(
    (r) =>
      (!st || r.customer_state === st) &&
      (!cat || r.category_en === cat) &&
      (!lateOnly || r.is_late_delivery === 1) &&
      r.bad_review_prob >= minP
  );

  const gmvRisk = filtered.reduce((acc, r) => acc + (r.gross_order_value || 0), 0);
  document.getElementById('queueCount').textContent = filtered.length.toLocaleString();
  document.getElementById('queueGmv').textContent = fmtBRL(gmvRisk);

  document.querySelector('#queueTable tbody').innerHTML = filtered
    .slice(0, 120)
    .map(
      (r) => `
      <tr>
        <td>${r.order_short}…</td>
        <td>${r.order_date}</td>
        <td>${r.seller_state} → <strong>${r.customer_state}</strong></td>
        <td>${r.category_en}</td>
        <td class="cyan">R$${Number(r.gross_order_value).toFixed(0)}</td>
        <td>${r.item_count}</td>
        <td class="${r.delivery_delay_days > 0 ? 'rose' : 'emerald'}">${r.delivery_delay_days > 0 ? '+' : ''}${Number(r.delivery_delay_days).toFixed(1)}d</td>
        <td><span class="prob-pill ${r.bad_review_prob >= 0.5 ? 'prob-high' : 'prob-med'}">${(r.bad_review_prob * 100).toFixed(1)}%</span></td>
        <td class="${r.review_score <= 2 ? 'rose' : 'emerald'}">${r.review_score}★</td>
      </tr>`
    )
    .join('');
}

function applyLang(l) {
  lang = l;
  document.documentElement.lang = l;
  document.documentElement.dir = l === 'ar' ? 'rtl' : 'ltr';
  document.querySelectorAll('[data-i18n]').forEach((el) => {
    const k = el.getAttribute('data-i18n');
    if (I18N[l][k]) el.textContent = I18N[l][k];
  });
  document.getElementById('langToggle').textContent = l === 'en' ? 'عربي' : 'EN';
}

function renderActiveTab() {
  const active = document.querySelector('.tab-btn.active')?.dataset.tab || 'overview';
  if (active === 'overview') renderOverview(document.querySelector('#gmvViewToggle .seg-btn.active')?.dataset.mode || 'forecast');
  if (active === 'sla') { updateSlaSimulator(); renderStates(); }
  if (active === 'pareto') renderPareto();
  if (active === 'ml') renderML();
}

document.addEventListener('DOMContentLoaded', () => {
  if (new URLSearchParams(location.search).get('embed') === '1') {
    document.body.classList.add('embed-mode');
  }

  // Tab switching
  document.querySelectorAll('.tab-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('.tab-btn').forEach((b) => { b.classList.remove('active'); b.setAttribute('aria-selected', 'false'); });
      document.querySelectorAll('.tab-panel').forEach((p) => p.classList.remove('active'));
      btn.classList.add('active');
      btn.setAttribute('aria-selected', 'true');
      document.getElementById(`panel-${btn.dataset.tab}`).classList.add('active');
      if (DATA) renderActiveTab();
    });
  });

  // Theme & Lang
  document.getElementById('themeToggle').addEventListener('click', () => {
    const next = document.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', next);
    document.getElementById('themeToggle').textContent = next === 'dark' ? '☀' : '☾';
    if (DATA) renderActiveTab();
  });
  document.getElementById('langToggle').addEventListener('click', () => applyLang(lang === 'en' ? 'ar' : 'en'));

  // Overview toggle
  document.querySelectorAll('#gmvViewToggle .seg-btn').forEach((b) => {
    b.addEventListener('click', () => {
      document.querySelectorAll('#gmvViewToggle .seg-btn').forEach((x) => x.classList.remove('active'));
      b.classList.add('active');
      if (DATA) renderOverview(b.dataset.mode);
    });
  });

  // SLA Simulator + Table sort/filter
  ['slLateCut', 'slCost', 'slLtv'].forEach((id) => document.getElementById(id).addEventListener('input', () => DATA && updateSlaSimulator()));
  document.getElementById('stateSearch').addEventListener('input', () => DATA && renderStateTable());
  document.querySelectorAll('#stateTable th[data-sort]').forEach((th) => {
    th.addEventListener('click', () => {
      const k = th.dataset.sort;
      stateSort.dir = stateSort.key === k ? stateSort.dir * -1 : -1;
      stateSort.key = k;
      if (DATA) renderStateTable();
    });
  });

  // Category search & Queue filters
  document.getElementById('catSearch').addEventListener('input', () => DATA && renderCatTable());
  ['qStateFilter', 'qCatFilter', 'qLateOnly', 'qMinProb'].forEach((id) =>
    document.getElementById(id).addEventListener('input', () => DATA && renderQueueTable())
  );

  fetch('dashboard_data.json')
    .then((r) => r.json())
    .then((json) => {
      DATA = json;
      renderOverview('forecast');
      updateSlaSimulator();
    });
});
