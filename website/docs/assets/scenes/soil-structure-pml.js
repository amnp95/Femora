import * as THREE from '../vendor/three/three.module.js';
import {meshPanel} from '../viewer/mesh-controls.js';

// Region colors follow the pages' schematics: soil layers, DRM layer, absorbing layer.
const SOIL = [0xc59652, 0x527d8e];
const DRM = 0x4f936b;
const ABSORBER = 0xa97461;
const BEAM = 0x23758b;
const ABSORBER_NAMES = {PML: 'PML', Rayleigh: 'Rayleigh layers'};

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
    color, transparent:true, depthWrite:false,
    polygonOffset:true, polygonOffsetFactor:1, polygonOffsetUnits:1
  }));
  const wire = new THREE.LineSegments(lines, new THREE.LineBasicMaterial({
    transparent:true, depthWrite:false
  }));
  fill.renderOrder = order;
  wire.renderOrder = order + 1;
  scene.add(fill, wire);
  return {fill, wire};
}

// Each beam element is a cylinder of the section's diameter.
function beams(scene, segments, radius) {
  const material = new THREE.MeshLambertMaterial({color:BEAM});
  const up = new THREE.Vector3(0, 1, 0);
  for (const [a, b] of segments) {
    const start = new THREE.Vector3(...a), end = new THREE.Vector3(...b);
    const axis = end.clone().sub(start);
    const element = new THREE.Mesh(new THREE.CylinderGeometry(radius, radius, axis.length(), 32), material);
    element.quaternion.setFromUnitVectors(up, axis.normalize());
    element.position.lerpVectors(start, end, .5);
    scene.add(element);
  }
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
  // The last region is the DRM layer; the soil layers come before it.
  const last = data.regions.length - 1;
  const regions = data.regions.map((region, i) => ({
    label: region.label, shown: true,
    ...surface(scene, region, i === last ? DRM : SOIL[i % SOIL.length], 6 - 2 * i)
  }));
  const boundaries = Object.keys(data.absorbers);
  const absorbers = Object.fromEntries(boundaries.map(name => [name,
    data.absorbers[name] && surface(scene, data.absorbers[name], ABSORBER, 8)]));
  const absorber = {label: 'Absorbing layer', shown: true};
  beams(scene, data.beams, data.radius);
  const masses = new THREE.MeshLambertMaterial();
  for (const point of data.masses) {
    const mass = new THREE.Mesh(new THREE.SphereGeometry(1.6 * data.radius, 32, 16), masses);
    mass.position.set(...point);
    scene.add(mass);
  }
  const light = new THREE.DirectionalLight(0xffffff, 2.4);
  light.position.set(3, -4, 6);
  scene.add(light, new THREE.AmbientLight(0xffffff, 1.6));

  // Frame the largest model, absorbing layer included.
  const bounds = new THREE.Box3();
  for (const part of [...data.regions, ...Object.values(data.absorbers)]) {
    for (const point of part?.points ?? []) bounds.expandByPoint(new THREE.Vector3(...point));
  }
  const target = bounds.getCenter(new THREE.Vector3());
  const radius = bounds.getBoundingSphere(new THREE.Sphere()).radius;
  const camera = new THREE.PerspectiveCamera(28, width / height, .1, 20 * radius);
  camera.up.set(0, 0, 1);
  const offset = new THREE.Vector3(.65, -.8, .54).setLength(.95 * radius / Math.sin(THREE.MathUtils.degToRad(14)));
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

  let legend;
  function update() {
    const panel = controls?.panel;
    const opacity = panel ? Number(panel.querySelector('#soil-opacity').value) / 100 : (preview ? 1 : .2);
    const edges = controls?.mesh.checked ?? true;
    const boundary = panel?.querySelector('select')?.value ?? data.boundary;
    const parts = regions.map(region => [region, region]);
    for (const name of boundaries) {
      if (absorbers[name]) parts.push([absorbers[name], name === boundary ? absorber : {shown: false}]);
    }
    for (const [{fill, wire}, {shown}] of parts) {
      const transparent = opacity < .999;
      if (fill.material.transparent !== transparent) fill.material.needsUpdate = true;
      fill.material.transparent = transparent;
      // Opaque regions must hide the pile and the mesh edges behind them.
      fill.material.depthWrite = !transparent;
      fill.visible = shown && opacity > 0;
      fill.material.opacity = opacity;
      wire.visible = shown && edges && opacity > 0;
      wire.material.opacity = Math.min(.65, opacity * 1.45);
    }
    if (legend) {
      const key = legend.lastElementChild;
      key.hidden = !absorbers[boundary];
      key.textContent = ABSORBER_NAMES[boundary] ?? absorber.label;
    }
    render();
  }
  function setTheme({dark}) {
    for (const {wire} of [...regions, ...Object.values(absorbers).filter(Boolean)]) {
      wire.material.color.set(dark ? 0xc8d6dc : 0x344c58);
    }
    masses.color.set(dark ? 0xd7e3e8 : 0x26343b);
    update();
  }
  if (!preview) {
    const choices = boundaries.map(name => `<option value="${name}">${name}</option>`).join('');
    controls = meshPanel(camera, `
      ${boundaries.length > 1 ? `<label class="field">Boundary <select>${choices}</select></label>` : ''}
      <label class="opacity">Soil opacity
        <input type="range" id="soil-opacity" min="0" max="100" value="20">
      </label>
      <div class="legend" role="group" aria-label="Show or hide a region"></div>`);
    document.body.classList.add('pile-view', 'region-view');
    const select = controls.panel.querySelector('select');
    if (select) select.value = data.boundary;
    legend = controls.panel.querySelector('.legend');
    const keys = [...regions.map((region, i) => [region, i === last ? DRM : SOIL[i % SOIL.length]]),
      [absorber, ABSORBER]];
    for (const [region, color] of keys) {
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = region.label;
      button.style.setProperty('--swatch', `#${color.toString(16).padStart(6, '0')}`);
      button.setAttribute('aria-pressed', 'true');
      button.onclick = () => {
        region.shown = !region.shown;
        button.setAttribute('aria-pressed', String(region.shown));
        update();
      };
      legend.append(button);
    }
    controls.panel.addEventListener('input', update);
  }
  orbit(0);
  return preview ? {width, height, orbit, setTheme}
    : {width, height, renderer, camera, target, render, setTheme};
}
