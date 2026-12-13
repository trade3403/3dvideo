"""Bounded tongue clearance sweep; no production model edits."""
import bpy
import numpy as np
import json
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
out=Path("output");out.mkdir(exist_ok=True)
scene=bpy.context.scene
def mesh(obj,dg):
    ev=obj.evaluated_get(dg);m=ev.to_mesh()
    try:
        m.calc_loop_triangles()
        p=np.array([tuple(ev.matrix_world@v.co) for v in m.vertices])
        t=[tuple(x.vertices) for x in m.loop_triangles]
        assert len(p) and t and np.isfinite(p).all()
        return p,t
    finally:ev.to_mesh_clear()
def tree(p,t):
    return BVHTree.FromPolygons([Vector(v) for v in p],t,all_triangles=True,epsilon=0)
# World-space evaluated geometry only. Centered scaling and bounded posterior
# displacement are hypothetical tests, not applied to the rig or source keys.
candidates=[(1.,0.),(.95,0.),(.9,0.),(.85,0.),(.95,.002),(.9,.002),(.85,.002),(.9,.004),(.85,.004)]
report={"diagnostic_pass":False,"visual_acceptance":False,"collision_acceptance":False,"applied_to_rig":False,"characters":{}}
for role in ("Alex","Emma"):
    body=bpy.data.objects[role]
    teeth=bpy.data.objects[role+".teeth_rigid"]
    tongue=bpy.data.objects[role+".tongue01"]
    rows=[{"scale":scale,"posterior_offset":offset,"samples":[]} for scale,offset in candidates]
    for f in range(1,186):
        scene.frame_set(f);bpy.context.view_layer.update()
        dg=bpy.context.evaluated_depsgraph_get()
        p,t=mesh(tongue,dg);q,u=mesh(teeth,dg);b,v=mesh(body,dg)
        dt=tree(q,u);bt=tree(b,v)
        # Character faces toward -Y in the fixture. Check orientation from
        # head-front geometry and preserve Z and X translation.
        center=p.mean(axis=0)
        for row in rows:
            moved=center+(p-center)*row["scale"]+np.array([0,row["posterior_offset"],0])
            tt=tree(moved,t)
            pairs=dt.overlap(tt);bp=bt.overlap(tt)
            row["samples"].append({"frame":f,"teeth_tongue":len(pairs),"body_tongue":len(bp),
                                   "max_displacement":float(np.linalg.norm(moved-p,axis=1).max())})
    for row in rows:
        samples=row["samples"]
        assert len(samples)==185
        row.update({"total_teeth_pairs":sum(x["teeth_tongue"] for x in samples),
                    "max_teeth_pairs":max(x["teeth_tongue"] for x in samples),
                    "max_body_pairs":max(x["body_tongue"] for x in samples),
                    "max_displacement":max(x["max_displacement"] for x in samples)})
    baseline=rows[0]
    assert baseline["max_teeth_pairs"]==({"Alex":860,"Emma":880}[role]),(role,baseline["max_teeth_pairs"])
    assert baseline["max_body_pairs"]==0
    eligible=[r for r in rows[1:] if r["max_body_pairs"]==0 and r["max_displacement"]<=.008
              and r["max_teeth_pairs"]<=baseline["max_teeth_pairs"]
              and r["total_teeth_pairs"]<baseline["total_teeth_pairs"]]
    best=min(eligible,key=lambda r:(r["total_teeth_pairs"],r["max_displacement"])) if eligible else None
    report["characters"][role]={"candidates":rows,"candidate":{k:v for k,v in best.items() if k!="samples"} if best else None}
report["diagnostic_pass"]=True
report["limitations"]="World-space hypothetical tongue scaling and +Y shift only; not signed penetration depth, not jaw-local rig correction; no claim of clearance, speech or anatomical acceptance. Emma body-teeth remains unresolved."
(out/"report.json").write_text(json.dumps(report,indent=2))
print("TONGUE_SWEEP_SUMMARY",json.dumps({r:{"candidate":v["candidate"],"options":[{k:x for k,x in row.items() if k!="samples"} for row in v["candidates"]]} for r,v in report["characters"].items()}))
