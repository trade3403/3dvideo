import json, math
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
out=Path("v8-cloth");out.mkdir(exist_ok=True)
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
variants=[("baseline",0,0.),("smooth_5",5,.35),("smooth_8",8,.35),("smooth_12",12,.35),("smooth_8_fast",8,.5),("smooth_12_fast",12,.5)]
rows=[]; refs={}
for t in range(1,62):
    scene.frame_set(t);bpy.context.view_layer.update()
    bv,bt=geometry(obj);cv,ct=geometry(cloth)
    b=BVHTree.FromPolygons(bv,bt,all_triangles=True,epsilon=0)
    edges=Counter(tuple(sorted((f[i],f[(i+1)%3]))) for f in ct for i in range(3))
    adj=[set() for _ in cv]
    for i,j in edges:adj[i].add(j);adj[j].add(i)
    for name,iters,alpha in variants:
        points=[v.copy() for v in cv]
        for _ in range(iters):
            new=[]
            for i,v in enumerate(points):
                avg=sum((points[j] for j in sorted(adj[i])),Vector((0,0,0)))/len(adj[i])
                q=v+(avg-v)*alpha
                p,n,_,d=b.find_nearest(q)
                signed=(q-p).dot(n)
                if signed<.002:q+=n*(.002-signed)
                new.append(q)
            points=new
        c=BVHTree.FromPolygons(points,ct,all_triangles=True,epsilon=0)
        cross=b.overlap(c)
        self_pairs={(i,j) for i,j in c.overlap(c) if i<j and not set(ct[i]).intersection(ct[j])}
        lengths=np.array([(points[i]-points[j]).length for i,j in sorted(edges)])
        assert np.isfinite(lengths).all() and min(lengths)>0
        if t==1:refs[name]=lengths.copy()
        strain=np.abs(lengths/refs[name]-1)
        rows.append(dict(frame=t,variant=name,body_overlap=len(cross),self_overlap=len(self_pairs),strain_p99=float(np.quantile(strain,.99)),strain_max=float(strain.max()),max_shift=max((a-z).length for a,z in zip(points,cv))))
assert len(rows)==366
base=[r for r in rows if r["variant"]=="baseline"]
assert max(r["body_overlap"] for r in base)==0 and max(r["self_overlap"] for r in base)==88
summary=[]
for name,_,_ in variants:
    g=[r for r in rows if r["variant"]==name]
    summary.append(dict(variant=name,mean_self=sum(r["self_overlap"] for r in g)/61,**{k:max(r[k] for r in g) for k in ("body_overlap","self_overlap","strain_p99","strain_max","max_shift")}))
ref=next(r for r in summary if r["variant"]=="smooth_5")
assert ref["body_overlap"]==0 and ref["self_overlap"]==69
eligible=[r for r in summary if r["variant"]!="baseline" and r["body_overlap"]==0 and r["max_shift"]<=.04 and r["strain_p99"]<=ref["strain_p99"]+1e-8 and r["strain_max"]<=ref["strain_max"]+1e-8 and r["self_overlap"]<=ref["self_overlap"]]
assert eligible
selected=min(eligible,key=lambda r:(r["mean_self"],r["self_overlap"],r["max_shift"]))
print("selected",json.dumps(selected))
(out/"audit.json").write_text(json.dumps(dict(frames=rows,summary=summary,selected=selected,displacement_cap=.04,visual_acceptance=False,collision_acceptance=False,cloth_simulation=False),indent=2))
print(json.dumps(summary))
