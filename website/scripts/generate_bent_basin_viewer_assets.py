"""Generate documentation-only surface meshes; never execute or modify examples.

Grid coordinates follow rotated_two_pile_bent.py and basin.py. Only exposed
quadrilateral faces are exported; the basin is classified by whole-cell centers.
The basin preview shows the physical domain, as do the existing static figures.
"""
import argparse
import json
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[1] / 'docs/assets/examples'


def linspace(a, b, n):
    return [round(a + (b - a) * i / n, 8) for i in range(n + 1)]


def skin(cells):
    faces = {}
    for x0, x1, y0, y1, z0, z1 in cells:
        p = [(x0,y0,z0), (x1,y0,z0), (x1,y1,z0), (x0,y1,z0),
             (x0,y0,z1), (x1,y0,z1), (x1,y1,z1), (x0,y1,z1)]
        for ids in [(0,3,2,1), (4,5,6,7), (0,1,5,4), (1,2,6,5), (2,3,7,6), (3,0,4,7)]:
            face = tuple(p[i] for i in ids)
            key = tuple(sorted(face))
            if key in faces:
                del faces[key]
            else:
                faces[key] = face
    points, indices, output = [], {}, []
    for face in faces.values():
        row = []
        for point in face:
            if point not in indices:
                indices[point] = len(points)
                points.append(point)
            row.append(indices[point])
        output.append(row)
    return dict(points=points, faces=output, count=len(cells))


def grid(xs, ys, zs):
    return [(x0,x1,y0,y1,z0,z1) for x0,x1 in zip(xs,xs[1:])
            for y0,y1 in zip(ys,ys[1:]) for z0,z1 in zip(zs,zs[1:])]


def part(label, color, bricks, **options):
    return dict(label=label, color=color, whole=skin(bricks),
                cut=skin([c for c in bricks if c[2] >= 0]), **options)


def bent():
    zs = linspace(-28,-14.3,7)[:-1] + linspace(-14.3,-1,13)[:-1] + [-1,0]
    cells = grid(linspace(-15,15,30), linspace(-15,15,30), zs)
    assert len(cells) == 18900
    cap = grid(linspace(-5.72,5.72,11), linspace(-3.12,3.12,6), linspace(3.9,7.28,3))
    pile_z = linspace(-14.3,-1,13)[:-1] + [-1] + linspace(0,3.9,6)[:-1] + linspace(3.9,5.6,2)
    beams = [[[x,0,a],[x,0,b]] for x in [-3.809,3.809] for a,b in zip(pile_z,pile_z[1:])]
    assert len(beams) == 44
    return dict(kind='bent', target=[0,0,-10], radius=26,
                parts=[part('Soil','#c59652',cells), part('Cap','#8c949c',cap, structure=True)],
                beams=beams, pileRadius=.4953)


def basin():
    layers = [[] for _ in range(6)]
    bowl = []
    for c in grid(linspace(-64,64,32),linspace(-64,64,32),linspace(-48,0,12)):
        x,y,z = (c[0]+c[1])/2, (c[2]+c[3])/2, (c[4]+c[5])/2
        if x*x + y*y + (z-70)**2 <= 85**2:
            bowl.append(c)
        else:
            layers[min(5,int(-z//8))].append(c)
    assert len(bowl) + sum(map(len,layers)) == 12288
    colors = ['#c8b76b','#98bca3','#6eaaa7','#56899c','#486d88','#625e7b']
    return dict(kind='basin', target=[0,0,-24], radius=94,
                parts=[part('Basin','#b45838',bowl,cells=bowl)] +
                      [part(f'Layer {i+1}',color,cells,cells=cells) for i,(color,cells) in enumerate(zip(colors,layers))])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    for folder, data in [('rotated-two-pile-bent',bent()),('basin',basin())]:
        path = ASSETS / folder / 'mesh.json'
        content = json.dumps(data, separators=(',', ':'), allow_nan=False) + '\n'
        if args.check:
            assert path.read_text() == content, f'Stale viewer mesh: {path}'
        else:
            path.write_text(content)
        print(folder, [(p['label'],p['whole']['count']) for p in data['parts']])


if __name__ == '__main__':
    main()
