// Zeitraffer: an animated bubble chart (modules/timelapse.py sends the data, ui/bubbles.py builds it).
// Bubbles glide between the years; values between two reported years are interpolated, never extrapolated.
(function () {
  const SVG = "http://www.w3.org/2000/svg";
  const WIDTH = 1000, HEIGHT = 600;
  const PLOT = { left: 80, right: 970, top: 20, bottom: 540 };
  const MS_PER_YEAR = 700;
  const MIN_RADIUS = 4, MAX_RADIUS = 38, PLAIN_RADIUS = 9;
  const charts = {}; // per container: kept across redraws (year, selection, hidden continents)

  function el(name, attrs, parent) {
    const node = document.createElementNS(SVG, name);
    Object.entries(attrs || {}).forEach(function ([k, v]) { node.setAttribute(k, v); });
    if (parent) {
      parent.appendChild(node);
    }
    return node;
  }

  function html(tag, cls, parent, text) {
    const node = document.createElement(tag);
    if (cls) {
      node.className = cls;
    }
    if (text !== undefined) {
      node.textContent = text;
    }
    if (parent) {
      parent.appendChild(node);
    }
    return node;
  }

  function known(series, i) {
    return i >= 0 && i < series.length && series[i] !== null && series[i] !== undefined;
  }

  // value of a yearly series at a fractional position, between the nearest reported years only
  function at(series, t) {
    if (!series) {
      return null;
    }
    let before = Math.floor(t + 1e-6), after = Math.ceil(t - 1e-6);
    while (before >= 0 && !known(series, before)) {
      before--;
    }
    while (after < series.length && !known(series, after)) {
      after++;
    }
    if (before < 0 || after >= series.length) {
      return null;
    }
    if (before === after) {
      return series[before];
    }
    return series[before] + (series[after] - series[before]) * (t - before) / (after - before);
  }

  function niceStep(span, count) {
    const raw = span / count;
    const power = Math.pow(10, Math.floor(Math.log10(raw)));
    const m = raw / power;
    return (m < 1.5 ? 1 : m < 3.5 ? 2 : m < 7.5 ? 5 : 10) * power;
  }

  function scale(values, from, to, log) {
    let usable = values.filter(function (v) { return v !== null && (!log || v > 0); });
    if (!usable.length) {
      usable = [log ? 1 : 0, log ? 10 : 1];
    }
    let min = Math.min.apply(null, usable), max = Math.max.apply(null, usable);
    if (min === max) {
      min = log ? min / 2 : min - 1;
      max = log ? max * 2 : max + 1;
    }
    let ticks = [];
    if (log) {
      min /= 1.15;
      max *= 1.15;
      for (let k = Math.floor(Math.log10(min)); k <= Math.ceil(Math.log10(max)); k++) {
        [1, 2, 5].forEach(function (m) {
          const v = m * Math.pow(10, k);
          if (v >= min && v <= max) {
            ticks.push(v);
          }
        });
      }
      if (ticks.length > 10) {
        ticks = ticks.filter(function (v) { return Math.abs(Math.log10(v) % 1) < 1e-9; });
      }
      const a = Math.log10(min), b = Math.log10(max);
      return { f: function (v) { return from + (Math.log10(v) - a) / (b - a) * (to - from); }, ticks: ticks, log: true };
    }
    const pad = (max - min) * 0.05;
    min -= pad;
    max += pad;
    const step = niceStep(max - min, 6);
    for (let v = Math.ceil(min / step) * step; v <= max + 1e-9; v += step) {
      ticks.push(Math.abs(v) < step * 1e-9 ? 0 : v);
    }
    return { f: function (v) { return from + (v - min) / (max - min) * (to - from); }, ticks: ticks, step: step, log: false };
  }

  function formatter(lang, decimals) {
    return new Intl.NumberFormat(lang === "de" ? "de-DE" : "en-GB", { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
  }

  function tickFormat(lang, s) {
    const decimals = s.log ? 2 : Math.max(0, -Math.floor(Math.log10(s.step)));
    const f = new Intl.NumberFormat(lang === "de" ? "de-DE" : "en-GB", { maximumFractionDigits: decimals });
    return function (v) { return f.format(v); };
  }

  function axisTitle(axis) {
    return axis ? axis.name + (axis.unit ? " (" + axis.unit + ")" : "") : "";
  }

  function build(container, chart) {
    container.innerHTML = "";
    const bar = html("div", "tl-toolbar", container);
    chart.play = html("button", "btn btn-sm btn-primary tl-play", bar);
    chart.play.type = "button";
    chart.slider = html("input", "form-range tl-slider", bar);
    chart.slider.type = "range";
    chart.slider.step = "0.05";
    chart.yearLabel = html("span", "tl-year-label", bar);
    chart.search = html("input", "form-control form-control-sm tl-search", bar);
    chart.list = html("datalist", "", bar);
    chart.list.id = container.id + "-names";
    chart.search.setAttribute("list", chart.list.id);
    chart.clear = html("button", "btn btn-sm btn-outline-secondary tl-clear", bar);
    chart.clear.type = "button";

    const area = html("div", "tl-chart", container);
    chart.svg = el("svg", { viewBox: "0 0 " + WIDTH + " " + HEIGHT, class: "tl-svg" }, area);
    chart.tip = html("div", "tl-tip", area);
    chart.legend = html("div", "tl-legend", container);

    chart.play.addEventListener("click", function () {
      if (chart.playing) {
        chart.playing = false;
      } else {
        if (chart.t >= chart.data.years.length - 1) {
          chart.t = 0;
        }
        chart.playing = true;
        chart.last = null;
        requestAnimationFrame(function (now) { step(chart, now); });
      }
      update(chart);
    });
    chart.slider.addEventListener("input", function () {
      chart.playing = false;
      chart.t = parseFloat(chart.slider.value);
      update(chart);
    });
    chart.search.addEventListener("change", function () {
      const name = chart.search.value.trim().toLowerCase();
      const found = chart.data.bubbles.find(function (b) { return b.name.toLowerCase() === name || b.iso3.toLowerCase() === name; });
      if (found) {
        chart.selected.add(found.id);
        selectionChanged(chart);
      }
      chart.search.value = "";
    });
    chart.clear.addEventListener("click", function () {
      chart.selected.clear();
      selectionChanged(chart);
    });
  }

  function step(chart, now) {
    if (!chart.playing) {
      return;
    }
    if (chart.last !== null) {
      chart.t = Math.min(chart.t + (now - chart.last) / MS_PER_YEAR, chart.data.years.length - 1);
    }
    chart.last = now;
    if (chart.t >= chart.data.years.length - 1) {
      chart.playing = false;
    }
    update(chart);
    if (chart.playing) {
      requestAnimationFrame(function (next) { step(chart, next); });
    }
  }

  function selectionChanged(chart) {
    Shiny.setInputValue(chart.input, Array.from(chart.selected));
    drawFrame(chart);
  }

  function setup(chart) {
    const data = chart.data, o = chart.options, svg = chart.svg;
    svg.innerHTML = "";
    const all = function (key) {
      return [].concat.apply([], data.bubbles.map(function (b) { return b[key] || []; }));
    };
    chart.x = scale(all("x"), PLOT.left, PLOT.right, o.logX);
    chart.y = scale(all("y"), PLOT.bottom, PLOT.top, o.logY);
    const sizes = all("size").filter(function (v) { return v !== null && v > 0; });
    chart.maxSize = sizes.length ? Math.max.apply(null, sizes) : null;

    chart.bigYear = el("text", { x: (PLOT.left + PLOT.right) / 2, y: (PLOT.top + PLOT.bottom) / 2 + 60, class: "tl-big-year", "text-anchor": "middle" }, svg);

    const grid = el("g", { class: "tl-grid" }, svg);
    const fx = tickFormat(o.lang, chart.x), fy = tickFormat(o.lang, chart.y);
    chart.x.ticks.forEach(function (v) {
      const x = chart.x.f(v);
      el("line", { x1: x, x2: x, y1: PLOT.top, y2: PLOT.bottom }, grid);
      el("text", { x: x, y: PLOT.bottom + 18, "text-anchor": "middle", class: "tl-tick" }, grid).textContent = fx(v);
    });
    chart.y.ticks.forEach(function (v) {
      const y = chart.y.f(v);
      el("line", { x1: PLOT.left, x2: PLOT.right, y1: y, y2: y }, grid);
      el("text", { x: PLOT.left - 8, y: y + 4, "text-anchor": "end", class: "tl-tick" }, grid).textContent = fy(v);
    });
    el("rect", { x: PLOT.left, y: PLOT.top, width: PLOT.right - PLOT.left, height: PLOT.bottom - PLOT.top, class: "tl-frame" }, svg);
    el("text", { x: (PLOT.left + PLOT.right) / 2, y: HEIGHT - 12, "text-anchor": "middle", class: "tl-axis-title" }, svg).textContent =
      axisTitle(data.axes.x) + (o.logX ? " · " + o.texts.log : "");
    el("text", { x: 18, y: (PLOT.top + PLOT.bottom) / 2, "text-anchor": "middle", class: "tl-axis-title", transform: "rotate(-90 18 " + (PLOT.top + PLOT.bottom) / 2 + ")" }, svg).textContent =
      axisTitle(data.axes.y) + (o.logY ? " · " + o.texts.log : "");

    chart.trails = el("g", { class: "tl-trails" }, svg);
    const layer = el("g", { class: "tl-bubbles" }, svg);
    chart.labels = el("g", { class: "tl-labels" }, svg);
    // the biggest bubbles behind, so small ones stay clickable
    const order = data.bubbles.slice().sort(function (a, b) {
      return Math.max.apply(null, (b.size || [0]).map(Number)) - Math.max.apply(null, (a.size || [0]).map(Number));
    });
    chart.circles = order.map(function (b) {
      const c = el("circle", { class: "tl-bubble", r: PLAIN_RADIUS }, layer);
      const continent = data.continents[b.continent];
      c.style.fill = continent ? continent.colour : "var(--cd-gray)";
      c.addEventListener("mouseenter", function (event) { chart.hover = b; drawFrame(chart); placeTip(chart, event); });
      c.addEventListener("mousemove", function (event) { placeTip(chart, event); });
      c.addEventListener("mouseleave", function () { chart.hover = null; drawFrame(chart); });
      c.addEventListener("click", function () {
        if (chart.selected.has(b.id)) {
          chart.selected.delete(b.id);
        } else {
          chart.selected.add(b.id);
        }
        selectionChanged(chart);
      });
      return { bubble: b, node: c };
    });

    chart.list.innerHTML = "";
    data.bubbles.slice().sort(function (a, b) { return a.name.localeCompare(b.name); }).forEach(function (b) {
      html("option", "", chart.list).value = b.name;
    });

    chart.legend.innerHTML = "";
    data.continents.forEach(function (continent, i) {
      if (!data.bubbles.some(function (b) { return b.continent === i; })) {
        return;
      }
      const item = html("button", "tl-legend-item", chart.legend);
      item.type = "button";
      const dot = html("span", "tl-dot", item);
      dot.style.background = continent.colour;
      html("span", "", item, continent.name);
      item.classList.toggle("off", chart.hidden.has(continent.name));
      item.addEventListener("click", function () {
        if (chart.hidden.has(continent.name)) {
          chart.hidden.delete(continent.name);
        } else {
          chart.hidden.add(continent.name);
        }
        item.classList.toggle("off", chart.hidden.has(continent.name));
        drawFrame(chart);
      });
    });
    if (o.sizeName) {
      html("span", "tl-size-note", chart.legend, o.texts.size + ": " + o.sizeName);
    }

    chart.slider.min = 0;
    chart.slider.max = Math.max(data.years.length - 1, 0);
    chart.play.title = o.texts.play;
    chart.search.placeholder = o.texts.search;
    chart.clear.textContent = o.texts.clear;
  }

  function radius(chart, b, t) {
    if (!chart.maxSize) {
      return PLAIN_RADIUS;
    }
    const s = at(b.size, t);
    return s === null || s <= 0 ? MIN_RADIUS : MIN_RADIUS + (MAX_RADIUS - MIN_RADIUS) * Math.sqrt(s / chart.maxSize);
  }

  function position(chart, b, t) {
    const x = at(b.x, t), y = at(b.y, t);
    if (x === null || y === null || (chart.options.logX && x <= 0) || (chart.options.logY && y <= 0)) {
      return null;
    }
    return { x: chart.x.f(x), y: chart.y.f(y), vx: x, vy: y };
  }

  function drawFrame(chart) {
    const t = chart.t, data = chart.data, o = chart.options;
    const year = data.years[Math.floor(t + 1e-6)];
    chart.bigYear.textContent = year === undefined ? "" : year;
    chart.trails.innerHTML = "";
    chart.labels.innerHTML = "";
    const focus = o.focus ? new Set(o.focus) : null;
    chart.svg.classList.toggle("tl-hovering", chart.hover !== null);
    chart.svg.classList.toggle("tl-has-selection", chart.selected.size > 0);

    chart.circles.forEach(function (item) {
      const b = item.bubble, c = item.node;
      const continent = data.continents[b.continent];
      const p = position(chart, b, t);
      const hidden = p === null || (continent && chart.hidden.has(continent.name));
      c.style.display = hidden ? "none" : "";
      if (hidden) {
        return;
      }
      c.setAttribute("cx", p.x);
      c.setAttribute("cy", p.y);
      c.setAttribute("r", radius(chart, b, t));
      c.classList.toggle("selected", chart.selected.has(b.id));
      c.classList.toggle("hover", chart.hover === b);
      c.classList.toggle("outside", focus !== null && !focus.has(b.id));

      if (chart.selected.has(b.id) || chart.hover === b) {
        // the way through the years so far
        const points = [];
        for (let i = 0; i <= Math.floor(t); i++) {
          const q = position(chart, b, i);
          if (q) {
            points.push(q);
            el("circle", { cx: q.x, cy: q.y, r: 2.5, class: "tl-trail-dot" }, chart.trails);
          }
        }
        points.push(p);
        if (points.length > 1) {
          el("polyline", { points: points.map(function (q) { return q.x + "," + q.y; }).join(" "), class: "tl-trail" }, chart.trails);
        }
        const r = radius(chart, b, t);
        el("text", { x: p.x + r + 4, y: p.y + 4, class: "tl-label" }, chart.labels).textContent = b.name;
      }
    });
    if (chart.hover) {
      fillTip(chart, chart.hover, year);
    } else {
      chart.tip.style.display = "none";
    }
  }

  function fillTip(chart, b, year) {
    const o = chart.options, axes = chart.data.axes;
    const rows = [["x", b.x], ["y", b.y], ["size", b.size]].filter(function (r) { return axes[r[0]]; });
    chart.tip.innerHTML = "";
    html("div", "tl-tip-title", chart.tip, b.name + " · " + year);
    rows.forEach(function ([key, series]) {
      const v = at(series, chart.t);
      const line = html("div", "", chart.tip);
      html("span", "tl-tip-name", line, axes[key].name + ": ");
      html("b", "", line, v === null ? "–" : formatter(o.lang, axes[key].decimals).format(v) + (axes[key].unit ? " " + axes[key].unit : ""));
    });
    if (Math.abs(chart.t - Math.round(chart.t)) > 0.02) {
      html("div", "tl-tip-note", chart.tip, o.texts.between);
    }
    chart.tip.style.display = "block";
  }

  function placeTip(chart, event) {
    const box = chart.tip.parentElement.getBoundingClientRect();
    let x = event.clientX - box.left + 14, y = event.clientY - box.top + 14;
    if (x + chart.tip.offsetWidth > box.width) {
      x -= chart.tip.offsetWidth + 28;
    }
    if (y + chart.tip.offsetHeight > box.height) {
      y -= chart.tip.offsetHeight + 28;
    }
    chart.tip.style.left = x + "px";
    chart.tip.style.top = y + "px";
  }

  function update(chart) {
    chart.slider.value = chart.t;
    const year = chart.data.years[Math.floor(chart.t + 1e-6)];
    chart.yearLabel.textContent = year === undefined ? "" : year;
    chart.play.textContent = chart.playing ? "❚❚ " + chart.options.texts.pause : "▶ " + chart.options.texts.play;
    drawFrame(chart);
  }

  function wellCovered(data) {
    const counts = data.years.map(function (_, i) {
      return data.bubbles.filter(function (b) { return known(b.x, i) && known(b.y, i); }).length;
    });
    const most = Math.max.apply(null, counts.concat([0]));
    for (let i = counts.length - 1; i >= 0; i--) {
      if (counts[i] >= most * 0.9) {
        return i;
      }
    }
    return Math.max(data.years.length - 1, 0);
  }

  function draw(containerId, data, options) {
    const container = document.getElementById(containerId);
    if (!container) {
      return;
    }
    let chart = charts[containerId];
    if (!chart || chart.container !== container) {
      chart = { container: container, t: null, selected: new Set(), hidden: new Set(), playing: false, hover: null };
      charts[containerId] = chart;
      build(container, chart);
    }
    const previousYear = chart.data && chart.t !== null ? chart.data.years[Math.round(chart.t)] : null;
    chart.data = data;
    chart.options = options;
    chart.input = options.input;
    chart.hover = null;
    // stay in the same year when the indicators change; start with the latest year nearly every country reported
    const kept = previousYear !== null ? data.years.indexOf(previousYear) : -1;
    chart.t = kept >= 0 ? kept : wellCovered(data);
    const ids = new Set(data.bubbles.map(function (b) { return b.id; }));
    chart.selected = new Set(Array.from(chart.selected).filter(function (id) { return ids.has(id); }));
    (options.select || []).forEach(function (id) { if (ids.has(id)) { chart.selected.add(id); } });
    Shiny.setInputValue(chart.input, Array.from(chart.selected));
    setup(chart);
    update(chart);
  }

  window.IntstatBubbles = { draw: draw };
})();
