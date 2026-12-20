import * as THREE from '../vendor/three/three.module.js';
import {meshPanel} from '../viewer/mesh-controls.js';

const SOIL = 0xc59652;
const PIT = 0x8f6a3a;
const BLOCK = 0x8c949c;
// One color per contact face, in the categorical order of the page's palette.
const FACES = {
  'Base': 0x257de0, 'Side x-': 0xf47230, 'Side x+': 0x00b894,
  'Side y-': 0xf2a600, 'Side y+': 0xee7fac,
};
const ARROW = 0.38;

// The mesh file is named by the page and must sit in the examples' assets.
function meshFile() {
  const value = new URLSearchParams(location.search).get('data');
  const url = new URL(value ?? '', location.href);
  const base = new URL('../examples/', import.meta.url);
  if (!value || url.origin !== base.origin || !url.pathname.startsWith(base.pathname) ||
      !url.pathname.endsWith('.json')) {
    throw new Error('Expected a mesh file in the examples assets');
  }
  return url;
}

// Draw the original brick edges without the diagonals used for shading. The
// offset pushes the faces behind their edges, and the block in front of the
// pit soil it overlaps.
function surface(scene, {points, faces}, color, offset) {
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
  const fill = new THREE.Mesh(triangles, new THREE.MeshLambertMaterial({
    color, side:THREE.DoubleSide, polygonOffset:true,
    polygonOffsetFactor:offset, polygonOffsetUnits:offset
  }));
  const wire = new THREE.LineSegments(lines, new THREE.LineBasicMaterial({transparent:true}));
  scene.add(fill, wire);
  return {fill, wire};
}

// Each part is drawn whole and cut at y = 0; the panel shows one of the two.
function part(scene, data, color, offset) {
  return {whole: surface(scene, data.whole, color, offset), cut: surface(scene, data.cut, color, offset)};
}

// A contact's normal runs from its host soil to the block: the arrow ends at
// the block node and starts in the soil.
function arrow(material, {point, normal}) {
  const tip = new THREE.Vector3(...point);
  const direction = new THREE.Vector3(...normal).normalize();
  const shaft = new THREE.Mesh(new THREE.CylinderGeometry(.018, .018, .7 * ARROW, 12), material);
  const head = new THREE.Mesh(new THREE.ConeGeometry(.05, .3 * ARROW, 16), material);
  const up = new THREE.Vector3(0, 1, 0);
  for (const [piece, along] of [[shaft, .65 * ARROW], [head, .15 * ARROW]]) {
    piece.quaternion.setFromUnitVectors(up, direction);
    piece.position.copy(tip).addScaledVector(direction, -along);
  }
  const group = new THREE.Group();
  group.add(shaft, head);
  return group;
}

