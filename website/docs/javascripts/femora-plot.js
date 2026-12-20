// Shared SVG plots for small, reduced documentation datasets.
const datasets = new Map();

function load(path) {
  const url = new URL(path, document.baseURI);
  if (url.origin !== location.origin) throw Error("Plot data must be local");
  if (!datasets.has(url.href)) {
    datasets.set(url.href, fetch(url).then(response => {
      if (!response.ok) throw Error(response.statusText);
      return response.json();
    }));
  }
  return datasets.get(url.href);
}

// Series switched off from a legend, by dataset: every plot of that dataset on
// the page hides them, and their colors and the axes stay as they were.
const hidden = new Map();

function datasetKey(host) {
  return new URL(host.getAttribute("src"), document.baseURI).href;
}

function toggleSeries(host, label) {
  const key = datasetKey(host);
  const labels = hidden.get(key) ?? new Set();
  if (!labels.delete(label)) labels.add(label);
  hidden.set(key, labels);
  for (const plot of document.querySelectorAll("femora-plot")) {
    if (plot.getAttribute("src") && datasetKey(plot) === key) plot.redraw?.();
  }
  // Redrawing replaces the legend, so return the focus to the same key.
  [...host.querySelectorAll(".plot-legend button")].find(button => button.textContent === label)?.focus();
}

function svg(parent, tag, attributes, text = "") {
  const element = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [key, value] of Object.entries(attributes)) element.setAttribute(key, value);
  element.textContent = text;
  parent.append(element);
  return element;
}

function scale(values, start, end, ticks, pad = 0) {
  const min = Math.min(...values), max = Math.max(...values);
  if (ticks && (ticks.length < 2 || ticks[0] > min || ticks[ticks.length - 1] < max ||
      ticks.some((v, i) => !Number.isFinite(v) || (i && v <= ticks[i - 1])))) {
    throw Error("Ticks must increase and cover the data range");
  }
  // Bars extend the axis by `pad` beyond the outermost ticks.
  const low = (ticks ? ticks[0] : min > 0 && min < (max - min) * .05 ? 0 : min) - pad;
  const high = (ticks ? ticks[ticks.length - 1] : max) + pad;
  const span = high - low || 1;
  const project = value => start + (value - low) / span * (end - start);
  // Keep explicit ticks and include a nearby zero. Choose short, evenly
  // spaced labels for automatic axes without rounding the inspected values.
  if (!ticks) {
    const target = span / 4;
    const unit = 10 ** Math.floor(Math.log10(target));
    const step = [1, 2, 2.5, 5, 10].map(n => unit * n)
      .reduce((a, b) => Math.abs(span / a - 5) < Math.abs(span / b - 5) ? a : b);
    const first = Math.ceil(low / step - 1e-10);
    const last = Math.floor((low + span) / step + 1e-10);
    ticks = Array.from({length: last - first + 1}, (_, i) => (first + i) * step);
  }
  return {project, ticks};
}

function numberFormatter(decimals) {
  if (decimals === null) {
    return value => String(Number(value.toPrecision(6))).replace("-", "−");
  }
  if (!/^([0-9]|1[0-5])$/.test(decimals)) {
    throw Error("decimals must be an integer from 0 to 15");
  }
  const digits = Number(decimals);
  return value => String(Number(value.toFixed(digits))).replace("-", "−");
}

