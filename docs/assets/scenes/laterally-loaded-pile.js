import * as THREE from '../vendor/three/three.module.js';
import {meshPanel} from '../viewer/mesh-controls.js';

// Draw the original brick edges without the diagonals used for shading.
function surface(scene, {points, faces}, color, order) {
  const vertices = new THREE.Float32BufferAttribute(points.flat(), 3);
  const triangles = new THREE.BufferGeometry();
  triangles.setAttribute('position', vertices);
  triangles.setIndex(faces.flatMap(([a,b,c,d]) => [a,b,c, a,c,d]));
  const lines = new THREE.BufferGeometry();
  lines.setAttribute('position', vertices);
  const edges = [];
  for (const face of faces) {
    face.forEach((a, i) => {
      const b = face[(i + 1) % 4];
      // Adjacent exterior faces traverse their shared edge in opposite directions.
      if (a < b) edges.push(a, b);
    });
  }
  lines.setIndex(edges);
  const fill = new THREE.Mesh(triangles, new THREE.MeshBasicMaterial({
    color, transparent:true, depthWrite:false
  }));
  const wire = new THREE.LineSegments(lines, new THREE.LineBasicMaterial({
    transparent:true, depthWrite:false
  }));
  fill.renderOrder = order;
  wire.renderOrder = order + 1;
  scene.add(fill, wire);
  return {fill, wire};
}

export async function createScene(root) {
  const preview = new URLSearchParams(location.search).get('preview') === '1';
  const file = new URL('../examples/laterally-loaded-pile/mesh.json', import.meta.url);
  const response = await fetch(file);
  if (!response.ok) throw new Error('Missing pile mesh');
  const data = await response.json();
  const width = preview ? 640 : 480, height = preview ? 280 : 400;
  const renderer = new THREE.WebGLRenderer({antialias:true, alpha:true});
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.setSize(width, height);
  root.append(renderer.domElement);

  const scene = new THREE.Scene();
  const soil = surface(scene, data.soil, 0xbaa887, 4);
  const selected = surface(scene, data.interface, 0xe67d32, 2);
  const tip = new THREE.Vector3(...data.pile[0]);
  const head = new THREE.Vector3(...data.pile.at(-1));
  const shaft = new THREE.Mesh(
    new THREE.CylinderGeometry(data.radius, data.radius, head.z - tip.z, 48),
    new THREE.MeshLambertMaterial({color:0x23758b})
  );
  shaft.rotation.x = Math.PI / 2;
  shaft.position.lerpVectors(tip, head, .5);
  const light = new THREE.DirectionalLight(0xffffff, 2.4);
  light.position.set(3, -4, 6);
  const path = new THREE.BufferGeometry().setFromPoints(data.pile.map(p => new THREE.Vector3(...p)));
  const axis = new THREE.Line(path, new THREE.LineBasicMaterial());
  const nodes = new THREE.Points(path, new THREE.PointsMaterial({size:5, sizeAttenuation:false}));
  scene.add(shaft, axis, nodes, light, new THREE.AmbientLight(0xffffff, 1.6));

  const target = shaft.position.clone();
  const camera = new THREE.PerspectiveCamera(28, width / height, .1, 200);
  camera.up.set(0, 0, 1);
  const offset = new THREE.Vector3(.65, -.8, .54).setLength(preview ? 50 : 52);
  let controls;
  function render() {
    renderer.render(scene, camera);
    controls?.drawAxes();
  }
  function orbit(fraction) {
    camera.position.copy(offset).applyAxisAngle(camera.up, fraction * 1.6).add(target);
    camera.lookAt(target);
    render();
  }
  function update() {
    const panel = controls?.panel;
    const opacity = panel ? Number(panel.querySelector('#soil-opacity').value) / 100 : .16;
    const edges = controls?.mesh.checked ?? true;
    const highlight = panel?.querySelector('#interface').checked ?? true;
    shaft.visible = !panel || panel.querySelector('select').value === 'diameter';
    axis.visible = nodes.visible = !shaft.visible;
    soil.fill.material.opacity = opacity;
    soil.wire.visible = edges && opacity > 0;
    soil.wire.material.opacity = Math.min(.65, opacity * 1.45);
    selected.fill.visible = highlight;
    selected.wire.visible = edges && highlight;
    selected.fill.material.opacity = .32;
    selected.wire.material.opacity = .56;
    render();
  }
  function setTheme({dark}) {
    soil.wire.material.color.set(dark ? 0xc8d6dc : 0x344c58);
    selected.wire.material.color.set(dark ? 0xffb16f : 0xa84b12);
    axis.material.color.set(dark ? 0xbcefff : 0x163e51);
    nodes.material.color.copy(axis.material.color);
    update();
  }
  if (!preview) {
    controls = meshPanel(camera, `
      <label class="field">Pile <select>
        <option value="diameter">Diameter</option>
        <option value="axis">Beam axis</option>
      </select></label>
      <label class="opacity">Soil opacity
        <input type="range" id="soil-opacity" min="0" max="100" value="16">
      </label>
      <label class="interface"><input type="checkbox" checked id="interface"> Interface cells</label>`);
    document.body.classList.add('pile-view');
    controls.panel.addEventListener('input', update);
  }
  orbit(0);
  return preview ? {width, height, orbit, setTheme}
    : {width, height, renderer, camera, target, render, setTheme};
}
