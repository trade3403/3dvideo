"""Localize Emma body/teeth overlap by rigid island and test translations.
Only evaluated vertex arrays are modified; no source mesh or action is changed.
"""
import bpy
import numpy as np
import json
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
out=Path("output");out.mkdir(exist_ok=True)
s=bpy.context.scene
source=json.loads(Path("previous/report.json").read_text())
assert source["diagnostic_pass"] is True
for role,expected in (("Alex",40239),("Emma",41971)):
    r=source["characters"][role]
    assert r["total_pairs"]<=expected*1.01 and r["body_max"]==0
    assert r["geometry_error"]<1e-5 and r["source_animation_drift"]<1e-5
print("VERIFIED_TONGUE_REPORT",json.dumps({r:{k:v for k,v in x.items() if k!="samples"} for r,x in source["characters"].items()}))
def geom(o,dg):
    e=o.evaluated_get(dg);m=e.to_mesh()
    try:
        m.calc_loop_triangles()
        p=np.array([tuple(e.matrix_world@v.co) for v in m.vertices])
        t=[tuple(x.vertices) for x in m.loop_triangles]
        assert len(p) and t and np.isfinite(p).all()
        return p,t
    finally:e.to_mesh_clear()
def tree(p,t):
    return BVHTree.FromPolygons([Vector(v) for v in p],t,all_triangles=True,epsilon=0)
body=bpy.data.objects["Emma"]
teeth=bpy.data.objects["Emma.teeth_rigid"]
tongue=bpy.data.objects["Emma.tongue_clearance_baked"]
# Identify independent tooth islands from source topology; the armature
# changes positions but not vertex ordering or connectivity.
adj=[[] for _ in teeth.data.vertices]
for e in teeth.data.edges:
    a,b=e.vertices;adj[a].append(b);adj[b].append(a)
labels=np.full(len(adj),-1,dtype=np.int64);groups=[]
for i in range(len(adj)):
    if labels[i]>=0:continue
    label=len(groups);stack=[i];labels[i]=label;ids=[]
    while stack:
        a=stack.pop();ids.append(a)
        for b in adj[a]:
            if labels[b]<0:labels[b]=label;stack.append(b)
    groups.append(np.array(ids,dtype=np.int64))
assert len(groups)==33
samples=[];frames={};counts=np.zeros(len(groups),dtype=np.int64);peaks=np.zeros(len(groups),dtype=np.int64)
for f in range(1,186):
    s.frame_set(f);bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get()
    p,t=geom(teeth,dg);b,bt=geom(body,dg);u,ut=geom(tongue,dg)
    assert len(p)==len(labels)
    tri_label=np.array([labels[x[0]] for x in t])
    assert all(all(labels[v]==tri_label[i] for v in x) for i,x in enumerate(t))
    bb=tree(b,bt);tb=tree(u,ut);db=tree(p,t)
    pairs=db.overlap(bb)
    per=np.bincount([tri_label[i] for i,j in pairs],minlength=len(groups))
    counts+=per;peaks=np.maximum(peaks,per)
    frames[f]=(p,t,bb,tb,len(db.overlap(tb)),len(pairs))
    samples.append({"frame":f,"body_teeth":len(pairs),"per_island":per.tolist()})
assert max(x["body_teeth"] for x in samples)==59
assert sum(x["body_teeth"]>0 for x in samples)==185
affected=np.where(counts>0)[0]
assert len(affected)>0
# Test a common rigid offset only on overlapping islands. This preserves
# each island edge length but may alter inter-tooth alignment.
ids=np.concatenate([groups[i] for i in affected])
# Refine around the favorable +Z region with bounded combined offsets.
offsets=[(0.,0.,0.),(-.001,0.,0.)]
for x in (-.001,-.0005,0.,.0005):
    for y in (-.0005,0.,.0005,.001):
        for z in (.0005,.001,.0015,.002):
            v=(x,y,z)
            if np.linalg.norm(v)<=.003:offsets.append(v)
rows=[]
for offset in offsets:
    total=0;peak=0;ttotal=0;tpeak=0;worse=0
    for f,(p,t,bb,tb,base_tongue,base_body) in frames.items():
        q=p.copy();q[ids]+=np.array(offset)
        db=tree(q,t)
        a=len(db.overlap(bb));b=len(db.overlap(tb))
        total+=a;peak=max(peak,a);ttotal+=b;tpeak=max(tpeak,b)
        worse+=int(a>base_body or b>base_tongue)
    rows.append({"offset":offset,"body_total":total,"body_peak":peak,"tongue_total":ttotal,"tongue_peak":tpeak,"frames_worse":worse})
base=rows[0]
eligible=[r for r in rows[1:] if r["body_total"]<base["body_total"] and r["body_peak"]<=base["body_peak"] and r["tongue_total"]<=base["tongue_total"] and r["tongue_peak"]<=base["tongue_peak"]]
best=min(eligible,key=lambda r:(r["body_total"],r["frames_worse"],np.linalg.norm(r["offset"]))) if eligible else None
strict=[r for r in eligible if r["frames_worse"]==0]
strict_best=min(strict,key=lambda r:(r["body_total"],np.linalg.norm(r["offset"]))) if strict else None
report={"diagnostic_pass":True,"visual_acceptance":False,"collision_acceptance":False,"applied_to_rig":False,"frames":185,"affected_islands":[{"id":int(i),"vertices":len(groups[i]),"total":int(counts[i]),"peak":int(peaks[i])} for i in affected],"baseline":base,"options":rows,"candidate":best,"strict_candidate":strict_best,"samples":samples,"limitations":"Surface triangle overlap, not penetration depth. Common world translation of affected islands only; relative alignment and tooth-to-tooth collision not tested; no production change."}
(out/"report.json").write_text(json.dumps(report,indent=2))
print("EMMA_TEETH_COMBINED",json.dumps({k:v for k,v in report.items() if k!="samples"}))
