// Intersect each original brick with an arbitrary plane, retaining region colors.
export function sectionSurface(cells, normal, constant) {
  const points = [], faces = [], epsilon = 1e-7;
  const dot = (a,b) => a.reduce((sum,value,i) => sum+value*b[i],0);
  const cross = (a,b) => [a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
  const u = cross(normal,Math.abs(normal[2]) < .9 ? [0,0,1] : [0,1,0]);
  const length = Math.hypot(...u);
  for (let i=0;i<3;i++) u[i]/=length;
  const v = cross(normal,u);
  const edges = [[0,1],[1,2],[2,3],[3,0],[4,5],[5,6],[6,7],[7,4],[0,4],[1,5],[2,6],[3,7]];
  for (const [x0,x1,y0,y1,z0,z1] of cells) {
    const corners = [[x0,y0,z0],[x1,y0,z0],[x1,y1,z0],[x0,y1,z0],
      [x0,y0,z1],[x1,y0,z1],[x1,y1,z1],[x0,y1,z1]];
    const distances = corners.map(point => dot(normal,point)+constant);
    // A coincident cell face belongs only to the cell on the retained side.
    if (Math.min(...distances)>epsilon || Math.max(...distances)<=epsilon) continue;
    const polygon = [];
    function add(point) {
      if (!polygon.some(p => Math.hypot(...p.map((value,i) => value-point[i]))<epsilon)) polygon.push(point);
    }
    for (const [a,b] of edges) {
      if (Math.abs(distances[a])<epsilon) add(corners[a]);
      if (distances[a]*distances[b]<0) {
        const t = distances[a]/(distances[a]-distances[b]);
        add(corners[a].map((value,i) => value+t*(corners[b][i]-value)));
      }
    }
    if (polygon.length<3) continue;
    const center = [0,1,2].map(i => polygon.reduce((sum,p) => sum+p[i],0)/polygon.length);
    const angle = p => {
      const delta = p.map((value,i) => value-center[i]);
      return Math.atan2(dot(delta,v),dot(delta,u));
    };
    polygon.sort((a,b) => angle(a)-angle(b));
    faces.push(polygon.map((_,i) => points.length+i));
    points.push(...polygon);
  }
  return {points,faces};
}
