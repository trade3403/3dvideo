import json, math
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
out=Path("v3-cloth");out.mkdir(exist_ok=True)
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
# Evaluate post-bind normal offsets without changing the saved source garment.
rows=[]
for t in range(1,62):
    scene.frame_set(t);bpy.context.view_layer.update()
    bv,bt=geometry(obj);cv,ct=geometry(cloth)
    b=BVHTree.FromPolygons(bv,bt,all_triangles=True,epsilon=0)
    ev=cloth.evaluated_get(bpy.context.evaluated_depsgraph_get())
    m=ev.to_mesh()
    try:
        normals=[(ev.matrix_world.to_3x3().inverted().transposed()@v.normal).normalized() for v in m.vertices]
    finally:ev.to_mesh_clear()
    for offset in (0.,.002,.004,.008,.012,.016):
        points=[v+n*offset for v,n in zip(cv,normals)]
        tree=BVHTree.FromPolygons(points,ct,all_triangles=True,epsilon=0)
        pairs=b.overlap(tree)
        distances=[b.find_nearest(v)[3] for v in points]
        rows.append(dict(frame=t,offset=offset,overlap_pairs=len(pairs),intersecting_triangles=len({j for i,j in pairs}),mean_distance=sum(distances)/len(distances)))
assert len(rows)==366
assert all(r["overlap_pairs"]==134 for r in rows if r["offset"]==0)
summary=[]
for offset in (0.,.002,.004,.008,.012,.016):
    group=[r for r in rows if r["offset"]==offset]
    summary.append(dict(offset=offset,mean=sum(r["overlap_pairs"] for r in group)/61,peak=max(r["overlap_pairs"] for r in group),mean_distance=sum(r["mean_distance"] for r in group)/61))
(out/"audit.json").write_text(json.dumps(dict(frames=rows,summary=summary,visual_acceptance=False,collision_acceptance=False,cloth_simulation=False),indent=2))
print(json.dumps(summary))
