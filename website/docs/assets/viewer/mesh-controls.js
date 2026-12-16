import * as THREE from '../vendor/three/three.module.js';

// Project the world axes into camera space, independent of model bounds and zoom.
function orientation(canvas, camera) {
  const ctx = canvas.getContext('2d');
  ctx.clearRect(0, 0, 200, 200);
  ctx.font = 'bold 26px system-ui';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.lineCap = 'round';
  ctx.lineWidth = 6;
  const inverse = camera.quaternion.clone().invert();
  const directions = ['#db5146', '#239966', '#4285e4'].map((color, i) => {
    const v = new THREE.Vector3().setComponent(i, 1).applyQuaternion(inverse);
    return {v, color, label:'XYZ'[i]};
  });
  for (const {v, color, label} of directions.sort((a,b) => a.v.z - b.v.z)) {
    ctx.strokeStyle = ctx.fillStyle = color;
    ctx.beginPath();
    ctx.moveTo(100, 100);
    ctx.lineTo(100 + 56*v.x, 100 - 56*v.y);
    ctx.stroke();
    ctx.fillText(label, 100 + 78*v.x, 100 - 78*v.y);
  }
}

// Shared visibility switches and fixed-size orientation indicator.
export function meshPanel(camera, content) {
  const panel = document.createElement('aside');
  panel.className = 'mesh-controls';
  panel.innerHTML = content + `
    <div class="toggles">
      <label><input type="checkbox" checked id="mesh"> Mesh</label>
      <label><input type="checkbox" checked id="axes"> Axes</label>
    </div>
    <canvas width="200" height="200" aria-label="Model orientation"></canvas>`;
  const mesh = panel.querySelector('#mesh');
  const axes = panel.querySelector('#axes');
  const compass = panel.querySelector('canvas');
  function drawAxes() {
    compass.hidden = !axes.checked;
    if (axes.checked) orientation(compass, camera);
  }
  axes.onchange = drawAxes;
  document.body.classList.add('mesh-view');
  document.body.append(panel);
  return {panel, mesh, drawAxes};
}

// Each field supplies one category and color per mesh part, in rendering order.
export function meshControls(camera, fields, apply) {
  const names = Object.keys(fields);
  const picker = names.length > 1 ? '<label class="field">Color by <select></select></label>' : '';
  const {panel, mesh, drawAxes} = meshPanel(camera, `${picker}
    <div class="legend" role="group" aria-label="Highlight group"></div>`);
  const select = panel.querySelector('select');
  const legend = panel.querySelector('.legend');
  for (const name of names) select?.add(new Option(name, name));
  const entries = () => fields[select?.value ?? names[0]];
  let pinned = null;
  let current;
  function highlight(label) {
    current = label;
    for (const button of legend.children) {
      button.classList.toggle('active', button.textContent === label);
      button.setAttribute('aria-pressed', String(button.textContent === pinned));
    }
    apply(entries(), mesh.checked, label);
  }
  function rebuild() {
    pinned = null;
    legend.replaceChildren();
    const groups = new Map(entries().map(item => [item.label, item.color]));
    for (const [label, color] of [...groups].reverse()) {
      const button = document.createElement('button');
      button.textContent = label;
      button.style.setProperty('--swatch', color);
      button.onclick = () => {
        pinned = pinned === label ? null : label;
        highlight(pinned);
      };
      button.onpointerenter = () => highlight(label);
      button.onpointerleave = () => highlight(pinned);
      legend.append(button);
    }
    highlight(null);
  }
  if (select) select.onchange = rebuild;
  mesh.onchange = () => highlight(pinned);
  return {rebuild, drawAxes, inspect(index) {
    const label = entries()[index]?.label ?? pinned;
    if (label !== current) highlight(label);
  }};
}
