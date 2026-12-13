"""Measure garment/hair surface contact across the existing dialogue motion.
Read-only diagnostic; contact counts are not penetration depth.
"""
import bpy,json
import numpy as np
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
s=bpy.context.scene;out=Path("output");out.mkdir(exist_ok=True)
source=json.loads(Path("previous/report.json").read_text())
assert source["diagnostic_pass"]
def update(f):
    s.frame_set(f);bpy.context.view_layer.update()
def geom(o):
    e=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=e.to_mesh()
    try:
        m.calc_loop_triangles()
        p=np.array([tuple(e.matrix_world@v.co) for v in m.vertices])
        t=np.array([tuple(x.vertices) for x in m.loop_triangles],dtype=np.int64)
        assert len(p) and len(t) and np.isfinite(p).all()
        return p,t
    finally:e.to_mesh_clear()
def tree(p,t):
    return BVHTree.FromPolygons([Vector(v) for v in p],t.tolist(),all_triangles=True,epsilon=0)
def edges(t):
    return np.unique(np.sort(np.concatenate((t[:,[0,1]],t[:,[1,2]],t[:,[0,2]])),axis=1),axis=0)
roles={"Alex":("short01","male_casualsuit01"),"Emma":("long01","female_casualsuit01")}
report={"diagnostic_pass":False,"visual_acceptance":False,"collision_acceptance":False,"production_rig":False,"characters":{}}
review={1,185}
for role,names in roles.items():
    body=bpy.data.objects[role]
    rig=next(m.object for m in body.modifiers if m.type=="ARMATURE")
    assets=[bpy.data.objects[role+"."+n] for n in names]
    assert all(not o.hide_render and any(m.type=="ARMATURE" and m.object==rig for m in o.modifiers) for o in assets)
    update(1)
    refs={};samples={o.name:[] for o in assets};hist={};max_motion={}
    for o in assets:
        p,t=geom(o);e=edges(t);l=np.linalg.norm(p[e[:,0]]-p[e[:,1]],axis=1)
        refs[o.name]=(p,t,e,l)
        hist[o.name]=np.zeros(len(t),dtype=np.int64)
        max_motion[o.name]=0.
    for f in range(1,186):
        update(f);bp,bt=geom(body);bb=tree(bp,bt)
        for o in assets:
            p,t=geom(o);ref,rt,e,l=refs[o.name]
            assert np.array_equal(t,rt) and p.shape==ref.shape
            pairs=tree(p,t).overlap(bb)
            affected=np.unique([i for i,j in pairs]).astype(np.int64)
            hist[o.name][affected]+=1
            length=np.linalg.norm(p[e[:,0]]-p[e[:,1]],axis=1)
            valid=l>1e-5
            assert valid.any()
            ratio=length[valid]/l[valid]
            max_motion[o.name]=max(max_motion[o.name],float(np.linalg.norm(p-ref,axis=1).max()))
            samples[o.name].append({"frame":f,"pairs":len(pairs),"asset_triangles":len(affected),"edge_ratio_p95":float(np.percentile(ratio,95)),"edge_ratio_max":float(ratio.max()),"edge_ratio_min":float(ratio.min())})
    rows={}
    for o in assets:
        a=samples[o.name];peak=max(a,key=lambda r:r["pairs"]);review.add(peak["frame"])
        counts=hist[o.name];top=np.argsort(-counts,kind="stable")[:20]
        rows[o.name]={"vertices":len(refs[o.name][0]),"triangles":len(counts),"total_pairs":sum(r["pairs"] for r in a),"peak_pairs":peak["pairs"],"peak_frame":peak["frame"],"frames_with_contacts":sum(r["pairs"]>0 for r in a),"baseline_frame1_pairs":a[0]["pairs"],"persistent_triangles":int(np.sum(counts==185)),"max_motion":max_motion[o.name],"max_edge_ratio":max(r["edge_ratio_max"] for r in a),"worst_persistent_triangles":[{"triangle":int(i),"frames":int(counts[i])} for i in top if counts[i]>0],"samples":a}
    report["characters"][role]=rows
    print("GARMENT_HAIR_ROLE",role,json.dumps({n:{k:v for k,v in r.items() if k!="samples"} for n,r in rows.items()}))
report["diagnostic_pass"]=True
report["limitations"]="Visible evaluated body versus official hair and clothing only; triangle contact may be intentional and is not signed penetration. Frame 1 is a reference, not a matched no-motion control. No source mesh, action or weights modified. Visual review required."
(out/"report.json").write_text(json.dumps(report,indent=2))
s.render.engine="CYCLES";s.cycles.device="CPU";s.cycles.samples=24;s.cycles.use_denoising=True
s.render.resolution_x=1280;s.render.resolution_y=720;s.render.resolution_percentage=100
s.render.image_settings.file_format="PNG"
for f in sorted(review):
    update(f);s.render.filepath=str(out/f"asset-review-{f:03d}.png");bpy.ops.render.render(write_still=True)
print("GARMENT_HAIR_REVIEW_FRAMES",json.dumps(sorted(review)))
