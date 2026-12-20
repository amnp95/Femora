import * as THREE from '../vendor/three/three.module.js';

// Direct manipulation of an implicit plane: center, normal arrow and two rings.
export function planeWidget(scene, camera, canvas, onChange) {
  const object = new THREE.Group();
  const normal = new THREE.Vector3(0,1,0);
  const position = new THREE.Vector3(0,0,-24);
  const raycaster = new THREE.Raycaster(), pointer = new THREE.Vector2();
  const handles = [];
  const sensitivity = .5;
  let drag = null, hovered = null;
  const material = (color,opacity=1) => new THREE.MeshBasicMaterial({
    color,side:THREE.DoubleSide,transparent:true,opacity,depthTest:false,depthWrite:false
  });
  const plane = new THREE.Mesh(new THREE.PlaneGeometry(1,1),material(0x38a5d8,.08));
  object.add(plane);
  const border = new THREE.LineSegments(new THREE.EdgesGeometry(plane.geometry),
    new THREE.LineBasicMaterial({color:0x38a5d8,transparent:true,opacity:.65,depthTest:false,depthWrite:false}));
  object.add(border);
  function handle(mesh, mode, axis) {
    mesh.userData = {mode,axis,color:mesh.material.color.clone()};
    mesh.renderOrder=100;
    handles.push(mesh);
    object.add(mesh);
    return mesh;
  }
  handle(new THREE.Mesh(new THREE.SphereGeometry(3,20,12),material(0xffcf58)),'move');
  const shaft = handle(new THREE.Mesh(new THREE.CylinderGeometry(.9,.9,37,12),material(0xffcf58)),'normal');
  shaft.rotation.x=Math.PI/2;
  shaft.position.z=18.5;
  const tip = handle(new THREE.Mesh(new THREE.ConeGeometry(3.3,8,16),material(0xffcf58)),'normal');
  tip.rotation.x=Math.PI/2;
  tip.position.z=41;
  for (const [axis,color] of [[new THREE.Vector3(1,0,0),0xe68558],[new THREE.Vector3(0,1,0),0x63bfa5]]) {
    const ring = handle(new THREE.Mesh(new THREE.TorusGeometry(37,1,8,96),material(color)), 'rotate', axis);
    ring.quaternion.setFromUnitVectors(new THREE.Vector3(0,0,1),axis);
  }
  scene.add(object);
  function sync() {
    object.position.copy(position);
    object.quaternion.setFromUnitVectors(new THREE.Vector3(0,0,1),normal);
    // Fit the visible rectangle to the domain projected onto the current plane.
    const inverse=object.quaternion.clone().invert();
    let width=0,height=0;
    for (const x of [-64,64]) for (const y of [-64,64]) for (const z of [-48,0]) {
      const p=new THREE.Vector3(x,y,z).sub(position).applyQuaternion(inverse);
      width=Math.max(width,Math.abs(p.x)); height=Math.max(height,Math.abs(p.y));
    }
    plane.scale.set(2*width+6,2*height+6,1);
    border.scale.copy(plane.scale);
    object.updateMatrixWorld(true);
  }
  function ray(event) {
    const rect=canvas.getBoundingClientRect();
    pointer.set((event.clientX-rect.left)/rect.width*2-1,-(event.clientY-rect.top)/rect.height*2+1);
    raycaster.setFromCamera(pointer,camera);
    return raycaster.ray;
  }
  function changed() {sync(); onChange();}
  function screen(point) {
    const rect=canvas.getBoundingClientRect(),p=point.clone().project(camera);
    return new THREE.Vector2(rect.left+(p.x+1)*rect.width/2,rect.top+(1-p.y)*rect.height/2);
  }
  function segmentDistance(p,a,b) {
    const delta=b.clone().sub(a);
    const t=THREE.MathUtils.clamp(p.clone().sub(a).dot(delta)/Math.max(delta.lengthSq(),1e-9),0,1);
    return p.distanceTo(a.clone().addScaledVector(delta,t));
  }
  // Pick within a fixed pixel halo, independent of zoom and canvas scaling.
  function pick(event) {
    if (!object.visible) return null;
    const p=new THREE.Vector2(event.clientX,event.clientY);
    const center=handles.find(mesh=>mesh.userData.mode==='move');
    if (p.distanceTo(screen(position))<=12) return {object:center,point:position.clone()};
    let nearest=null,best=9;
    const shaft=handles.find(mesh=>mesh.userData.mode==='normal');
    const end=object.localToWorld(new THREE.Vector3(0,0,45));
    const distance=segmentDistance(p,screen(position),screen(end));
    if (distance<best) {best=distance;nearest={object:shaft,point:end};}
    for (const ring of handles.filter(mesh=>mesh.userData.mode==='rotate')) {
      let previous=ring.localToWorld(new THREE.Vector3(37,0,0));
      for (let i=1;i<=96;i++) {
        const angle=i/96*Math.PI*2;
        const point=ring.localToWorld(new THREE.Vector3(37*Math.cos(angle),37*Math.sin(angle),0));
        const distance=segmentDistance(p,screen(previous),screen(point));
        if (distance<best) {best=distance;nearest={object:ring,point:point.clone()};}
        previous=point;
      }
    }
    return nearest;
  }
  function highlight(mesh) {
    if (hovered===mesh) return;
    hovered=mesh;
    for (const handle of handles) handle.material.color.copy(handle.userData.color);
    if (mesh) mesh.material.color.set(0xffffff);
    onChange();
  }
  canvas.addEventListener('pointerdown',event => {
    if (!object.visible || event.button!==0) return;
    ray(event);
    const hit=pick(event);
    if (!hit) return;
    const {mode,axis}=hit.object.userData;
    const direction=mode==='rotate' ? axis.clone().applyQuaternion(object.quaternion) : camera.getWorldDirection(new THREE.Vector3());
    const interactionPlane=new THREE.Plane().setFromNormalAndCoplanarPoint(direction,position);
    const start=mode==='rotate' ? hit.point.clone() : raycaster.ray.intersectPlane(interactionPlane,new THREE.Vector3());
    if (!start) return;
    drag={mode,axis:direction,interactionPlane,start:start.clone(),position:position.clone(),normal:normal.clone()};
    drag.x=event.clientX; drag.y=event.clientY;
    if (mode==='rotate') {
      const radius=start.clone().sub(position).projectOnPlane(direction).normalize().multiplyScalar(37);
      const tangent=direction.clone().cross(radius);
      drag.screen=screen(position.clone().add(radius).add(tangent)).sub(screen(position.clone().add(radius)));
    }
    if (mode==='normal') {
      const rect=canvas.getBoundingClientRect();
      const a=position.clone().project(camera),b=position.clone().addScaledVector(normal,40).project(camera);
      drag.screen=new THREE.Vector2((b.x-a.x)*rect.width/2,-(b.y-a.y)*rect.height/2);
    }
    canvas.setPointerCapture(event.pointerId);
    canvas.style.cursor='grabbing';
    event.stopImmediatePropagation();
    event.preventDefault();
  },true);
  canvas.addEventListener('pointermove',event => {
    if (!drag) {
      const hit=pick(event);
      canvas.style.cursor=hit ? (hit.object.userData.mode==='rotate' ? 'crosshair' : 'move') : '';
      highlight(hit?.object ?? null);
      return;
    }
    const current=ray(event).intersectPlane(drag.interactionPlane,new THREE.Vector3());
    if (current || drag.mode==='rotate') {
      if (drag.mode==='rotate') {
        const delta=new THREE.Vector2(event.clientX-drag.x,event.clientY-drag.y);
        const angle=drag.screen.lengthSq()>16 ? delta.dot(drag.screen)/drag.screen.lengthSq() : delta.x*.01;
        normal.copy(drag.normal).applyAxisAngle(drag.axis,angle*sensitivity).normalize();
      } else if (drag.mode==='normal') {
        const delta=new THREE.Vector2(event.clientX-drag.x,event.clientY-drag.y);
        const distance=drag.screen.lengthSq()>4 ? delta.dot(drag.screen)/drag.screen.lengthSq()*40 : -delta.y*.4;
        position.copy(drag.position).addScaledVector(drag.normal,THREE.MathUtils.clamp(distance*sensitivity,-180,180));
      } else {
        position.copy(drag.position).add(current.sub(drag.start).multiplyScalar(sensitivity));
      }
      changed();
    }
    event.stopImmediatePropagation();
    event.preventDefault();
  },true);
  function release(event) {
    if (!drag) return;
    drag=null;
    canvas.style.cursor='';
    highlight(null);
    if (canvas.hasPointerCapture(event.pointerId)) canvas.releasePointerCapture(event.pointerId);
    event.stopImmediatePropagation();
  }
  for (const name of ['pointerup','pointercancel','lostpointercapture']) canvas.addEventListener(name,release,true);
  sync();
  return {object,normal,position,get dragging() {return !!drag;},
    flip() {normal.negate(); changed();},
    reset() {normal.set(0,1,0); position.set(0,0,-24); changed();}};
}
