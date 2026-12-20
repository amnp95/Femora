// Run with node website/scripts/test_basin_plane_widget.mjs (no npm packages).
import assert from 'node:assert/strict';
import fs from 'node:fs';
import * as THREE from '../docs/assets/vendor/three/three.module.js';
import {sectionSurface} from '../docs/assets/viewer/mesh-section.js';
import {planeWidget} from '../docs/assets/viewer/plane-widget.js';

function area(mesh) {
  let total=0;
  for (const face of mesh.faces) {
    const a=new THREE.Vector3(...mesh.points[face[0]]);
    for (let i=1;i<face.length-1;i++) {
      const b=new THREE.Vector3(...mesh.points[face[i]]).sub(a);
      const c=new THREE.Vector3(...mesh.points[face[i+1]]).sub(a);
      total+=b.cross(c).length()/2;
    }
  }
  return total;
}
function near(actual,expected) {assert.ok(Math.abs(actual-expected)<1e-6,`${actual} != ${expected}`);}
const cube=[[-1,1,-1,1,-1,1]];
for (const [direction,expected] of [[[1,0,0],4],[[1,1,0],4*Math.SQRT2],[[1,1,1],3*Math.sqrt(3)]]) {
  const n=new THREE.Vector3(...direction).normalize();
  const mesh=sectionSurface(cube,n.toArray(),0);
  near(area(mesh),expected);
  for (const p of mesh.points) near(n.dot(new THREE.Vector3(...p)),0);
}
assert.equal(sectionSurface(cube,[1,0,0],-2).faces.length,0);
const data=JSON.parse(fs.readFileSync(new URL('../docs/assets/examples/basin/mesh.json',import.meta.url)));
for (const direction of [[1,0,0],[0,1,0],[0,0,1],[1,1,.5],[.3,-.7,1]]) {
  const n=new THREE.Vector3(...direction).normalize();
  for (const offset of [-4,0,4]) for (const sign of [-1,1]) {
    const normal=n.clone().multiplyScalar(sign);
    const constant=-normal.dot(new THREE.Vector3(0,0,-24))+offset;
    const expected=area(sectionSurface([[-64,64,-64,64,-48,0]],normal.toArray(),constant));
    const actual=data.parts.reduce((sum,part) => sum+area(sectionSurface(part.cells,normal.toArray(),constant)),0);
    near(actual,expected);
  }
}

// Exercise ray picking and pointer capture with the same Three.js used in-browser.
class Canvas {
  listeners=new Map(); style={}; captured=false;
  addEventListener(name,fn) {const list=this.listeners.get(name)??[]; list.push(fn); this.listeners.set(name,list);}
  getBoundingClientRect() {return {left:0,top:0,width:520,height:400};}
  setPointerCapture() {this.captured=true;}
  hasPointerCapture() {return this.captured;}
  releasePointerCapture() {this.captured=false;}
  emit(name,point) {
    const event={clientX:point.x,clientY:point.y,pointerId:1,button:0,
      stopImmediatePropagation(){this.stopped=true;},preventDefault(){}};
    for (const fn of this.listeners.get(name)??[]) fn(event);
    return event;
  }
}
const canvas=new Canvas(),scene=new THREE.Scene();
const camera=new THREE.PerspectiveCamera(28,520/400,.1,1880);
camera.up.set(0,0,1);
camera.position.copy(new THREE.Vector3(.7,-1,.7).setLength(.95*94/Math.sin(THREE.MathUtils.degToRad(14)))).add(new THREE.Vector3(0,0,-24));
camera.lookAt(0,0,-24); camera.updateMatrixWorld();
let changes=0;
const widget=planeWidget(scene,camera,canvas,()=>changes++);
function screen(world) {const p=world.clone().project(camera);return {x:(p.x+1)*260,y:(1-p.y)*200};}
const center=screen(widget.position);
assert.ok(canvas.emit('pointerdown',center).stopped);
assert.ok(widget.dragging && canvas.captured);
canvas.emit('pointermove',{x:center.x+20,y:center.y+12});
assert.ok(widget.position.distanceTo(new THREE.Vector3(0,0,-24))>1);
const moved=screen(widget.position);
near(moved.x-center.x,10);
near(moved.y-center.y,6);
canvas.emit('pointerup',center);
assert.ok(!widget.dragging && !canvas.captured);
widget.reset();
near(widget.position.z,-24);
near(widget.normal.y,1);
// Grab outside the visible center sphere using the larger screen-space halo.
const halo={x:center.x+10,y:center.y};
canvas.emit('pointermove',halo);
assert.equal(canvas.style.cursor,'move');
assert.equal(widget.object.children.find(child=>child.userData.mode==='move').material.color.getHex(),0xffffff);
assert.ok(canvas.emit('pointerdown',halo).stopped);
canvas.emit('pointercancel',halo);
assert.ok(!widget.dragging && !canvas.captured);
widget.flip(); near(widget.normal.y,-1); widget.reset();
let rotated=false;
for (const ring of widget.object.children.filter(child=>child.userData.mode==='rotate')) {
  for (const angle of [.3,.8,1.3,2,2.8]) {
    widget.reset();
    const point=ring.localToWorld(new THREE.Vector3(37*Math.cos(angle),37*Math.sin(angle),0));
    const start=screen(point);
    canvas.emit('pointerdown',start);
    canvas.emit('pointermove',{x:start.x+20,y:start.y-15});
    canvas.emit('pointerup',start);
    if (Math.abs(widget.normal.y-1)>1e-5) {rotated=true;break;}
  }
  if (rotated) break;
}
assert.ok(rotated,'Rotation rings must change the cutting-plane normal');
widget.reset();
widget.object.visible=false;
assert.ok(!canvas.emit('pointerdown',screen(widget.position)).stopped);
assert.ok(!widget.dragging);
assert.ok(changes>0);
console.log('Passed: oblique sections, region areas, half-speed dragging, hover halo/highlight, ring rotation, flip/reset, capture release and hidden-widget picking.');
