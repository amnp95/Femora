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

function svg(parent, tag, attributes, text = "") {
  const element = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [key, value] of Object.entries(attributes)) element.setAttribute(key, value);
  element.textContent = text;
  parent.append(element);
  return element;
}

function scale(values, start, end, ticks) {
  const min = Math.min(...values), max = Math.max(...values);
  if (ticks && (ticks.length < 2 || ticks[0] > min || ticks[ticks.length - 1] < max ||
      ticks.some((v, i) => !Number.isFinite(v) || (i && v <= ticks[i - 1])))) {
    throw Error("Ticks must increase and cover the data range");
  }
  const low = ticks ? ticks[0] : min;
  const high = ticks ? ticks[ticks.length - 1] : max;
  const span = high - low || 1;
  const project = value => start + (value - low) / span * (end - start);
  ticks = ticks || Array.from({length: 5}, (_, i) => low + span * i / 4);
  return {project, ticks};
}

const format = value => String(Number(value.toPrecision(6))).replace("-", "−");

function draw(host, plot) {
  const points = plot.series.flatMap(series => series.points);
  if (!points.length || !points.every(p => p.length === 2 && p.every(Number.isFinite))) {
    throw Error("Expected finite coordinate pairs");
  }
  const preview = host.hasAttribute("preview");
  const x = scale(points.map(p => p[0]), 65, 475, plot.xTicks);
  const y = scale(points.map(p => p[1]), 244, 20, plot.yTicks);
  const fragment = document.createDocumentFragment();
  const legend = document.createElement("div");
  legend.className = "plot-legend";
  if (!preview) fragment.append(legend);
  const chart = svg(fragment, "svg", {
    viewBox: "0 0 500 306", role: "img", "aria-label": plot.y + " versus " + plot.x
  });
  const grid = svg(chart, "g", {stroke: "currentColor"});
  for (const v of x.ticks) {
    const px = x.project(v);
    svg(grid, "path", {"stroke-opacity": v === 0 ? .45 : .16, d: `M${px} 20V244`});
    svg(chart, "text", {x: px, y: 266}, format(v));
  }
  for (const v of y.ticks) {
    const py = y.project(v);
    svg(grid, "path", {"stroke-opacity": v === 0 ? .45 : .16, d: `M65 ${py}H475`});
    svg(chart, "text", {x: 56, y: py + 5, "text-anchor": "end"}, format(v));
  }
  svg(chart, "text", {x: 270, y: 295}, plot.x);
  svg(chart, "text", {transform: "translate(16 132) rotate(-90)"}, plot.y);

  const samples = [];
  plot.series.forEach(({label, kind, points}, i) => {
    const color = `var(--plot-${i % 4})`;
    const key = document.createElement("span");
    key.style.setProperty("--series", color);
    key.className = kind === "line" && i === 1 ? "dashed" : kind;
    key.textContent = label;
    legend.append(key);
    const coords = points.map(([a, b]) => {
      const px = x.project(a), py = y.project(b);
      samples.push({label, px, py, a, b});
      return [px, py];
    });
    if (kind === "line") {
      const line = svg(chart, "polyline", {points: coords.join(" "), stroke: color, "stroke-width": 2.5, fill: "none"});
      if (key.className === "dashed") line.setAttribute("stroke-dasharray", "6 4");
    } else if (kind === "scatter") {
      for (const [cx, cy] of coords) {
        svg(chart, "circle", {cx, cy, r: 5, fill: color, stroke: "var(--md-default-bg-color)"});
      }
    } else throw Error("Unknown series type");
  });
  if (!preview) inspect(chart, fragment, samples, plot);
  host.replaceChildren(fragment);
}

function inspect(chart, fragment, samples, plot) {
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
    if (!["ArrowLeft", "ArrowRight"].includes(event.key)) return;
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

  async renderPlot() {
    try {
      const data = await load(this.getAttribute("src"));
      draw(this, data[this.getAttribute("name")]);
    } catch (error) {
      // Keep the author's text alternative visible when a plot cannot load.
      console.error("Cannot display Femora plot", error);
    }
  }
});
