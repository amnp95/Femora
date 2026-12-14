// The snapshot stores active brick averages, ordered by elevation and then x.
function color(value) {
  if (value < -0.0001) return "#d59a69";
  const t = Math.min(2, Math.max(0, value / 4.5));
  const a = t < 1 ? [220, 233, 233] : [73, 147, 154];
  const b = t < 1 ? [73, 147, 154] : [26, 70, 93];
  return "rgb(" + a.map((v, i) => Math.round(v + (b[i] - v) * (t < 1 ? t : t - 1))).join() + ")";
}

function draw(canvas, rows, frame) {
  const ctx = canvas.getContext("2d");
  const size = 20;
  canvas.width = Math.max(...rows) * size;
  canvas.height = rows.length * size;
  let index = 0;
  for (const [i, count] of rows.entries()) {
    if (index === frame.values.length) break;
    const left = (canvas.width - count * size) / 2;
    for (let j = 0; j < count; j++) {
      ctx.fillStyle = color(frame.values[index++]);
      ctx.fillRect(left + j * size, canvas.height - (i + 1) * size, size - 1, size - 1);
    }
  }
}

customElements.define("embankment-view", class extends HTMLElement {
  async connectedCallback() {
    if (this.shadowRoot) return;
    const root = this.attachShadow({mode:"open"});
    root.append(document.createElement("slot"));
    const url = new URL("../assets/examples/embankment/stages.json", import.meta.url);
    const response = await fetch(url);
    if (!response.ok) return;
    const {section: {rows, frames}} = await response.json();
    root.innerHTML = `
      <style>:host {display:block; width:95%} canvas {width:100%; display:block}</style>
      <canvas role="img" aria-label="Settlement beneath the completed embankment"></canvas>`;
    draw(root.querySelector("canvas"), rows, frames[4]);
  }
});
