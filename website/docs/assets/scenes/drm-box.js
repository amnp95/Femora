import * as THREE from '../vendor/three/three.module.js';

// Each block uses one grid line per brick, with no triangle diagonals.
function block(x, y, z, color) {
  const size = [x, y, z].map(axis => axis.at(-1) - axis[0]);
  const shape = new THREE.BoxGeometry(...size, x.length-1, y.length-1, z.length-1);
  const mesh = new THREE.Mesh(shape, new THREE.MeshBasicMaterial({color, polygonOffset:true,
    polygonOffsetFactor:1, polygonOffsetUnits:1}));
  const grid = [];
  for (const a of x) for (const b of y) {
    if (a === x[0] || a === x.at(-1) || b === y[0] || b === y.at(-1))
      grid.push(a,b,z[0], a,b,z.at(-1));
  }
  for (const c of z) {
    for (const b of [y[0], y.at(-1)]) grid.push(x[0],b,c, x.at(-1),b,c);
    for (const a of [x[0], x.at(-1)]) grid.push(a,y[0],c, a,y.at(-1),c);
  }
  for (const c of [z[0], z.at(-1)]) {
    for (const a of x) grid.push(a,y[0],c, a,y.at(-1),c);
    for (const b of y) grid.push(x[0],b,c, x.at(-1),b,c);
  }
  mesh.position.set(...[x,y,z].map(axis => (axis[0]+axis.at(-1))/2));
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(grid, 3));
  const lines = new THREE.LineSegments(geometry,
    new THREE.LineBasicMaterial({color:0x18333e, transparent:true, opacity:.55}));
  const group = new THREE.Group();
  group.add(mesh, lines);
  return group;
}

export async function createScene(stage) {
  const response = await fetch(new URL('../tutorials/drm-box/wave.json', import.meta.url));
  if (!response.ok) throw new Error('Missing DRM section');
  const {wave:{x,y,z,time,acceleration}} = await response.json();
  const width = 900, height = 560;
  const scene = new THREE.Scene();
  const target = new THREE.Vector3(0,0,-4);
  const camera = new THREE.PerspectiveCamera(25, width / height, .1, 100);
  camera.up.set(0,0,1);
  const renderer = new THREE.WebGLRenderer({alpha:true, antialias:true});
  renderer.setSize(width,height);
  stage.append(renderer.domElement);
  const render = () => renderer.render(scene,camera);

  const soil = block(x.slice(1,-1),y.slice(1,-1),z.slice(1),'#75acb3');
  const shell = new THREE.Group();
  const layerColor = '#ca8553';
  shell.add(block(x,y,z.slice(0,2),layerColor));
  for (const end of [axis => axis.slice(0,2), axis => axis.slice(-2)]) {
    shell.add(block(x,end(y),z.slice(1),layerColor));
    shell.add(block(end(x),y.slice(1,-1),z.slice(1),layerColor));
  }
  scene.add(soil, shell);

  // The recorder stores x acceleration at each node in the y = 0 plane.
  const geometry = new THREE.PlaneGeometry(10,8,x.length-1,z.length-1);
  const colors = new THREE.Float32BufferAttribute(x.length*z.length*3,3);
  geometry.setAttribute('color',colors);
  const section = new THREE.Mesh(geometry,new THREE.MeshBasicMaterial({vertexColors:true}));
  section.rotation.x = Math.PI/2;
  section.position.copy(target);
  scene.add(section);
  const marker = new THREE.Mesh(new THREE.SphereGeometry(.105),new THREE.MeshBasicMaterial({color:0x172d3c}));
  marker.position.set(0,-.12,0);
  scene.add(marker);

  document.body.classList.add('section-view');
  const panel = document.createElement('div');
  panel.className = 'frame-panel';
  panel.innerHTML = `<div class="frame-controls">
    <label>View <select><option>3D mesh</option><option>Wave at y = 0</option></select></label>
    <label id="shell"><input type="checkbox" checked> DRM layer</label>
    <div id="player" hidden><button type="button">Play</button>
      <input type="range" min="0" max="${time.length-1}" aria-label="Recorded time">
      <output></output></div>
  </div>`;
  const viewport = stage.parentElement;
  viewport.before(panel);
  const key = document.createElement('div');
  key.className = 'color-key';
  viewport.after(key);
  const select = panel.querySelector('select');
  const player = panel.querySelector('#player');
  player.className = 'drm-player';
  const toggle = panel.querySelector('input[type=checkbox]');
  const slider = player.querySelector('input');
  const play = player.querySelector('button');
  const output = player.querySelector('output');
  const allowOrbit = () => select.selectedIndex === 0;
  const low = new THREE.Color('#2165a0').convertLinearToSRGB();
  const neutral = new THREE.Color('#f6f1e8').convertLinearToSRGB();
  const high = new THREE.Color('#bf442b').convertLinearToSRGB(), color = new THREE.Color();
  function paint() {
    const i = Number(slider.value);
    output.textContent = time[i].toFixed(3) + ' s';
    // PlaneGeometry starts at the top. The recorder section starts at the base.
    for (let j=0; j<colors.count; j++) {
      const row = z.length - 1 - Math.floor(j/x.length);
      const a = acceleration[i][row*x.length + j%x.length];
      color.lerpColors(neutral, a < 0 ? low : high, Math.min(1,Math.abs(a)/10));
      color.convertSRGBToLinear().toArray(colors.array,3*j);
    }
    colors.needsUpdate = true;
    render();
  }
  let timer;
  function stop() {
    clearInterval(timer);
    timer = null;
    play.textContent = 'Play';
  }
  play.onclick = () => {
    if (timer) return stop();
    if (Number(slider.value) === time.length-1) slider.value = 0;
    play.textContent = 'Pause';
    timer = setInterval(() => {
      slider.value = Number(slider.value)+1;
      paint();
      if (Number(slider.value) === time.length-1) stop();
    },40);
  };
  slider.value = 0;
  slider.oninput = () => { stop(); paint(); };
  toggle.onchange = () => { shell.visible = toggle.checked; render(); };
  function resetView() {
    const mesh = allowOrbit();
    camera.position.set(...(mesh ? [12,-24,8] : [0,-21,-4]));
    camera.lookAt(target);
    render();
  }
  function switchView() {
    stop();
    const mesh = allowOrbit();
    player.style.display = mesh ? 'none' : 'flex';
    player.hidden = mesh;
    panel.querySelector('#shell').style.display = mesh ? '' : 'none';
    soil.visible = mesh;
    shell.visible = mesh && toggle.checked;
    section.visible = !mesh;
    renderer.domElement.style.cursor = mesh ? 'grab' : 'default';
    renderer.domElement.style.touchAction = mesh ? 'none' : 'pan-y';
    document.querySelector('#toolbar span').textContent = mesh ? 'Drag to rotate · Scroll to zoom' : 'Scroll to zoom';
    key.innerHTML = mesh
      ? '<i style="background:#75acb3"></i> Soil <i style="background:#ca8553"></i> DRM layer ● Center'
      : '<div class="ramp" style="background:linear-gradient(90deg,#2165a0,#f6f1e8,#bf442b)"><span style="left:0">−10</span><span style="left:50%">0</span><span style="left:100%">10</span></div> m/s²';
    resetView();
    if (!mesh) paint();
  }
  select.onchange = switchView;
  switchView();
  return {width,height,renderer,camera,target,render,allowOrbit,resetView};
}
