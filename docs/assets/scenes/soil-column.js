import * as THREE from '../vendor/three/three.module.js';

import {meshControls} from '../viewer/mesh-controls.js';

export async function createScene(root) {
  const params = new URLSearchParams(location.search);
  const variant = params.get('variant');
  const preview = params.get('preview') === '1';
  const staged = variant === 'construction';
  if (!staged && !['elastic', 'nonlinear'].includes(variant)) throw new Error('Unknown column');
  const folder = staged ? 'staged-construction' : 'soil-column';
  const response = await fetch(new URL(`../examples/${folder}/mesh.json`, import.meta.url));
  if (!response.ok) throw new Error('Missing soil profile');
  const data = await response.json();
  const {x, y, z} = staged ? data.mesh : data;
  const parts = staged ? Array.from({length:data.mesh.lifts}, (_, i) => ({
    start:i*(z.length-1)/data.mesh.lifts, end:(i+1)*(z.length-1)/data.mesh.lifts
  })) : data.parts;
  const soils = [...new Set(parts.map(part => part.soil))];
  const width = preview ? 640 : 180, height = preview ? 280 : 400;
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

  function tags(field, name) {
    return parts.map(part => {
      const tag = part[variant][field];
      const color = new THREE.Color().setHSL((tag * .618) % 1, .48, .5);
      return {label:name + ' ' + tag, color:'#' + color.getHexString()};
    });
  }
  const fillColors = ['#315870', '#438481', '#c09855', '#b46342'];
  const soilGroups = parts.map((p,i) => staged
    ? {label:'Lift ' + (i+1), color:fillColors[i]}
    : {label:p.soil, color:data.colors[soils.indexOf(p.soil)]});
  if (preview) {
    const initialOffset = camera.position.clone().sub(target);
    materials.forEach((material, i) => material.color.set(soilGroups[i].color));
    function orbit(fraction) {
      camera.position.copy(initialOffset).applyAxisAngle(camera.up, fraction * 1.6).add(target);
      camera.lookAt(target);
      renderer.render(scene, camera);
    }
    return {width, height, orbit, setTheme({dark}) {
      wire.color.set(dark ? 0xe2e8ed : 0x172832);
      orbit(0);
    }};
  }

  if (staged) {
    document.body.classList.add("fill-view");
    const draw = () => renderer.render(scene, camera);
    materials.forEach((m,i) => m.color.set(soilGroups[i].color));
    const slider = window.frameElement?.closest('fill-stages')?.querySelector('input');
    function update() {
      const stage = Number(slider?.value ?? parts.length);
      for (const cell of cells) cell.visible = cell.userData.index < stage;
      draw();
    }
    slider?.addEventListener('input', update);
    window.addEventListener('pagehide', () => slider?.removeEventListener('input', update));
    return {width, height, renderer, camera, target, render:draw, setTheme({dark}) {
      wire.color.set(dark ? 0xe2e8ed : 0x172832);
      update();
    }};
  }

  const fields = {
    Soil: soilGroups,
    Material: tags('MaterialTag', 'Material'),
    Region: tags('Region', 'Region'),
    'Mesh part': tags('MeshPartTag_celldata', 'Part')
  };
  function render() {
    renderer.render(scene, camera);
    controls.drawAxes();
  }
  const controls = meshControls(camera, fields, (entries, edgesVisible, selected) => {
    materials.forEach((material, i) => {
      material.color.set(entries[i].color);
      material.emissive.set(entries[i].label === selected ? 0x555555 : 0);
    });
    for (const cell of cells) cell.children[0].visible = edgesVisible;
    render();
  });
  if (params.get('motion') === 'ricker') {
    const {attachMotion} = await import('./ricker-motion.js');
    await attachMotion(cells, render);
  }
  const ray = new THREE.Raycaster();
  function inspect(event) {
    if (event.buttons) return;
    const rect = canvas.getBoundingClientRect();
    ray.setFromCamera({
      x: 2 * (event.clientX - rect.left) / rect.width - 1,
      y: 1 - 2 * (event.clientY - rect.top) / rect.height
    }, camera);
    const hit = ray.intersectObjects(cells, false)[0];
    controls.inspect(hit?.object.userData.index);
  }
  canvas.addEventListener('pointermove', inspect);
  canvas.addEventListener('pointerleave', () => controls.inspect(null));
  canvas.addEventListener('click', inspect);
  return {width, height, renderer, camera, target, render, setTheme({dark}) {
    wire.color.set(dark ? 0xe2e8ed : 0x172832);
    controls.rebuild();
  }};
}
