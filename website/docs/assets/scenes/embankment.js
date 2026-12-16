import * as THREE from '../vendor/three/three.module.js';

const sequential = ['#dce9e9', '#49939a', '#1a465d'];
const quantities = {
  settlement: {label:'Settlement', ticks:[0, 3, 6, 9], unit:'mm', colors:sequential, value:(x,z) => -z},
  horizontal: {label:'Horizontal displacement', ticks:[-1.5, -0.75, 0, 0.75, 1.5], unit:'mm',
    colors:['#b35425', '#f4eee4', '#226487'], value:x => x},
  magnitude: {label:'Displacement magnitude', ticks:[0, 3, 6, 9], unit:'mm', colors:sequential, value:Math.hypot},
  stress: {label:'Vertical stress', ticks:[-140, -105, -70, -35, 0], unit:'kPa', colors:[...sequential].reverse()},
  material: {label:'Material'}
};

function cellColor(key, step, cell, index, points) {
  if (key === 'material') return new THREE.Color(points[cell[0]][2] < 0 ? '#42647a' : '#c48e59');
  const {value, colors, ticks} = quantities[key];
  const scalar = value
    ? cell.reduce((sum, id) => sum + value(...step.displacement[id]), 0) / cell.length
    : step.stress[index];
  if (key === 'settlement' && scalar < -.0001) return new THREE.Color('#d59a69');
  const t = 2 * THREE.MathUtils.clamp((scalar - ticks[0]) / (ticks.at(-1) - ticks[0]), 0, 1);
  const i = Math.min(1, Math.floor(t));
  return new THREE.Color(colors[i]).lerpColors(
    new THREE.Color(colors[i]).convertLinearToSRGB(),
    new THREE.Color(colors[i+1]).convertLinearToSRGB(), t-i).convertSRGBToLinear();
}

// Remove shared faces so a newly placed layer hides the old free surface.
function boundary(cells) {
  const faces = new Map();
  const sides = [[0,1,2,3],[4,5,6,7],[0,1,5,4],[1,2,6,5],[2,3,7,6],[3,0,4,7]];
  cells.forEach((cell, index) => {
    for (const side of sides) {
      const ids = side.map(i => cell[i]);
      const key = [...ids].sort((a,b) => a-b).join(',');
      if (!faces.delete(key)) faces.set(key, {ids, index});
    }
  });
  return [...faces.values()];
}

