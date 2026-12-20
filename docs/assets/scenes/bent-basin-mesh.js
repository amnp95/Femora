import * as THREE from '../vendor/three/three.module.js';
import {meshPanel} from '../viewer/mesh-controls.js';
import {sectionSurface} from '../viewer/mesh-section.js';
import {planeWidget} from '../viewer/plane-widget.js';

// Documentation meshes follow the example grids without running an analysis.
function surface(parent, data, color) {
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(data.points.flat(), 3));
  geometry.setIndex(data.faces.flatMap(face =>
    face.slice(1,-1).flatMap((_,i) => [face[0],face[i+1],face[i+2]])));
  const fill = new THREE.Mesh(geometry, new THREE.MeshBasicMaterial({
    color, side:THREE.DoubleSide, polygonOffset:true, polygonOffsetFactor:1, polygonOffsetUnits:1
  }));
  const edges = new THREE.BufferGeometry();
  edges.setAttribute('position', geometry.getAttribute('position'));
  const seen = new Set(), indices = [];
  for (const face of data.faces) for (let i = 0; i < face.length; i++) {
    const a = face[i], b = face[(i + 1) % face.length];
    const key = `${Math.min(a,b)},${Math.max(a,b)}`;
    if (!seen.has(key)) {seen.add(key); indices.push(a,b);}
  }
  edges.setIndex(indices);
  const wire = new THREE.LineSegments(edges, new THREE.LineBasicMaterial({transparent:true, opacity:.5}));
  parent.add(fill, wire);
  return {fill, wire};
}

