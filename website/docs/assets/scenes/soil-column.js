import * as THREE from '../vendor/three/three.module.js';

export async function createScene(root) {
  const variant = new URLSearchParams(location.search).get('variant');
  if (!['elastic', 'nonlinear'].includes(variant)) throw new Error('Unknown column');
  const response = await fetch(new URL('../examples/soil-column/mesh.json', import.meta.url));
  if (!response.ok) throw new Error('Missing soil profile');
  const {x, y, z, parts, colors} = await response.json();
  const soils = [...new Set(parts.map(part => part.soil))];
  const width = 180, height = 400;
  const dx = x[1] - x[0], dy = y[1] - y[0], depth = z.at(-1) - z[0];
  const target = new THREE.Vector3(x[0] + dx/2, y[0] + dy/2, z[0] + depth/2);
  const camera = new THREE.PerspectiveCamera(21, width/height, .1, depth * 10);
  camera.up.set(0, 0, 1);
  camera.position.copy(target).addScaledVector(new THREE.Vector3(.6, -.8, .25), depth * 3);
  camera.lookAt(target);
  const renderer = new THREE.WebGLRenderer({antialias:true, alpha:true});
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.setSize(width, height);
  const canvas = renderer.domElement;
  root.append(canvas);
  const scene = new THREE.Scene();
  const light = new THREE.DirectionalLight(0xffffff, 2);
  light.position.set(-2, -4, 6);
  scene.add(light, new THREE.AmbientLight(0xffffff, 1.8));

  const box = new THREE.BoxGeometry();
  const edges = new THREE.EdgesGeometry(box);
  const wire = new THREE.LineBasicMaterial();
  const cells = [];
  const materials = parts.map((part, index) => {
    const material = new THREE.MeshLambertMaterial({
      polygonOffset:true, polygonOffsetFactor:1, polygonOffsetUnits:1
    });
    for (let i = part.start; i < part.end; i++) {
      const cell = new THREE.Mesh(box, material);
      cell.position.set(target.x, target.y, (z[i] + z[i+1])/2);
      cell.scale.set(dx, dy, z[i+1] - z[i]);
      cell.userData.index = index;
      cell.add(new THREE.LineSegments(edges, wire));
      cells.push(cell);
      scene.add(cell);
    }
    return material;
  });

  const panel = document.createElement('aside');
  panel.id = 'soil-panel';
  panel.innerHTML = `
    <strong>${dx} × ${dy} × ${depth} m</strong>
    <label>Color by <select id="color">
      <option value="soil">Soil</option><option value="MaterialTag">Material</option>
      <option value="Region">Region</option></select></label>
    <div><label><input type="checkbox" checked id="mesh"> Mesh</label>
    <label><input type="checkbox" id="axes"> Axes</label></div>
    <label>Mesh part <select id="part"></select></label>
    <div id="properties"></div>`;
  const find = id => panel.querySelector('#' + id);
  const select = find('part');
  for (let i = parts.length - 1; i >= 0; i--) select.add(new Option(parts[i].name, i));
  const axes = new THREE.AxesHelper(1.8);
  axes.position.set(x[0], y[0], z[0]);
  scene.add(axes);
  const render = () => renderer.render(scene, camera);
  function update() {
    const index = Number(select.value);
    const mode = find('color').value;
    parts.forEach((part, i) => {
      const color = mode === 'soil' ? colors[soils.indexOf(part.soil)]
        : new THREE.Color().setHSL((part[variant][mode] * .618) % 1, .48, .5);
      materials[i].color.set(color);
      materials[i].emissive.set(i === index ? 0x343434 : 0);
    });
    for (const cell of cells) cell.children[0].visible = find('mesh').checked;
    axes.visible = find('axes').checked;
    const p = parts[index];
    const tags = p[variant];
    const nonlinear = variant === 'nonlinear';
    const lines = [
      'Depth ' + (z.at(-1) - z[p.end]) + '–' + (z.at(-1) - z[p.start]) + ' m',
      (p.end - p.start) + ' elements',
      (nonlinear ? 'Reference G' : 'G') + ' = ' + p.shearMPa + ' MPa',
      'Unit weight ' + p.unitWeight + ' kN/m³',
      'Material ' + tags.MaterialTag + ' · Region ' + tags.Region
    ];
    if (nonlinear) lines.splice(4, 0, 'Friction angle ' + p.friction + '°');
    find('properties').textContent = lines.join('\n');
    render();
  }
  panel.addEventListener('change', update);
  const ray = new THREE.Raycaster();
  function inspect(event) {
    if (event.buttons) return;
    const rect = canvas.getBoundingClientRect();
    ray.setFromCamera({
      x: 2 * (event.clientX - rect.left) / rect.width - 1,
      y: 1 - 2 * (event.clientY - rect.top) / rect.height
    }, camera);
    const hit = ray.intersectObjects(cells, false)[0];
    if (hit && hit.object.userData.index !== Number(select.value)) {
      select.value = String(hit.object.userData.index);
      update();
    }
  }
  canvas.addEventListener('pointermove', inspect);
  canvas.addEventListener('click', inspect);
  document.querySelector('#viewport').classList.add('soil-column');
  document.body.append(panel);
  return {width, height, renderer, camera, target, render, setTheme({dark}) {
    wire.color.set(dark ? 0xe2e8ed : 0x172832);
    update();
  }};
}
