import json, math
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
out=Path("v6-cloth");out.mkdir(exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(Path("v5-input/v5-shell.blend").resolve()))
scene=bpy.context.scene
obj=bpy.data.objects["SOMA"]
cloth=bpy.data.objects["V5 corrected shell"]
assert cloth.data.shape_keys is not None
def geometry(o):
    ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    m=ev.to_mesh()
    try:
        m.calc_loop_triangles()
        return [ev.matrix_world@v.co for v in m.vertices],[tuple(p.vertices) for p in m.loop_triangles]
    finally: ev.to_mesh_clear()
from collections import Counter
rows=[]; reference=None
for t in range(1,62):
    scene.frame_set(t);bpy.context.view_layer.update()
    bv,bt=geometry(obj);cv,ct=geometry(cloth)
    assert len(cv)==1527 and len(ct)==2866
    b=BVHTree.FromPolygons(bv,bt,all_triangles=True,epsilon=0)
    c=BVHTree.FromPolygons(cv,ct,all_triangles=True,epsilon=0)
    cross=b.overlap(c)
    assert not cross,(t,len(cross))
    self_pairs={(i,j) for i,j in c.overlap(c) if i<j and not set(ct[i]).intersection(ct[j])}
    signed=[]
    for v in cv:
        p,n,_,d=b.find_nearest(v)
        signed.append((v-p).dot(n))
    edges=Counter(tuple(sorted((f[i],f[(i+1)%3]))) for f in ct for i in range(3))
    lengths=np.array([(cv[i]-cv[j]).length for i,j in sorted(edges)])
    assert np.isfinite(lengths).all() and min(lengths)>0
    if reference is None:reference=lengths.copy()
    strain=np.abs(lengths/reference-1)
    rows.append(dict(frame=t,body_overlap=len(cross),self_overlap=len(self_pairs),negative_signed_proxy=sum(x<-.0001 for x in signed),min_signed_proxy=min(signed),boundary_edges=sum(n==1 for n in edges.values()),nonmanifold_edges=sum(n>2 for n in edges.values()),strain_p99=float(np.quantile(strain,.99)),strain_max=float(strain.max())))
assert len(rows)==61
(out/"audit.json").write_text(json.dumps(dict(frames=rows,visual_acceptance=False,collision_acceptance=False,cloth_simulation=False,method="nonadjacent BVH self overlap, local signed nearest-face proxy, edge strain relative to frame 1"),indent=2))
print("maxima",json.dumps({k:max(r[k] for r in rows) for k in rows[0] if k!="frame"}))