export async function createScene(root) {
  const params = new URLSearchParams(location.search);
  const preview = params.get('preview') === '1';
  const value = params.get('data');
  const url = new URL(value ?? '', location.href);
  const base = new URL('../examples/', import.meta.url);
  if (!value || url.origin !== base.origin || !url.pathname.startsWith(base.pathname) ||
      !url.pathname.endsWith('/mesh.json')) throw new Error('Expected a documentation mesh');
  const response = await fetch(url);
  if (!response.ok) throw new Error('Missing mesh');
  const data = await response.json();
  const bent = data.kind === 'bent';
  const width = preview ? 640 : 520, height = preview ? 280 : 400;
  const renderer = new THREE.WebGLRenderer({antialias:true, alpha:true});
  renderer.localClippingEnabled = true;
  renderer.setPixelRatio(Math.min(devicePixelRatio,2));
  renderer.setSize(width,height);
  root.append(renderer.domElement);
  const scene = new THREE.Scene(), structure = new THREE.Group();
  scene.add(structure);
  const parts = data.parts.map(part => ({...part, shown:true,
    whole:surface(part.structure ? structure : scene, part.whole, part.color),
    cut:surface(part.structure ? structure : scene, part.cut, part.color)}));
  const pileMaterial = new THREE.MeshBasicMaterial({color:0x23758b});
  for (const [a,b] of data.beams ?? []) {
    const start = new THREE.Vector3(...a), end = new THREE.Vector3(...b);
    const axis = end.clone().sub(start);
    const beam = new THREE.Mesh(new THREE.CylinderGeometry(data.pileRadius,data.pileRadius,axis.length(),24),pileMaterial);
    beam.quaternion.setFromUnitVectors(new THREE.Vector3(0,1,0),axis.normalize());
    beam.position.lerpVectors(start,end,.5);
    structure.add(beam);
  }
  const target = new THREE.Vector3(...data.target);
  const camera = new THREE.PerspectiveCamera(28,width/height,.1,20*data.radius);
  camera.up.set(0,0,1);
  const offset = new THREE.Vector3(.7,-1,.7).setLength(.95*data.radius/Math.sin(THREE.MathUtils.degToRad(14)));
  let controls, dark = false, sectionKey;
  const clippingPlane = new THREE.Plane();
  const widget = !bent && !preview ? planeWidget(scene,camera,renderer.domElement,update) : null;

  function updateSection() {
    const normal = clippingPlane.normal.toArray();
    const key = [...normal,clippingPlane.constant].join(',');
    if (sectionKey === key) return;
    sectionKey = key;
    for (const part of parts) {
      if (part.section) for (const mesh of [part.section.fill,part.section.wire]) {
        scene.remove(mesh);
        mesh.geometry.dispose();
        mesh.material.dispose();
      }
      part.section = surface(scene,sectionSurface(part.cells,normal,clippingPlane.constant),part.color);
      part.section.wire.material.color.set(dark ? 0xc8d6dc : 0x344c58);
    }
  }
  function render() {renderer.render(scene,camera); controls?.drawAxes();}
  function orbit(fraction) {
    camera.position.copy(offset).applyAxisAngle(camera.up,fraction*1.6).add(target);
    camera.lookAt(target);
    render();
  }
  function update() {
    const panel = controls?.panel;
    const opacity = panel ? Number(panel.querySelector('#soil-opacity').value)/100 : 1;
    const cut = panel?.querySelector('#cut').checked ?? !bent;
    const movable = !bent && !preview;
    if (movable) {
      clippingPlane.setFromNormalAndCoplanarPoint(widget.normal,widget.position);
      if (cut) updateSection();
      widget.object.visible = cut && panel.querySelector('#show-plane').checked;
    }
    structure.rotation.z = THREE.MathUtils.degToRad(Number(panel?.querySelector('#angle')?.value ?? 0));
    for (const part of parts) for (const [name,{fill,wire}] of
      [['whole',part.whole],['cut',part.cut],...(part.section ? [['section',part.section]] : [])]) {
      const alpha = part.structure ? 1 : opacity;
      const transparent = alpha < .999;
      if (fill.material.transparent !== transparent) fill.material.needsUpdate = true;
      fill.material.transparent = transparent;
      fill.material.depthWrite = !transparent;
      fill.material.opacity = alpha;
      const active = movable ? name === 'whole' || (cut && name === 'section')
        : name === (cut && !part.structure ? 'cut' : 'whole');
      const planes = movable && cut && name === 'whole' ? [clippingPlane] : null;
      fill.material.clippingPlanes = planes;
      wire.material.clippingPlanes = planes;
      fill.visible = part.shown && alpha > 0 && active;
      wire.visible = fill.visible && (controls?.mesh.checked ?? true);
      wire.material.opacity = Math.min(.6,alpha*1.45);
    }
    render();
  }
  function setTheme(theme) {
    dark = theme.dark;
    for (const part of parts) for (const item of [part.whole,part.cut,part.section].filter(Boolean)) item.wire.material.color.set(dark ? 0xc8d6dc : 0x344c58);
    update();
  }
  if (!preview) {
    controls = meshPanel(camera, `
      ${bent ? '<label class="field">Angle <select id="angle"><option>0</option><option>30</option><option>60</option><option>90</option></select></label>' : ''}
      <label class="interface"><input id="cut" type="checkbox" ${bent ? '' : 'checked'}> ${bent ? 'Cut at y = 0' : 'Enable cutting plane'}</label>
      ${bent ? '' : `
      <label class="interface"><input id="show-plane" type="checkbox" checked> Show plane widget</label>
      <div class="plane-actions"><button type="button" id="flip-plane">Flip half</button><button type="button" id="reset-plane">Reset plane</button></div>
      <small>Drag the gold center to move, the arrow to slide, or the rings to rotate the plane.</small>`}
      <label class="opacity">Soil opacity <input id="soil-opacity" type="range" min="0" max="100" value="100"></label>
      <div class="legend" role="group" aria-label="Show or hide mesh parts"></div>`);
    document.body.classList.add('pile-view','region-view','contact-view');
    document.querySelector('#viewport').append(controls.panel.querySelector('canvas'));
    const legend = controls.panel.querySelector('.legend');
    for (const part of parts) {
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = part.label;
      button.style.setProperty('--swatch',part.color);
      button.setAttribute('aria-pressed','true');
      button.onclick = () => {
        part.shown = !part.shown;
        button.setAttribute('aria-pressed',String(part.shown));
        update();
      };
      legend.append(button);
    }
    controls.panel.addEventListener('input',update);
    if (widget) {
      controls.panel.querySelector('#flip-plane').onclick = () => widget.flip();
      controls.panel.querySelector('#reset-plane').onclick = () => widget.reset();
    }
  }
  orbit(0);
  update();
  return preview ? {width,height,orbit,setTheme}
    : {width,height,renderer,camera,target,render,setTheme,allowOrbit:() => !widget?.dragging};
}