export async function createScene(stage) {
  const response = await fetch(new URL('../examples/embankment/fields.json', import.meta.url));
  if (!response.ok) throw new Error('Missing embankment fields');
  const {fields:{points, cells, steps}} = await response.json();
  const width = 1400, height = 400;
  const scene = new THREE.Scene();
  const camera = new THREE.OrthographicCamera(-21, 21, 6, -6, .1, 150);
  camera.up.set(0,0,1);
  const target = new THREE.Vector3(0,.5,0);
  const renderer = new THREE.WebGLRenderer({alpha:true, antialias:true});
  renderer.setSize(width, height);
  stage.append(renderer.domElement);
  const render = () => renderer.render(scene, camera);
  const skin = new THREE.Mesh(new THREE.BufferGeometry(), new THREE.MeshBasicMaterial({
    vertexColors:true, side:THREE.DoubleSide, polygonOffset:true, polygonOffsetFactor:1, polygonOffsetUnits:1
  }));
  const grid = new THREE.LineSegments(new THREE.BufferGeometry(),
    new THREE.LineBasicMaterial({color:0x122934, transparent:true, opacity:.5}));
  const original = new THREE.LineSegments(new THREE.BufferGeometry(),
    new THREE.LineBasicMaterial({color:0xdb7330, transparent:true, opacity:.42, depthTest:false}));
  original.renderOrder = 2;
  scene.add(skin, grid, original);

  document.body.classList.add('section-view');
  const panel = document.createElement('div');
  panel.className = 'frame-panel';
  panel.innerHTML = `
    <div class="frame-controls">
      <label>Stage <select id="step">
        <option>Foundation</option><option>Fill layer 1</option><option>Fill layer 2</option>
        <option>Fill layer 3</option><option selected>Fill layer 4</option><option>All at once</option>
      </select></label>
      <label>Color by <select id="quantity"></select></label>
    </div>
    <div class="frame-controls">
      <label>Deformation <input id="factor" type="range" min="0" max="500" value="0"><output for="factor"></output></label>
      <button type="button">1× actual</button>
      <label><input type="checkbox" id="overlay"> Original mesh</label>
      <label><input type="checkbox" id="rotate"> 3D</label>
    </div>`;
  const viewport = stage.parentElement;
  viewport.before(panel);
  const footer = document.createElement('div');
  footer.innerHTML = '<div class="color-key"></div><div class="readings" aria-live="polite"></div>';
  viewport.after(footer);
  const select = panel.querySelector('#quantity');
  for (const [key, q] of Object.entries(quantities)) select.add(new Option(q.label, key));
  const step = panel.querySelector('#step');
  const factor = panel.querySelector('#factor');
  const overlay = panel.querySelector('#overlay');
  const rotate = panel.querySelector('#rotate');
  const allowOrbit = () => rotate.checked;
  function resetView() {
    camera.position.set(...(rotate.checked ? [21,-60,13] : [0,-60,0]));
    camera.lookAt(target);
    camera.zoom = 1;
    camera.updateProjectionMatrix();
    renderer.domElement.style.cursor = rotate.checked ? 'grab' : 'default';
    renderer.domElement.style.touchAction = rotate.checked ? 'none' : 'pan-y';
    document.querySelector('#toolbar span').textContent = rotate.checked ? 'Drag to rotate · Scroll to zoom' : 'Scroll to zoom';
    render();
  }

  let faces, frame;
  function deform() {
    const scale = Number(factor.value);
    panel.querySelector('output').textContent = scale + '×';
    overlay.disabled = scale === 0;
    original.visible = scale > 0 && overlay.checked;
    const positions = skin.geometry.attributes.position;
    faces.forEach(({ids}, i) => ids.forEach((id, j) => {
      const [x,y,z] = points[id];
      const [dx,dz] = frame.displacement[id];
      positions.setXYZ(4*i+j, x + scale*dx/1000, y, z + scale*dz/1000);
    }));
    positions.needsUpdate = true;
    render();
  }

  function paint() {
    const key = select.value;
    const {ticks, unit, colors} = quantities[key];
    const attribute = skin.geometry.attributes.color;
    const palette = cells.slice(0, frame.stress.length).map((cell,i) => cellColor(key, frame, cell, i, points));
    faces.forEach(({index}, i) => {
      for (let j=0; j<4; j++) palette[index].toArray(attribute.array, 12*i+3*j);
    });
    attribute.needsUpdate = true;
    const legend = footer.querySelector('.color-key');
    legend.innerHTML = ticks ? `
      <div class="ramp" style="background:linear-gradient(to right,${colors.join(',')})">
        ${ticks.map((tick,i) => `<span style="left:${100*i/(ticks.length-1)}%">${tick}</span>`).join('')}
      </div>${unit}
      ${key === 'settlement' ? '<i style="background:#d59a69"></i> Uplift' : ''}`
      : '<i style="background:#42647a"></i> Foundation <i style="background:#c48e59"></i> Fill';
    render();
  }

  function showStep() {
    frame = steps[step.selectedIndex];
    faces = boundary(cells.slice(0, frame.stress.length));
    const vertices = faces.flatMap(({ids}) => ids.flatMap(id => points[id]));
    const positions = new THREE.Float32BufferAttribute(vertices, 3);
    const edges = faces.flatMap((_,i) => [0,1,1,2,2,3,3,0].map(j => 4*i+j));
    for (const object of [skin, grid, original]) {
      object.geometry.dispose();
      object.geometry = new THREE.BufferGeometry();
      object.geometry.setAttribute('position', object === original ? positions.clone() : positions);
      object.frustumCulled = false;
    }
    grid.geometry.setIndex(edges);
    original.geometry.setIndex(edges);
    skin.geometry.setIndex(faces.flatMap((_,i) => [0,1,2,0,2,3].map(j => 4*i+j)));
    skin.geometry.setAttribute('color', new THREE.Float32BufferAttribute(vertices.length, 3));
    footer.querySelector('.readings').innerHTML = `
      <span>Ground settlement <strong>${frame.ground.toFixed(3)} mm</strong></span>
      <span>Surface settlement <strong>${frame.surface.toFixed(3)} mm</strong></span>`;
    paint();
    deform();
  }
  step.onchange = showStep;
  select.onchange = paint;
  factor.oninput = overlay.onchange = deform;
  panel.querySelector('button').onclick = () => { factor.value = '1'; deform(); };
  rotate.onchange = resetView;
  resetView();
  showStep();
  return {width, height, renderer, camera, target, render, allowOrbit, resetView};
}
