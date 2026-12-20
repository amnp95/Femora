import * as THREE from '../vendor/three/three.module.js';
import {meshControls} from '../viewer/mesh-controls.js';

const soils = [
  {label:'Dense Ottawa', color:'#315c6d'},
  {label:'Loose Ottawa', color:'#c59652'},
  {label:'Dense Monterey', color:'#b65f3a'}
];
const ranks = ['#315c6d','#ca7049','#c9a34d','#59866f','#7e6d9c','#4f7fa8','#a85c68','#72854a']
  .map((color,i) => ({label:'Rank ' + i, color}));

export async function createScene(stage) {
  const params = new URLSearchParams(location.search);
  const preview = params.get('preview') === '1';
  const data = await fetch(new URL('../examples/partitioned-layered-soil-domain/mesh.json', import.meta.url));
  if (!data.ok) throw new Error('Missing soil domain');
  const {x,y,z,partitions} = await data.json();
  const width = preview ? 640 : 380, height = preview ? 280 : 420;
  const target = new THREE.Vector3(0,0,(z[0]+z.at(-1))/2);
  const camera = new THREE.PerspectiveCamera(26,width/height,.1,250);
  camera.up.set(0,0,1);
  const scene = new THREE.Scene();
  const renderer = new THREE.WebGLRenderer({antialias:true, alpha:true});
  renderer.setPixelRatio(Math.min(devicePixelRatio,2));
  renderer.setSize(width,height);
  stage.append(renderer.domElement);
  const light = new THREE.DirectionalLight(0xffffff,2);
  light.position.set(-2,-4,6);
  scene.add(light, new THREE.AmbientLight(0xffffff,1.8));

  const box = new THREE.BoxGeometry();
  const material = new THREE.MeshLambertMaterial({polygonOffset:true, polygonOffsetFactor:1, polygonOffsetUnits:1});
  const bricks = new THREE.InstancedMesh(box,material,partitions.length);
  const soil = [];
  const grid = [];
  for (let k=1; k<z.length; k++) {
    for (let j=1; j<y.length; j++) {
      for (let i=1; i<x.length; i++) {
        const transform = new THREE.Matrix4().makeScale(x[i]-x[i-1],y[j]-y[j-1],z[k]-z[k-1]);
        transform.setPosition((x[i]+x[i-1])/2,(y[j]+y[j-1])/2,(z[k]+z[k-1])/2);
        bricks.setMatrixAt(soil.length,transform);
        soil.push(soils[z[k] <= -8 ? 0 : z[k] <= -2 ? 1 : 2]);
      }
    }
  }
  // Draw continuous lines on the six exposed faces only.
  for (const a of x) for (const b of y) {
    if ([x[0],x.at(-1)].includes(a) || [y[0],y.at(-1)].includes(b))
      grid.push(a,b,z[0], a,b,z.at(-1));
  }
  for (const c of z) {
    const cap = c === z[0] || c === z.at(-1);
    for (const a of cap ? x : [x[0],x.at(-1)]) grid.push(a,y[0],c,a,y.at(-1),c);
    for (const b of cap ? y : [y[0],y.at(-1)]) grid.push(x[0],b,c,x.at(-1),b,c);
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(grid,3));
  const lines = new THREE.LineSegments(geometry,new THREE.LineBasicMaterial({transparent:true,opacity:.48}));
  scene.add(bricks,lines);
  let controls;
  function render() {
    renderer.render(scene,camera);
    controls?.drawAxes();
  }
  function orbit(turn) {
    camera.position.set(30,-44,18).applyAxisAngle(camera.up,turn*1.6).add(target);
    camera.lookAt(target);
    render();
  }
  function paint(entries,edges,selected) {
    const color = new THREE.Color();
    entries.forEach(({label,color:tint},i) => {
      color.set(tint);
      if (selected && selected !== label) color.multiplyScalar(.2);
      bricks.setColorAt(i,color);
    });
    bricks.instanceColor.needsUpdate = true;
    lines.visible = edges;
    render();
  }
  if (!preview) {
    const fields = params.has('metis') ? {Partition:partitions.map(rank => ranks[rank])} : {Soil:soil};
    controls = meshControls(camera,fields,paint);
  }
  orbit(0);
  return {width,height,renderer,camera,target,render,orbit,setTheme({dark}) {
    lines.material.color.set(dark ? 0xdce5eb : 0x182832);
    if (preview) paint(soil,true,null);
    else controls.rebuild();
  }};
}
