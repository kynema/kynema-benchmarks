/* Kynema-SGF monthly regression dashboard and case pages.
 *
 * Data comes from _static/regression/summary.js (window.KYNEMA_REGRESSION)
 * and, on a case page, _static/regression/case_<id>.js
 * (window.KYNEMA_REGRESSION_CASE). Both are written at build time by the
 * kynema_regression Sphinx extension.
 */
(function () {
  "use strict";

  const SVGNS = "http://www.w3.org/2000/svg";
  const RUN_COLOR = "#c0392b";
  const PREV_COLOR = "#7f8c8d";
  const REF_COLORS = ["#1f2d3d", "#2471a3", "#1e8449", "#7d3c98", "#b9770e"];

  // ---------------------------------------------------------------- helpers
  function el(tag, attrs, children) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === null || v === undefined || v === false) continue;
      if (k === "text") node.textContent = v;
      else if (k === "html") node.innerHTML = v;
      else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
      else node.setAttribute(k, v === true ? "" : v);
    }
    for (const c of [].concat(children || [])) {
      if (c === null || c === undefined) continue;
      node.appendChild(typeof c === "string" ? document.createTextNode(c) : c);
    }
    return node;
  }

  function svg(tag, attrs, children) {
    const node = document.createElementNS(SVGNS, tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === null || v === undefined) continue;
      if (k === "text") node.textContent = v;
      else node.setAttribute(k, v);
    }
    for (const c of [].concat(children || [])) if (c) node.appendChild(c);
    return node;
  }

  function fmt(v, digits) {
    if (v === null || v === undefined || !isFinite(v)) return "–";
    if (digits === undefined) {
      const a = Math.abs(v);
      if (a !== 0 && (a < 1e-3 || a >= 1e5)) return v.toExponential(2);
      digits = a >= 100 ? 0 : a >= 10 ? 1 : a >= 1 ? 2 : 3;
    }
    return v.toLocaleString(undefined, { minimumFractionDigits: digits, maximumFractionDigits: digits });
  }

  function fmtPct(v) {
    if (v === null || v === undefined || !isFinite(v)) return "–";
    const a = Math.abs(v).toFixed(1);
    return (a === "0.0" ? "±" : v > 0 ? "+" : "−") + a + "%";
  }

  function fmtRel(v) {
    if (v === null || v === undefined || !isFinite(v)) return "–";
    if (v === 0) return "0";
    if (v < 1e-4) return v.toExponential(1);
    return (100 * v).toFixed(v < 0.01 ? 2 : 1) + "%";
  }

  function monthName(m) {
    if (!m) return "–";
    const [y, mo] = m.split("-").map(Number);
    return new Date(Date.UTC(y, mo - 1, 1)).toLocaleString(undefined, { month: "short", year: "numeric", timeZone: "UTC" });
  }

  function shortSha(sha) {
    return sha ? sha.slice(0, 9) : "–";
  }

  // The kynema-benchmarks commit a run's inputs came from, linked to the
  // case's folder at that commit. "-dirty" marks uncommitted changes.
  function inputsCommit(version, caseDir) {
    if (!version || version === "unknown") return el("span", { class: "kr-muted", text: "not recorded" });
    const dirty = /-dirty$/.test(version);
    const sha = version.replace(/-dirty$/, "").replace(/^.*-g([0-9a-f]+)$/, "$1");
    const link = el("a", { href: "https://github.com/Kynema/kynema-benchmarks/tree/" + sha + "/kynema-sgf/" + (caseDir || ""),
      title: "kynema-benchmarks commit of the inputs" }, el("code", { class: "kr-sha", text: sha.slice(0, 7) }));
    return dirty ? el("span", {}, [link, el("span", { class: "kr-worse kr-small", text: " with uncommitted changes" })]) : link;
  }

  function changeClass(pct, flag) {
    if (pct === null || pct === undefined || !isFinite(pct)) return "kr-neutral";
    if (Math.abs(pct) <= flag) return "kr-neutral";
    return pct > 0 ? "kr-worse" : "kr-better";
  }

  const STATUS = {
    ok: ["Passing", "kr-status-ok"],
    changed: ["Changed", "kr-status-changed"],
    attention: ["Needs attention", "kr-status-bad"],
    pending: ["No runs yet", "kr-status-pending"],
  };

  function statusBadge(status) {
    const [text, cls] = STATUS[status] || STATUS.pending;
    return el("span", { class: "kr-badge " + cls, text });
  }

  // The time-step variability to note: the CFL range for a fixed time step,
  // the time-step range for an adaptive one. Returns [range, detail, spread].
  function timestepText(ts) {
    if (!ts || ts.min === undefined || ts.min === null) return null;
    const spread = ts.cv !== undefined && ts.cv !== null ? `spread ${fmt(100 * ts.cv, 2)}% (std/mean)` : "";
    if (ts.quantity === "cfl")
      return [`CFL ${fmt(ts.min, 3)} – ${fmt(ts.max, 3)}`, `fixed dt${ts.fixed_dt ? " " + fmt(ts.fixed_dt) + " s" : ""}`, spread];
    return [`dt ${fmt(ts.min, 3)} – ${fmt(ts.max, 3)} s`, `adaptive${ts.target_cfl ? ", CFL " + fmt(ts.target_cfl, 3) : ""}`, spread];
  }

  function issuesList(issues) {
    return (issues || []).map(t => el("span", { class: "kr-issue", text: t }));
  }

  // ------------------------------------------------------------------ chart
  function niceTicks(lo, hi, n) {
    if (!(hi > lo)) { hi = lo + 1; }
    const span = hi - lo;
    const step0 = Math.pow(10, Math.floor(Math.log10(span / n)));
    const err = (span / n) / step0;
    const step = step0 * (err >= 7.5 ? 10 : err >= 3.5 ? 5 : err >= 1.5 ? 2 : 1);
    const ticks = [];
    for (let i = Math.ceil(lo / step); i * step <= hi + step * 1e-9; i++) ticks.push(+(i * step).toPrecision(12));
    return ticks;
  }

  function logTicks(lo, hi) {
    const ticks = [];
    for (let e = Math.floor(Math.log10(lo)); e <= Math.ceil(Math.log10(hi)); e++) {
      const t = Math.pow(10, e);
      if (t >= lo * 0.999 && t <= hi * 1.001) ticks.push(t);
    }
    return ticks;
  }

  function tickLabel(t) {
    const a = Math.abs(t);
    if (a !== 0 && (a < 1e-3 || a >= 1e5)) return t.toExponential(0);
    return String(+t.toPrecision(6));
  }

  /* series: [{x, y, color, dash, width, label, markers}] */
  function lineChart(opts) {
    const W = opts.width || 460, H = opts.height || 320;
    const m = { l: 62, r: 14, t: 12, b: 44 };
    const pw = W - m.l - m.r, ph = H - m.t - m.b;
    const pts = [];
    for (const s of opts.series) for (let i = 0; i < s.x.length; i++) {
      if (s.x[i] !== null && s.y[i] !== null) pts.push([s.x[i], s.y[i]]);
    }
    const range = (idx, lim, log) => {
      if (lim && lim[0] !== null && lim[1] !== null && lim[1] > lim[0]) return lim.slice();
      let vals = pts.map(p => p[idx]);
      if (log) vals = vals.filter(v => v > 0);
      let lo = Math.min(...vals), hi = Math.max(...vals);
      if (!isFinite(lo)) { lo = 0; hi = 1; }
      if (lo === hi) { const d = Math.abs(lo) * 0.05 || 1; lo -= d; hi += d; }
      if (!log) { const pad = 0.04 * (hi - lo); lo -= pad; hi += pad; }
      return [lo, hi];
    };
    const [x0, x1] = range(0, opts.xlim, opts.xlog);
    const [y0, y1] = range(1, opts.ylim, opts.ylog);
    const tx = opts.xlog ? v => m.l + pw * (Math.log10(v) - Math.log10(x0)) / (Math.log10(x1) - Math.log10(x0))
                         : v => m.l + pw * (v - x0) / (x1 - x0);
    const ty = opts.ylog ? v => m.t + ph * (1 - (Math.log10(v) - Math.log10(y0)) / (Math.log10(y1) - Math.log10(y0)))
                         : v => m.t + ph * (1 - (v - y0) / (y1 - y0));

    const root = svg("svg", { viewBox: `0 0 ${W} ${H}`, class: "kr-chart", role: "img", "aria-label": opts.aria || "chart" });
    const clipId = "kr-clip-" + Math.random().toString(36).slice(2);
    root.appendChild(svg("defs", {}, svg("clipPath", { id: clipId }, svg("rect", { x: m.l, y: m.t, width: pw, height: ph }))));

    const grid = svg("g", { class: "kr-grid" });
    const xt = opts.xticks || (opts.xlog ? logTicks(x0, x1) : niceTicks(x0, x1, 5));
    const yt = opts.xlog && false ? [] : (opts.ylog ? logTicks(y0, y1) : niceTicks(y0, y1, 5));
    for (const t of xt) {
      if (t < x0 || t > x1) continue;
      const X = tx(t);
      grid.appendChild(svg("line", { x1: X, x2: X, y1: m.t, y2: m.t + ph }));
      grid.appendChild(svg("text", { x: X, y: m.t + ph + 16, "text-anchor": "middle", class: "kr-tick",
        text: opts.xtickFormat ? opts.xtickFormat(t) : tickLabel(t) }));
    }
    for (const t of yt) {
      if (t < y0 || t > y1) continue;
      const Y = ty(t);
      grid.appendChild(svg("line", { x1: m.l, x2: m.l + pw, y1: Y, y2: Y }));
      grid.appendChild(svg("text", { x: m.l - 6, y: Y + 4, "text-anchor": "end", class: "kr-tick", text: tickLabel(t) }));
    }
    root.appendChild(grid);
    root.appendChild(svg("rect", { x: m.l, y: m.t, width: pw, height: ph, class: "kr-frame" }));

    const lines = svg("g", { "clip-path": `url(#${clipId})` });
    for (const s of opts.series) {
      let d = "", pen = false;
      for (let i = 0; i < s.x.length; i++) {
        const x = s.x[i], y = s.y[i];
        const ok = x !== null && y !== null && (!opts.xlog || x > 0) && (!opts.ylog || y > 0);
        if (!ok) { pen = false; continue; }
        d += (pen ? "L" : "M") + tx(x).toFixed(2) + "," + ty(y).toFixed(2);
        pen = true;
      }
      if (d) lines.appendChild(svg("path", { d, fill: "none", stroke: s.color, "stroke-width": s.width || 1.6,
        "stroke-dasharray": s.dash || null, "stroke-linejoin": "round", "stroke-linecap": "round" }));
      if (s.markers) for (let i = 0; i < s.x.length; i++) {
        if (s.x[i] === null || s.y[i] === null) continue;
        lines.appendChild(svg("circle", { cx: tx(s.x[i]), cy: ty(s.y[i]), r: 3.2, fill: s.color }));
      }
    }
    root.appendChild(lines);
    if (opts.xlabel) root.appendChild(svg("text", { x: m.l + pw / 2, y: H - 6, "text-anchor": "middle", class: "kr-axis-label", text: opts.xlabel }));
    if (opts.ylabel) root.appendChild(svg("text", { x: 14, y: m.t + ph / 2, "text-anchor": "middle", class: "kr-axis-label",
      transform: `rotate(-90 14 ${m.t + ph / 2})`, text: opts.ylabel }));

    const legend = el("div", { class: "kr-legend" }, opts.series.filter(s => s.label).map(s =>
      el("span", { class: "kr-legend-item" }, [
        (() => { const sw = svg("svg", { width: 26, height: 10 }); sw.appendChild(svg("line", { x1: 1, x2: 25, y1: 5, y2: 5,
          stroke: s.color, "stroke-width": 2.2, "stroke-dasharray": s.dash || null })); return sw; })(),
        s.label,
      ])));
    return el("div", { class: "kr-chart-wrap" }, [root, legend]);
  }

  function sparkline(values, opts) {
    opts = opts || {};
    const W = opts.width || 90, H = opts.height || 26;
    const vals = values.map((v, i) => [i, v]).filter(p => p[1] !== null && p[1] !== undefined && isFinite(p[1]));
    const root = svg("svg", { width: W, height: H, viewBox: `0 0 ${W} ${H}`, class: "kr-spark", "aria-hidden": "true" });
    if (vals.length < 2) return root;
    const lo = Math.min(...vals.map(p => p[1])), hi = Math.max(...vals.map(p => p[1]));
    const n = values.length - 1;
    const X = i => 3 + (W - 6) * i / n;
    const Y = v => hi === lo ? H / 2 : 3 + (H - 6) * (1 - (v - lo) / (hi - lo));
    root.appendChild(svg("polyline", { points: vals.map(p => X(p[0]) + "," + Y(p[1])).join(" "), fill: "none",
      stroke: "#5d6d7e", "stroke-width": 1.4 }));
    const last = vals[vals.length - 1];
    root.appendChild(svg("circle", { cx: X(last[0]), cy: Y(last[1]), r: 2.6, fill: opts.color || RUN_COLOR }));
    return root;
  }

  // ------------------------------------------------------------- dashboard
  function caseUrl(id, anchor) {
    return `cases/${id}.html` + (anchor ? "#" + anchor : "");
  }

  function renderDashboard(root) {
    const data = window.KYNEMA_REGRESSION;
    if (!data) { root.textContent = "Regression data did not load."; return; }
    const suite = data.suite, cases = data.cases;
    const flag = suite.performance_change_flag_pct;
    const months = cases.flatMap(c => c.history.map(h => h.month)).sort();
    const latestMonth = months.length ? months[months.length - 1] : null;

    if (suite.demo) root.appendChild(el("div", { class: "kr-demo", text:
      "Preview: this page is built from synthetic data to show the layout. It is not a record of real runs." }));

    const counts = { ok: 0, changed: 0, attention: 0, pending: 0 };
    for (const c of cases) counts[c.status] = (counts[c.status] || 0) + 1;
    root.appendChild(el("div", { class: "kr-summary" }, [
      el("div", { class: "kr-summary-item" }, [el("div", { class: "kr-summary-value", text: monthName(latestMonth) }),
        el("div", { class: "kr-summary-label", text: "Latest run" })]),
      el("div", { class: "kr-summary-item" }, [el("div", { class: "kr-summary-value", text: String(cases.length) }),
        el("div", { class: "kr-summary-label", text: "Cases" })]),
      el("div", { class: "kr-summary-item" }, [el("div", { class: "kr-summary-value", text: String(counts.ok) }),
        el("div", { class: "kr-summary-label", text: "Passing" })]),
      el("div", { class: "kr-summary-item" }, [el("div", { class: "kr-summary-value", text: String(counts.changed) }),
        el("div", { class: "kr-summary-label", text: "Changed" })]),
      el("div", { class: "kr-summary-item" }, [el("div", { class: "kr-summary-value", text: String(counts.attention) }),
        el("div", { class: "kr-summary-label", text: "Need attention" })]),
    ]));

    const table = el("table", { class: "kr-table" });
    table.appendChild(el("thead", {}, el("tr", {}, [
      el("th", { text: "Case" }), el("th", { text: "Last run" }),
      el("th", { text: "Time step", title: "CFL range for a fixed time step; time-step range for an adaptive one" }),
      el("th", { text: "Time per step", title: "Mean wall time per time step, and change from the previous month" }),
      el("th", { text: "Core-hours" }),
      el("th", { text: "Curve change", title: "Largest relative L2 difference of any result curve from the previous month" }),
      el("th", { text: "Key results" }),
    ])));
    const body = el("tbody");
    for (const c of cases) {
      const h = c.history, last = h[h.length - 1];
      const cmp = c.latest ? c.latest.comparison : {};
      const thumb = c.visual ? (c.visual.type === "video"
        ? el("img", { src: "../../_static/regression/" + (c.visual.poster || ""), alt: "", class: "kr-thumb" })
        : el("img", { src: "../../_static/regression/" + c.visual.src, alt: "", class: "kr-thumb" }))
        : el("div", { class: "kr-thumb kr-thumb-empty", text: c.area.split(" ").map(w => w[0]).join("").slice(0, 3).toUpperCase() });
      const caseCell = el("td", { class: "kr-case-cell" }, el("a", { href: caseUrl(c.id), class: "kr-case-link" }, [
        thumb, el("span", {}, [el("strong", { text: c.title }), el("br"), el("span", { class: "kr-muted", text: c.area }),
          c.comparison && c.comparison.abbreviated ? el("span", {}, [el("br"), el("span", { class: "kr-tag",
            title: c.comparison.benchmark, text: "Abbreviated from the full benchmark" })]) : null]),
      ]));
      const ts = last ? timestepText(last.timestep) : null;
      const tsCell = el("td", {}, ts ? el("a", { href: caseUrl(c.id, "checks"), class: "kr-cell-link", title: ts[2] }, [
        el("span", { class: "kr-num kr-nowrap", text: ts[0] }), el("br"), el("span", { class: "kr-muted kr-small", text: ts[1] }),
      ]) : el("span", { class: "kr-muted", text: "–" }));
      const perfCell = el("td", {}, last ? el("a", { href: caseUrl(c.id, "performance"), class: "kr-cell-link",
        title: "Performance history" }, [
        el("span", { class: "kr-num", text: fmt(last.s_per_step, 2) + " s" }),
        el("span", { class: "kr-change " + changeClass(cmp.perf_change_pct, flag), text: fmtPct(cmp.perf_change_pct) }),
        sparkline(h.map(x => x.s_per_step)),
        cmp.nodes_changed ? el("span", { class: "kr-note", text: "node count changed" }) : null,
      ]) : el("span", { class: "kr-muted", text: "–" }));
      const coreCell = el("td", {}, last ? el("a", { href: caseUrl(c.id, "performance"), class: "kr-cell-link" }, [
        el("span", { class: "kr-num", text: fmt(last.core_hours, 0) }),
        el("span", { class: "kr-change " + changeClass(cmp.core_hours_change_pct, flag), text: fmtPct(cmp.core_hours_change_pct) }),
      ]) : el("span", { class: "kr-muted", text: "–" }));
      const curveCell = el("td", {}, last ? el("a", { href: caseUrl(c.id, "results"), class: "kr-cell-link" }, [
        el("span", { class: "kr-num " + (cmp.curve_change_max > suite.curve_change_flag ? "kr-worse" : ""),
          text: cmp.previous_month ? fmtRel(cmp.curve_change_max) : "first run" }),
      ]) : el("span", { class: "kr-muted", text: "–" }));
      const metricCell = el("td", {}, last ? el("a", { href: caseUrl(c.id, "metrics"), class: "kr-cell-link kr-metrics" },
        c.metrics_def.map(md => {
          const v = last.metrics[md.key];
          const pct = cmp.previous_month && h.length > 1 ? pctChange(v, h[h.length - 2].metrics[md.key]) : null;
          return el("span", { class: "kr-metric" }, [
            el("span", { class: "kr-metric-label", text: md.label }),
            el("span", { class: "kr-num", text: fmt(v, md.digits) + (md.unit && md.unit !== "%" ? " " + md.unit : md.unit === "%" ? "%" : "") }),
            pct !== null ? el("span", { class: "kr-change kr-neutral", text: fmtPct(pct) }) : null,
          ]);
        })) : el("span", { class: "kr-muted", text: "–" }));
      body.appendChild(el("tr", {}, [caseCell,
        el("td", { class: "kr-run-cell" }, [statusBadge(c.status)].concat(last ? issuesList(last.issues).concat([el("br"),
          el("span", { text: monthName(last.month) }), el("br"),
          el("span", { class: "kr-muted kr-small", text: "Kynema-SGF " }),
          el("code", { class: "kr-sha", title: "Kynema-SGF commit", text: shortSha(last.sha).slice(0, 7) }), el("br"),
          el("span", { class: "kr-muted kr-small", text: "Inputs " }), inputsCommit(last.benchmarks_version, c.case_dir)]) : [])),
        tsCell, perfCell, coreCell, curveCell, metricCell]));
    }
    table.appendChild(body);
    root.appendChild(el("div", { class: "kr-table-wrap" }, table));
    root.appendChild(el("p", { class: "kr-footnote", text:
      `Changes are relative to each case's previous monthly run. Time per step and core-hours are flagged when they change by more than ${flag}%; ` +
      `result curves are flagged when any curve differs from the previous month by more than ${fmtRel(suite.curve_change_flag)} (relative L2). ` +
      "A run needs attention if it did not finish, stopped before its stop time or step, printed a NaN or Inf, had every linear solve report 0 iterations for 10 or more steps in a row (how a NaN usually shows), had any linear solve reach its iteration cap, or if its input stopped the run, uses deprecated options, sets options the code does not read, or differs unexpectedly from the full benchmark input. " +
      "Cases marked as abbreviated are shorter or coarser than their full benchmark so that they can run every month: disagreement with their reference data is expected, while comparisons between monthly runs are direct. " +
      "Each run lists the Kynema-SGF commit it ran and the kynema-benchmarks commit its inputs came from. " +
      `Runs on ${suite.machine}.` }));
  }

  function pctChange(a, b) {
    if (a === null || a === undefined || b === null || b === undefined || b === 0) return null;
    return 100 * (a - b) / Math.abs(b);
  }

  // ------------------------------------------------------------- case page
  function renderCase(root) {
    const detail = window.KYNEMA_REGRESSION_CASE;
    const suiteData = window.KYNEMA_REGRESSION;
    if (!detail || !suiteData) { root.textContent = "Regression data did not load."; return; }
    const info = detail.case, summary = detail.summary, months = detail.months;
    const suite = suiteData.suite;
    if (suite.demo) root.appendChild(el("div", { class: "kr-demo", text:
      "Preview: this page is built from synthetic data to show the layout. It is not a record of real runs." }));

    // header: description and visual
    const media = info.visual ? (info.visual.type === "video"
      ? el("video", { src: "../../../_static/regression/" + info.visual.src, poster: info.visual.poster ? "../../../_static/regression/" + info.visual.poster : null,
          controls: true, autoplay: true, muted: true, loop: true, playsinline: true, class: "kr-visual" })
      : el("img", { src: "../../../_static/regression/" + info.visual.src, alt: info.visual.caption || info.title, class: "kr-visual" }))
      : el("div", { class: "kr-visual kr-visual-empty", text: "Visual to come from the first monthly run" });
    const links = [el("a", { href: "../index.html", text: "← All regression cases" })];
    if (info.website_page) links.push(el("a", { href: info.website_page.replace(/^\.\.\//, "../../"), text: "Full case description" }));
    links.push(el("a", { href: info.github, text: "Inputs and scripts on GitHub" }));
    root.appendChild(el("div", { class: "kr-hero" }, [
      el("figure", { class: "kr-figure" }, [media, info.visual && info.visual.caption ? el("figcaption", { text: info.visual.caption }) : null]),
      el("div", { class: "kr-hero-text" }, [
        el("div", {}, [statusBadge(summary.status), el("span", { class: "kr-muted kr-area", text: info.area })]),
        el("p", { text: info.description }),
        info.comparison && info.comparison.reference ? el("p", { class: "kr-caveat" }, el("strong", { text: info.comparison.reference })) : null,
        info.comparison && info.comparison.benchmark ? el("p", { class: "kr-caveat" }, el("strong", { text: info.comparison.benchmark })) : null,
        el("div", { class: "kr-chips" }, (info.features || []).map(f => el("span", { class: "kr-chip", text: f }))),
        el("p", { class: "kr-muted" }, ["Reference: ", info.reference || "–"]),
        el("div", { class: "kr-links" }, links),
      ]),
    ]));

    if (!months.length) {
      root.appendChild(el("p", { class: "kr-empty", text: "This case has not been run in the monthly suite yet." }));
      return;
    }

    // month selector
    const monthIds = months.map(m => m.record.month);
    let current = monthIds.length - 1;
    let compare = monthIds.length - 2;
    const plotArea = el("div");
    const runInfo = el("div");
    const selCur = el("select", { "aria-label": "Month shown" }, monthIds.map((m, i) => el("option", { value: i, text: monthName(m) })));
    const selCmp = el("select", { "aria-label": "Month compared" }, [el("option", { value: -1, text: "none" })]
      .concat(monthIds.map((m, i) => el("option", { value: i, text: monthName(m) }))));
    selCur.value = current; selCmp.value = compare;
    const redraw = () => { current = +selCur.value; compare = +selCmp.value; drawResults(); };
    selCur.addEventListener("change", redraw); selCmp.addEventListener("change", redraw);

    root.appendChild(el("h2", { id: "results", text: "Results" }));
    root.appendChild(el("div", { class: "kr-controls" }, [
      el("label", {}, ["Show ", selCur]), el("label", {}, [" compared with ", selCmp]),
    ]));
    root.appendChild(runInfo);
    root.appendChild(plotArea);

    function drawResults() {
      const cur = months[current], cmpM = compare >= 0 ? months[compare] : null;
      runInfo.replaceChildren(runInfoBlock(cur, cmpM, info.case_dir));
      plotArea.replaceChildren();
      const grid = el("div", { class: "kr-plot-grid" });
      const cmpPlots = cmpM ? Object.fromEntries(cmpM.record.plots.map(p => [p.id, p])) : {};
      const adjacent = cmpM && compare === current - 1;
      for (const p of cur.record.plots) {
        const series = [];
        let ri = 0;
        for (const s of p.series) if (s.role === "reference") {
          series.push({ x: s.x, y: s.y, color: REF_COLORS[ri % REF_COLORS.length], dash: "6 4", width: 1.4, label: s.label });
          ri++;
        }
        const prev = cmpPlots[p.id];
        if (prev) for (const s of prev.series) if (s.role === "run") {
          series.push({ x: s.x, y: s.y, color: PREV_COLOR, width: 1.6, dash: "2 3",
            label: monthName(cmpM.record.month) + (p.series.filter(q => q.role === "run").length > 1 ? " " + s.label : "") });
        }
        for (const s of p.series) if (s.role === "run") {
          series.push({ x: s.x, y: s.y, color: RUN_COLOR, width: 2,
            label: monthName(cur.record.month) + (p.series.filter(q => q.role === "run").length > 1 ? " " + s.label : "") });
        }
        const c = cur.comparison.plots[p.id] || {};
        const badges = [];
        if (adjacent && c.vs_previous !== null && c.vs_previous !== undefined) {
          badges.push(el("span", { class: "kr-pill " + (c.vs_previous > suite.curve_change_flag ? "kr-pill-warn" : ""),
            text: "vs " + monthName(cmpM.record.month) + ": " + fmtRel(c.vs_previous) }));
        }
        for (const [label, d] of Object.entries(c.vs_reference || {})) {
          badges.push(el("span", { class: "kr-pill kr-pill-ref", title: "Relative L2 difference from " + label,
            text: "vs " + label + ": " + fmtRel(d) }));
        }
        grid.appendChild(el("div", { class: "kr-plot", id: "plot-" + p.id }, [
          el("div", { class: "kr-plot-title", text: p.title }),
          lineChart({ series, xlabel: p.xlabel, ylabel: p.ylabel, xlim: p.xlim, ylim: p.ylim, xlog: p.xlog, ylog: p.ylog, aria: p.title }),
          el("div", { class: "kr-pills" }, badges),
        ]));
      }
      plotArea.appendChild(grid);
      if (!cur.record.plots.length) plotArea.appendChild(el("p", { class: "kr-empty", text: "No result curves were recorded for this run." }));
    }
    drawResults();

    // metrics
    root.appendChild(el("h2", { id: "metrics", text: "Error metrics and key results" }));
    root.appendChild(metricsBlock(info, summary, months));

    // performance
    root.appendChild(el("h2", { id: "performance", text: "Performance" }));
    root.appendChild(performanceBlock(summary, suite));

    // checks
    root.appendChild(el("h2", { id: "checks", text: "Run checks" }));
    root.appendChild(checksBlock(months[months.length - 1], summary));

    if (location.hash) {
      const target = document.getElementById(location.hash.slice(1));
      if (target) setTimeout(() => target.scrollIntoView(), 0);
    }
  }

  function runInfoBlock(cur, cmpM, caseDir) {
    const r = cur.record, p = r.performance;
    const items = [
      ["Kynema-SGF", el("code", { text: shortSha(r.kynema_sgf_sha) })],
      ["Inputs (kynema-benchmarks)", inputsCommit(r.benchmarks_version, caseDir)],
      ["Run", r.run_date ? r.run_date.slice(0, 10) : "–"],
      ["Nodes / ranks", `${p.nodes ?? "–"} / ${p.ranks ?? "–"}`],
      ["Steps", fmt(p.steps, 0)],
      ["Final time", fmt(r.checks.final_time)],
    ];
    const block = el("div", { class: "kr-runinfo" }, items.map(([k, v]) =>
      el("span", {}, [el("span", { class: "kr-muted", text: k + " " }), v])));
    const notes = [];
    if (r.benchmarks_version_note) notes.push(el("p", { class: "kr-muted kr-small", text: "Inputs commit: " + r.benchmarks_version_note }));
    if (r.note) notes.push(el("p", { class: "kr-note-block", text: r.note }));
    if (cmpM && cmpM.record.kynema_sgf_sha === r.kynema_sgf_sha) notes.push(el("p", { class: "kr-muted", text: "Both months ran the same Kynema-SGF commit." }));
    if (cmpM && cmpM.record.benchmarks_version !== r.benchmarks_version) notes.push(el("p", { class: "kr-note-block",
      text: "The inputs commit differs between these months: check the case's input changes before attributing differences to the code." }));
    return el("div", {}, [block].concat(notes));
  }

  function metricsBlock(info, summary, months) {
    const wrap = el("div");
    const defs = summary.metrics_def;
    // headline metrics: history table with change from previous month
    const table = el("table", { class: "kr-table kr-table-compact" });
    table.appendChild(el("thead", {}, el("tr", {}, [el("th", { text: "Month" })].concat(
      defs.map(d => el("th", { text: d.label + (d.unit ? ` (${d.unit})` : "") })),
      [el("th", { text: "Largest curve change", title: "Largest relative L2 difference of any result curve from the previous month" })]))));
    const body = el("tbody");
    const hist = summary.history;
    for (let i = hist.length - 1; i >= 0; i--) {
      const h = hist[i], prev = i > 0 ? hist[i - 1] : null;
      body.appendChild(el("tr", {}, [el("td", { text: monthName(h.month) })].concat(
        defs.map(d => {
          const pct = prev ? pctChange(h.metrics[d.key], prev.metrics[d.key]) : null;
          return el("td", {}, [el("span", { class: "kr-num", text: fmt(h.metrics[d.key], d.digits) }),
            pct !== null ? el("span", { class: "kr-change kr-neutral", text: fmtPct(pct) }) : null]);
        }),
        [el("td", { text: prev ? fmtRel(h.curve_change_max) : "first run" })])));
    }
    table.appendChild(body);
    wrap.appendChild(el("div", { class: "kr-table-wrap" }, table));

    // metric histories
    if (hist.length > 1) {
      const grid = el("div", { class: "kr-plot-grid kr-plot-grid-small" });
      const xs = hist.map((_, i) => i);
      const xtickFormat = t => (Number.isInteger(t) && hist[t]) ? monthName(hist[t].month) : "";
      for (const d of defs) {
        grid.appendChild(el("div", { class: "kr-plot", id: "metric-" + d.key }, [
          el("div", { class: "kr-plot-title", text: d.label }),
          lineChart({ series: [{ x: xs, y: hist.map(h => h.metrics[d.key]), color: RUN_COLOR, markers: true }],
            ylabel: d.unit, xticks: xs, xtickFormat, width: 360, height: 220, aria: d.label + " history" }),
        ]));
      }
      wrap.appendChild(grid);
    }

    // agreement with the reference data, per plot, latest month
    const latest = months[months.length - 1];
    const rows = [];
    for (const p of latest.record.plots) {
      const c = latest.comparison.plots[p.id] || {};
      for (const [label, d] of Object.entries(c.vs_reference || {})) rows.push([p.title, label, d, c.vs_previous]);
      if (!Object.keys(c.vs_reference || {}).length && c.vs_previous !== null && c.vs_previous !== undefined) rows.push([p.title, "–", null, c.vs_previous]);
    }
    if (rows.length) {
      wrap.appendChild(el("h3", { text: "Curve differences, " + monthName(latest.record.month) }));
      const t = el("table", { class: "kr-table kr-table-compact" });
      t.appendChild(el("thead", {}, el("tr", {}, [el("th", { text: "Plot" }), el("th", { text: "Reference" }),
        el("th", { text: "vs reference (rel. L2)" }), el("th", { text: "vs previous month (rel. L2)" })])));
      t.appendChild(el("tbody", {}, rows.map(([title, label, d, dp]) => el("tr", {}, [
        el("td", {}, el("a", { href: "#plot-" + latest.record.plots.find(p => p.title === title).id, text: title })),
        el("td", { text: label }), el("td", { text: fmtRel(d) }), el("td", { text: fmtRel(dp) })]))));
      wrap.appendChild(el("div", { class: "kr-table-wrap" }, t));
      wrap.appendChild(el("p", { class: "kr-footnote", text:
        "Relative L2 difference: the root-mean-square difference between two curves over their common range, divided by the root-mean-square of the curve compared against. Reference curves are digitized, so differences from them include digitization error." }));
    }
    return wrap;
  }

  function performanceBlock(summary, suite) {
    const hist = summary.history;
    const wrap = el("div");
    const xs = hist.map((_, i) => i);
    const xtickFormat = t => (Number.isInteger(t) && hist[t]) ? monthName(hist[t].month) : "";
    const grid = el("div", { class: "kr-plot-grid kr-plot-grid-small" });
    grid.appendChild(el("div", { class: "kr-plot" }, [el("div", { class: "kr-plot-title", text: "Wall time per step" }),
      lineChart({ series: [{ x: xs, y: hist.map(h => h.s_per_step), color: RUN_COLOR, markers: true }],
        ylabel: "s / step", xticks: xs, xtickFormat, width: 360, height: 220, aria: "Wall time per step history" })]));
    grid.appendChild(el("div", { class: "kr-plot" }, [el("div", { class: "kr-plot-title", text: "Cost of the run" }),
      lineChart({ series: [{ x: xs, y: hist.map(h => h.core_hours), color: "#2471a3", markers: true }],
        ylabel: "core-hours", xticks: xs, xtickFormat, width: 360, height: 220, aria: "Core-hour history" })]));
    wrap.appendChild(grid);

    const t = el("table", { class: "kr-table kr-table-compact" });
    t.appendChild(el("thead", {}, el("tr", {}, ["Month", "Kynema-SGF", "Inputs", "Nodes", "Ranks", "Steps", "s / step", "Change", "Wall time (h)", "Core-hours"]
      .map(x => el("th", { text: x })))));
    const body = el("tbody");
    for (let i = hist.length - 1; i >= 0; i--) {
      const h = hist[i], prev = i > 0 ? hist[i - 1] : null;
      const pct = prev ? pctChange(h.s_per_step, prev.s_per_step) : null;
      body.appendChild(el("tr", {}, [
        el("td", { text: monthName(h.month) }), el("td", {}, el("code", { text: shortSha(h.sha) })),
        el("td", {}, inputsCommit(h.benchmarks_version, summary.case_dir)),
        el("td", { text: String(h.nodes ?? "–") + (prev && prev.nodes !== h.nodes ? " *" : "") }),
        el("td", { text: String(h.ranks ?? "–") }), el("td", { text: fmt(h.steps, 0) }),
        el("td", { text: fmt(h.s_per_step, 3) }),
        el("td", {}, el("span", { class: "kr-change " + changeClass(pct, suite.performance_change_flag_pct), text: fmtPct(pct) })),
        el("td", { text: fmt(h.wall_s / 3600, 2) }), el("td", { text: fmt(h.core_hours, 0) }),
      ]));
    }
    t.appendChild(body);
    wrap.appendChild(el("div", { class: "kr-table-wrap" }, t));
    wrap.appendChild(el("p", { class: "kr-footnote", text:
      "Wall time counts the time steps only (not start-up or the final output). A star marks a change in node count, which makes the time per step not directly comparable." }));
    return wrap;
  }

  function checksBlock(latest, summary) {
    const ch = latest.record.checks;
    const h = summary.history.find(x => x.month === latest.record.month) || {};
    const wrap = el("div");
    const stop = ch.stop || {};
    const nf = ch.nonfinite || {};
    const zi = ch.zero_iterations || {};
    const ts = timestepText(h.timestep);
    const items = [
      ["Completed", ch.completed ? "yes" : "no", !ch.completed],
      ["Reached stop", stop.reached === undefined || stop.reached === null ? "–"
        : (stop.reached ? "yes" : "no") + (stop.stop_time ? ` (t = ${fmt(stop.final_time)} of ${fmt(stop.stop_time)})`
          : stop.max_step ? ` (step ${stop.final_step} of ${stop.max_step})` : ""), stop.reached === false],
      ["NaN/Inf in log", nf.count === undefined ? "–" : nf.count ? `${nf.count} line${nf.count === 1 ? "" : "s"}` : "none", !!nf.count],
      ["All-zero solver iterations", zi.steps === undefined ? "–" : zi.steps
        ? `${zi.steps} steps from step ${zi.first_step} (NaN suspected)` : `none (${zi.threshold}+ steps in a row flag a NaN)`, !!zi.steps],
      ["Time step", ts ? `${ts[0]} (${ts[1]}${ts[2] ? ", " + ts[2] : ""})` : "–", false],
      [h.timestep && h.timestep.quantity === "cfl" ? "dt" : "CFL", h.timestep && h.timestep.quantity === "cfl"
        ? (ch.dt ? `${fmt(ch.dt.min)} – ${fmt(ch.dt.max)}` : "–")
        : (ch.cfl ? `${fmt(ch.cfl.min, 3)} – ${fmt(ch.cfl.max, 3)} (mean ${fmt(ch.cfl.mean, 3)})` : "–"), false],
    ];
    if (h.issues && h.issues.length)
      wrap.appendChild(el("div", { class: "kr-note-block kr-issues" }, [el("strong", { text: "Needs attention: " }),
        el("span", { text: h.issues.join("; ") + "." })]));
    if (nf.first) wrap.appendChild(el("p", { class: "kr-muted kr-small" }, [el("span", { text: "First NaN/Inf: " }), el("code", { text: nf.first })]));
    wrap.appendChild(el("div", { class: "kr-runinfo" }, items.map(([k, v, bad]) =>
      el("span", { class: bad ? "kr-worse" : "" }, [el("span", { class: "kr-muted", text: k + " " }), v]))));
    const t = el("table", { class: "kr-table kr-table-compact" });
    t.appendChild(el("thead", {}, el("tr", {}, ["Linear system", "Mean iterations", "Max iterations", "Iteration cap", "Steps at cap", "Max relative residual"]
      .map(x => el("th", { text: x })))));
    t.appendChild(el("tbody", {}, Object.entries(ch.solvers || {}).map(([name, s]) => el("tr", {}, [
      el("td", { text: name.replace(/_/g, " ") }), el("td", { text: fmt(s.iters_mean, 1) }), el("td", { text: String(s.iters_max) }),
      el("td", { text: s.iteration_cap !== undefined ? String(s.iteration_cap) : "–" }),
      el("td", { class: s.cap_hits ? "kr-worse" : "", text: s.fixed_iters ? "fixed iterations" : s.cap_hits !== undefined ? String(s.cap_hits) : "–" }),
      el("td", { text: fmt(s.relative_residual_max) }),
    ]))));
    wrap.appendChild(el("div", { class: "kr-table-wrap" }, t));
    wrap.appendChild(el("p", { class: "kr-footnote", text: "Checks for " + monthName(latest.record.month) + ". Logs: " + (ch.logs || []).join(", ") }));
    wrap.appendChild(inputsBlock(latest.record));
    return wrap;
  }

  // What the solver log says about the input, and how the regression input
  // differs from the full benchmark input it reduces.
  function inputsBlock(rec) {
    const wrap = el("div");
    wrap.appendChild(el("h3", { text: "Input file" }));
    const inp = rec.checks.inputs;
    if (!inp) {
      wrap.appendChild(el("p", { class: "kr-muted", text: "This record predates the input checks." }));
    } else {
      const rows = [
        ["Input errors", inp.errors], ["Deprecated options", inp.deprecated], ["Options not read by the code", inp.unused],
      ];
      wrap.appendChild(el("div", { class: "kr-runinfo" }, rows.map(([k, v]) =>
        el("span", { class: v.length ? "kr-worse" : "" }, [el("span", { class: "kr-muted", text: k + " " }), v.length ? String(v.length) : "none"]))));
      rows.filter(([, v]) => v.length).forEach(([k, v]) => {
        wrap.appendChild(el("p", { class: "kr-small", text: k + ":" }));
        wrap.appendChild(el("ul", { class: "kr-small" }, v.map(x => el("li", {}, el("code", { text: x })))));
      });
    }
    const d = rec.input_diff;
    const diffTable = (res, inputs, intro, otherLabel) => {
      const counts = Object.entries(res.counts || {}).map(([k, n]) => `${k.replace("_", " ")} ${n}`).join(", ") || "identical";
      wrap.appendChild(el("p", {}, [el("span", { text: intro + " (" }),
        el("code", { text: inputs.join(" + ") }), el("span", { text: `): ${counts}.` })]));
      if (!res.differences.length) return;
      const t = el("table", { class: "kr-table kr-table-compact" });
      t.appendChild(el("thead", {}, el("tr", {}, ["Kind", "Option", otherLabel, "Regression input", "Note"].map(x => el("th", { text: x })))));
      t.appendChild(el("tbody", {}, res.differences.map(x => el("tr", {}, [
        el("td", { class: x.category === "unexpected" ? "kr-worse" : "", text: x.category.replace("_", " ") }),
        el("td", {}, el("code", { text: x.key })),
        el("td", { text: x.full === null ? "–" : x.full }), el("td", { text: x.regression === null ? "–" : x.regression }),
        el("td", { class: "kr-muted kr-small kr-note-cell", text: x.note || "" }),
      ]))));
      wrap.appendChild(el("div", { class: "kr-table-wrap" }, t));
    };
    if (d) {
      diffTable(d, d.full_inputs, "Compared with the full benchmark input", "Full input");
      (d.related || []).forEach(r => diffTable(r, r.inputs,
        "Related input, covered by this run except where it differs", "Related input"));
      wrap.appendChild(el("p", { class: "kr-footnote", text: "Mesh, time, output, post-processing and path differences are expected and not listed; differences of related inputs do not mark the run as needing attention. " +
        "Unexpected differences should be documented in the case's input_differences in suite.json." +
        (d.source_checked ? "" : " Options the code does not read were not looked up for this record.") }));
    }
    return wrap;
  }

  document.addEventListener("DOMContentLoaded", function () {
    const dash = document.getElementById("kr-dashboard");
    if (dash) renderDashboard(dash);
    const page = document.getElementById("kr-case");
    if (page) renderCase(page);
  });
})();