function draw(host, plot, width = 500, height = 306) {
  const format = numberFormatter(host.getAttribute("decimals"));
  const points = plot.series.flatMap(series => series.points);
  if (!points.length || !points.every(p => p.length === 2 && p.every(Number.isFinite))) {
    throw Error("Expected finite coordinate pairs");
  }
  const preview = host.hasAttribute("preview");
  const fixedHeight = host.hasAttribute("height");
  const top = 20, bottom = height - (fixedHeight ? 48 : 62);
  // Bars stand on zero and sit side by side at each x value. Their group
  // fills 70% of the closest spacing, half of which pads each axis end.
  const bars = plot.series.filter(series => series.kind === "bar");
  const positions = [...new Set(bars.flatMap(series => series.points.map(p => p[0])))]
    .sort((a, b) => a - b);
  const spacing = positions.length > 1
    ? Math.min(...positions.slice(1).map((v, i) => v - positions[i])) : 1;
  const barWidth = bars.length ? .7 * spacing / bars.length : 0;
  const y = scale(points.map(p => p[1]).concat(bars.length ? [0] : []), bottom, top, plot.yTicks);
  const tickWidth = ticks => Math.max(...ticks.map(v => format(v).length)) * (fixedHeight ? 9 : 10);
  const left = Math.max(58, 37 + tickWidth(y.ticks));
  const horizontal = scale(points.map(p => p[0]), 0, 1, plot.xTicks, bars.length ? spacing / 2 : 0);
  const right = width - Math.max(18, tickWidth(horizontal.ticks) / 2 + 4);
  const x = {ticks: horizontal.ticks, project: v => left + horizontal.project(v) * (right - left)};
  const fragment = document.createDocumentFragment();
  const legend = document.createElement("div");
  legend.className = "plot-legend";
  // legend="none" leaves the legend to a shared one; legend="only" draws that one.
  const legendMode = host.getAttribute("legend");
  if (!preview && legendMode !== "none" &&
      (legendMode === "only" || !fixedHeight || plot.series.length > 1)) fragment.append(legend);
  const chart = svg(fragment, "svg", {
    viewBox: `0 0 ${width} ${height}`, role: "img", "aria-label": plot.y + " versus " + plot.x
  });
  const grid = svg(chart, "g", {stroke: "currentColor"});
  for (const v of x.ticks) {
    const px = x.project(v);
    // Bar charts keep horizontal grid lines only.
    if (!bars.length) svg(grid, "path", {"stroke-opacity": v === 0 ? .45 : .16, d: `M${px} ${top}V${bottom}`});
    svg(chart, "text", {x: px, y: bottom + 22}, format(v));
  }
  for (const v of y.ticks) {
    const py = y.project(v);
    svg(grid, "path", {"stroke-opacity": v === 0 ? .45 : .16, d: `M${left} ${py}H${right}`});
    svg(chart, "text", {x: left - 9, y: py + 5, "text-anchor": "end"}, format(v));
  }
  svg(chart, "text", {x: (left + right) / 2, y: height - 11}, plot.x);
  const titleSize = Math.min(fixedHeight ? 13 : 15, (height - 10) / (.55 * plot.y.length));
  svg(chart, "text", {transform: `translate(16 ${(top + bottom) / 2}) rotate(-90)`,
    "font-size": titleSize}, plot.y);

  const samples = [];
  let barIndex = 0;
  // With several series each legend key is a button that shows or hides its series.
  const switchable = plot.series.length > 1;
  const off = hidden.get(datasetKey(host)) ?? new Set();
  plot.series.forEach(({label, kind, points, breaks = []}, i) => {
    const color = `var(--plot-${i % 4})`;
    const key = document.createElement(switchable ? "button" : "span");
    key.style.setProperty("--series", color);
    key.className = kind === "line" && i === 1 ? "dashed" : kind;
    key.textContent = label;
    if (switchable) {
      key.type = "button";
      key.setAttribute("aria-pressed", String(!off.has(label)));
      key.addEventListener("click", () => toggleSeries(host, label));
    }
    legend.append(key);
    const offset = kind === "bar" ? (barIndex++ - (bars.length - 1) / 2) * barWidth : 0;
    if (off.has(label)) return;
    const coords = points.map(([a, b]) => {
      const px = x.project(a + offset), py = y.project(b);
      samples.push({label, px, py, a, b});
      return [px, py];
    });
    if (kind === "line") {
      // A new branch can start at the same elevation with a different datum.
      let start = 0;
      for (const end of [...breaks, coords.length]) {
        const line = svg(chart, "polyline", {
          points: coords.slice(start, end).join(" "), stroke: color, "stroke-width": 2.5, fill: "none"
        });
        if (key.className === "dashed") line.setAttribute("stroke-dasharray", "6 4");
        start = end;
      }
    } else if (kind === "scatter") {
      for (const [cx, cy] of coords) {
        svg(chart, "circle", {cx, cy, r: 5, fill: color, stroke: "var(--md-default-bg-color)"});
      }
    } else if (kind === "bar") {
      // A background-colored outline leaves a gap between adjacent bars.
      const base = y.project(0), half = (x.project(barWidth) - x.project(0)) / 2;
      for (const [px, py] of coords) {
        svg(chart, "rect", {x: px - half, y: Math.min(py, base), width: 2 * half,
          height: Math.abs(base - py), fill: color, stroke: "var(--md-default-bg-color)", "stroke-width": 2});
      }
    } else throw Error("Unknown series type");
  });
  // A dashed reference value, such as a ratio of 1, is drawn over the data.
  if (Number.isFinite(plot.yReference)) {
    svg(chart, "path", {stroke: "currentColor", "stroke-opacity": .7, "stroke-dasharray": "6 4",
      d: `M${left} ${y.project(plot.yReference)}H${right}`});
  }
  // Vertical references, such as a section's yield moment, take one value or a list.
  for (const value of [plot.xReference].flat().filter(Number.isFinite)) {
    svg(chart, "path", {stroke: "currentColor", "stroke-opacity": .7, "stroke-dasharray": "6 4",
      d: `M${x.project(value)} ${top}V${bottom}`});
  }
  if (legendMode === "only") return host.replaceChildren(legend);
  if (!preview) inspect(chart, fragment, samples, plot, format);
  host.replaceChildren(fragment);
}

