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
# Dynamic programming over 11 amplitudes along the verified combined offset.
# A state is feasible only when neither contact count exceeds its own baseline.
# Limit adjacent amplitude changes to 0.1 (0.0001414 scene units/frame).
direction=np.array([-.001,0,.001])
levels=np.linspace(0,1,11)
costs=[];metrics=[]
for f in range(1,186):
    p,t,bb,tb,base_tongue,base_body=frames[f]
    row=[];scores=[]
    for a in levels:
        q=p.copy();q[ids]+=a*direction
        db=tree(q,t)
        b=len(db.overlap(bb));u=len(db.overlap(tb))
        feasible=b<=base_body and u<=base_tongue
        row.append({"body":b,"tongue":u,"feasible":feasible})
        scores.append(b+u*.01 if feasible else float("inf"))
    assert row[0]["feasible"]
    metrics.append(row);costs.append(scores)
dp=np.full((185,11),np.inf);prev=np.full((185,11),-1,dtype=int)
dp[0,0]=costs[0][0]
for f in range(1,185):
    for j in range(11):
        if not np.isfinite(costs[f][j]):continue
        for k in range(max(0,j-1),min(11,j+2)):
            score=dp[f-1,k]+costs[f][j]+.25*abs(j-k)
            if score<dp[f,j]:
                dp[f,j]=score;prev[f,j]=k
assert np.isfinite(dp[-1,0])
path=[0]
for f in range(184,0,-1):
    path.append(int(prev[f,path[-1]]))
path.reverse()
assert path[0]==path[-1]==0 and all(0<=j<11 for j in path)
assert max(abs(a-b) for a,b in zip(path,path[1:]))<=1
rows=[]
for f,j in enumerate(path,1):
    r=metrics[f-1][j]
    assert r["feasible"]
    rows.append({"frame":f,"amplitude":float(levels[j]),"offset":(levels[j]*direction).tolist(),"body":r["body"],"tongue":r["tongue"]})
baseline={"body_total":sum(x[5] for x in frames.values()),"tongue_total":sum(x[4] for x in frames.values())}
assert baseline=={"body_total":1938,"tongue_total":41971}
result={"body_total":sum(r["body"] for r in rows),"tongue_total":sum(r["tongue"] for r in rows),"body_peak":max(r["body"] for r in rows),"tongue_peak":max(r["tongue"] for r in rows),"frames_worse":0,"active_frames":sum(j>0 for j in path),"max_step":max(np.linalg.norm(np.array(a["offset"])-np.array(b["offset"])) for a,b in zip(rows,rows[1:]))}
assert result["body_total"]<=baseline["body_total"] and result["tongue_total"]<=baseline["tongue_total"]
report={"diagnostic_pass":True,"visual_acceptance":False,"collision_acceptance":False,"applied_to_rig":False,"baseline":baseline,"result":result,"candidate_improves":result["body_total"]<baseline["body_total"],"affected_islands":[int(i) for i in affected],"frames":rows,"limitations":"Discrete world-space translation hypothesis; integer-frame overlap counts only; no subframe, acceleration, tooth-to-tooth alignment or anatomical validation. No mesh or action modifications."}
(out/"report.json").write_text(json.dumps(report,indent=2))
print("EMMA_DYNAMIC_CONTACT",json.dumps({k:v for k,v in report.items() if k!="frames"}))