export async function createScene(root) {
  const preview = new URLSearchParams(location.search).get('preview') === '1';
  const response = await fetch(meshFile());
  if (!response.ok) throw new Error('Missing model mesh');
  const data = await response.json();
  const width = preview ? 640 : 520, height = preview ? 280 : 400;
  const renderer = new THREE.WebGLRenderer({antialias:true, alpha:true});
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.setSize(width, height);
  root.append(renderer.domElement);

  const scene = new THREE.Scene();
  const soil = {label: 'Soil', color: SOIL, shown: true, ...part(scene, data.soil, SOIL, 1)};
  const pit = {label: 'Soil in the pit', color: PIT, shown: true, ...part(scene, data.pit, PIT, 3)};
  const block = {label: 'Block', color: BLOCK, shown: true, ...part(scene, data.block, BLOCK, 1)};
  const faces = Object.fromEntries(Object.entries(FACES).map(([face, color]) =>
    [face, {label: face, color, shown: true, material: new THREE.MeshLambertMaterial({color})}]));
  const contacts = Object.fromEntries(Object.entries(data.contacts).map(([name, list]) =>
    [name, list.map(contact => {
      const group = arrow(faces[contact.face].material, contact);
      scene.add(group);
      return {face: contact.face, front: contact.point[1] < -1e-6, group};
    })]));
  const light = new THREE.DirectionalLight(0xffffff, 2.0);
  light.position.set(3, -4, 6);
  scene.add(light, new THREE.AmbientLight(0xffffff, 1.7));

  // Frame the block, its pit and the soil around them, seen from the cut side.
  const target = new THREE.Vector3(0, 0, -0.6);
  const radius = 3.0;
  const camera = new THREE.PerspectiveCamera(28, width / height, .1, 20 * radius);
  camera.up.set(0, 0, 1);
  const offset = new THREE.Vector3(.55, -.9, .4).setLength(.95 * radius / Math.sin(THREE.MathUtils.degToRad(14)));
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

  let dark = false;
  function update() {
    const panel = controls?.panel;
    const excavated = (panel?.querySelector('#soil-case').value ?? 'excavated') === 'excavated';
    const contact = panel?.querySelector('#contact-case').value ?? 'sides';
    const cut = panel?.querySelector('#cut').checked ?? true;
    const opacity = panel ? Number(panel.querySelector('#soil-opacity').value) / 100 : 1;
    const edges = controls?.mesh.checked ?? true;
    const shown = [[soil, soil.shown, opacity], [pit, pit.shown && !excavated, opacity], [block, block.shown, 1]];
    for (const [item, visible, alpha] of shown) {
      for (const [name, {fill, wire}] of [['whole', item.whole], ['cut', item.cut]]) {
        const on = visible && (name === 'cut') === cut && alpha > 0;
        // A part drawn at full opacity hides what lies behind it.
        const transparent = alpha < .999;
        if (fill.material.transparent !== transparent) fill.material.needsUpdate = true;
        fill.material.transparent = transparent;
        fill.material.depthWrite = !transparent;
        fill.material.opacity = alpha;
        fill.visible = on;
        wire.visible = on && edges;
        wire.material.color.set(dark ? 0xc8d6dc : 0x344c58);
        wire.material.opacity = transparent ? Math.min(.65, alpha * 1.45) : .65;
      }
    }
    for (const [name, list] of Object.entries(contacts)) {
      for (const {face, front, group} of list) {
        group.visible = name === contact && faces[face].shown && !(cut && front);
      }
    }
    if (panel) {
      for (const button of panel.querySelectorAll('.legend button')) {
        button.hidden = (button.dataset.face && button.dataset.face !== 'Base' && contact === 'base') ||
          (button.textContent === pit.label && excavated);
      }
    }
    render();
  }
  function setTheme(theme) {
    dark = theme.dark;
    update();
  }
  if (!preview) {
    controls = meshPanel(camera, `
      <label class="field">Soil <select id="soil-case">
        <option value="excavated">Excavated</option>
        <option value="not_excavated">Not excavated</option>
      </select></label>
      <label class="field">Contact <select id="contact-case">
        <option value="sides">Base and sides</option>
        <option value="base">Base only</option>
      </select></label>
      <label class="interface"><input type="checkbox" id="cut" checked> Cut at y = 0</label>
      <label class="opacity">Soil opacity
        <input type="range" id="soil-opacity" min="0" max="100" value="100">
      </label>
      <div class="legend" role="group" aria-label="Show or hide a part"></div>`);
    document.body.classList.add('pile-view', 'region-view', 'contact-view');
    // Keep the orientation indicator outside the scrollable control panel.
    document.querySelector('#viewport').append(controls.panel.querySelector('canvas'));
    const legend = controls.panel.querySelector('.legend');
    for (const item of [soil, pit, block, ...Object.values(faces)]) {
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = item.label;
      if (item.material) button.dataset.face = item.label;
      button.style.setProperty('--swatch', `#${item.color.toString(16).padStart(6, '0')}`);
      button.setAttribute('aria-pressed', 'true');
      button.onclick = () => {
        item.shown = !item.shown;
        button.setAttribute('aria-pressed', String(item.shown));
        update();
      };
      legend.append(button);
    }
    controls.panel.addEventListener('input', update);
    controls.mesh.addEventListener('change', update);
  }
  orbit(0);
  update();
  return preview ? {width, height, orbit, setTheme}
    : {width, height, renderer, camera, target, render, setTheme};
}