function inspect(chart, fragment, samples, plot, format) {
  const marker = svg(chart, "circle", {visibility: "hidden", r: 8, fill: "none", stroke: "currentColor"});
  const output = document.createElement("output");
  fragment.append(output);
  let index = -1;
  const reading = (axis, value) => {
    const [, label, unit] = /^(.*) \(([^()]+)\)$/.exec(axis) || [null, axis, ""];
    return [label, format(value), unit].join(" ").trim();
  };
  function show(i) {
    index = i;
    const p = samples[i];
    marker.setAttribute("visibility", p ? "visible" : "hidden");
    if (p) {
      marker.setAttribute("cx", p.px);
      marker.setAttribute("cy", p.py);
    }
    output.value = p ? `${p.label} · ${reading(plot.x, p.a)} · ${reading(plot.y, p.b)}` : "";
  }
  chart.setAttribute("tabindex", "0");
  chart.setAttribute("aria-description", "Use left and right arrows to inspect each series in turn.");
  chart.addEventListener("pointermove", event => {
    const point = new DOMPoint(event.clientX, event.clientY).matrixTransform(chart.getScreenCTM().inverse());
    let distance = Infinity, best = -1;
    samples.forEach(({px, py}, i) => {
      const d = (point.x - px) ** 2 + (point.y - py) ** 2;
      if (d <= distance) { distance = d; best = i; }
    });
    if (best !== index) show(best);
  });
  chart.addEventListener("focus", () => show(0));
  chart.addEventListener("keydown", event => {
    if (!["ArrowLeft", "ArrowRight"].includes(event.key) || !samples.length) return;
    event.preventDefault();
    const count = samples.length;
    show((index + (event.key === "ArrowRight" ? 1 : -1) + count) % count);
  });
  chart.addEventListener("pointerleave", () => { if (document.activeElement !== chart) show(-1); });
  chart.addEventListener("blur", () => show(-1));
}

customElements.define("femora-plot", class extends HTMLElement {
  connectedCallback() {
    const panel = this.closest("details:not([open])");
    if (!panel) return this.renderPlot();
    const reveal = () => {
      if (!panel.open) return;
      panel.removeEventListener("toggle", reveal);
      this.renderPlot();
    };
    panel.addEventListener("toggle", reveal);
  }

  disconnectedCallback() {
    this.observer?.disconnect();
  }

  async renderPlot() {
    try {
      const data = await load(this.getAttribute("src"));
      const source = data[this.getAttribute("name")];
      const labels = this.getAttribute("series")?.split(",").map(label => label.trim());
      const plot = labels
        ? {...source, series: source.series.filter(item => labels.includes(item.label))}
        : source;
      if (!this.hasAttribute("height")) {
        this.redraw = () => draw(this, plot);
        return this.redraw();
      }

      // Recompute coordinates when a hidden tab opens or the column resizes.
      const height = Math.max(180, Number(this.getAttribute("height")) || 180);
      let previousWidth = 0;
      this.redraw = () => {
        if (previousWidth) draw(this, plot, Math.max(previousWidth, 320), height);
      };
      this.observer = new ResizeObserver(([entry]) => {
        const width = Math.round(entry.contentRect.width);
        if (width && width !== previousWidth) {
          previousWidth = width;
          this.redraw();
        }
      });
      this.observer.observe(this);
    } catch (error) {
      // Keep the author's text alternative visible when a plot cannot load.
      console.error("Cannot display Femora plot", error);
    }
  }
});
