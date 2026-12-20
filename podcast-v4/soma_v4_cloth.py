import json, math
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
out=Path("v4-cloth");out.mkdir(exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(Path("v1-input/v1-shell.blend").resolve()))
scene=bpy.context.scene
obj=bpy.data.objects["SOMA"]
cloth=bpy.data.objects["V1 experimental shell"]
assert cloth.modifiers[0].is_bound
def geometry(o):
    ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    m=ev.to_mesh()
    try:
        m.calc_loop_triangles()
        return [ev.matrix_world@v.co for v in m.vertices],[tuple(p.vertices) for p in m.loop_triangles]
    finally: ev.to_mesh_clear()
# Local correction only; nearest-face signed distance is a proxy, not a watertight test.
variants=[("baseline",0.,0),("local_002",.002,1),("local_004",.004,1),("local_008",.008,1),("iterative_004",.004,3)]
rows=[]
for t in range(1,62):
    scene.frame_set(t);bpy.context.view_layer.update()
    bv,bt=geometry(obj);cv,ct=geometry(cloth)
    b=BVHTree.FromPolygons(bv,bt,all_triangles=True,epsilon=0)
    assert len(cv)==1527 and len(ct)==2866
    for name,margin,iterations in variants:
        points=[v.copy() for v in cv]
        for _ in range(iterations):
            for i,v in enumerate(points):
                p,n,_,dist=b.find_nearest(v)
                assert p is not None
                signed=(v-p).dot(n)
                if signed<margin and dist<.04:
                    points[i]=v+n*min(.015,margin-signed)
        tree=BVHTree.FromPolygons(points,ct,all_triangles=True,epsilon=0)
        pairs=b.overlap(tree)
        distances=[b.find_nearest(v)[3] for v in points]
        shifts=[(a-z).length for a,z in zip(points,cv)]
        assert all(math.isfinite(x) for v in points for x in v)
        rows.append(dict(frame=t,variant=name,overlap_pairs=len(pairs),intersecting_triangles=len({j for i,j in pairs}),mean_distance=sum(distances)/len(distances),max_shift=max(shifts),mean_shift=sum(shifts)/len(shifts)))
assert len(rows)==305
assert all(r["overlap_pairs"]==134 for r in rows if r["variant"]=="baseline")
summary=[]
for name,_,_ in variants:
    g=[r for r in rows if r["variant"]==name]
    summary.append(dict(variant=name,mean=sum(r["overlap_pairs"] for r in g)/61,peak=max(r["overlap_pairs"] for r in g),max_shift=max(r["max_shift"] for r in g),mean_distance=sum(r["mean_distance"] for r in g)/61))
(out/"audit.json").write_text(json.dumps(dict(frames=rows,summary=summary,visual_acceptance=False,collision_acceptance=False,cloth_simulation=False),indent=2))
print(json.dumps(summary))
