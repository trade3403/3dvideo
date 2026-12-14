"""Read-only tooth island identity and bounded rigid lower-row trial.
A geometric row assignment is not a clinical or asset-author anatomy label.
No mesh/action edits; do not convert a feasibility result into render permission.
"""
import bpy,json,hashlib,itertools
import numpy as np
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
out=Path("output");out.mkdir(exist_ok=True)
def digest(p):
    with open(p,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
prior=Path("previous/story30-clearance-candidate.blend")
src=json.loads(Path("previous/report.json").read_text())
gap=json.loads(Path("gap/report.json").read_text())
timeline=json.loads(Path("story/timeline.json").read_text())
assert src["story_id"]==gap["story_id"]==timeline["story_id"]=="small_steps_trio_030"
assert src["diagnostic_pass"] and src["oral_gate_pass"] and src["cross_gate_pass"]
assert gap["diagnostic_pass"] and gap["historical_oral_gate_pass"] and not gap["inter_island_zero_surface_overlap"]
assert not src["ready_for_render"] and not gap["ready_for_render"]
assert digest(prior)==src["candidate_blend_sha256"]==gap["source_blend_sha256"]
assert digest(Path("story/timeline.json"))==src["source_timeline_sha256"]==gap["source_timeline_sha256"]
assert digest(Path("story/dialogue.wav"))==src["source_audio_sha256"]==gap["source_audio_sha256"]
assert len(src["samples"])==len(gap["samples"])==1439
roles=("Alex","Emma"); scene=bpy.context.scene
limits={"Alex":[0,389,0],"Emma":[57,387,0]}
assert src["historical_oral_peak_limits"]==gap["historical_oral_peak_limits"]==limits
report={"diagnostic_pass":False,"ready_for_render":False,"robot_integrated":False,
        "story_id":timeline["story_id"],"source_blend_sha256":digest(prior),
        "gap_report_sha256":digest(Path("gap/report.json")),"roles":{},
        "source_timeline_sha256":digest(Path("story/timeline.json")),
        "source_audio_sha256":digest(Path("story/dialogue.wav")),
        "original_zero_overlap_gate_waived":False}
def save():(out/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
save()
def update(t):
    f,h=divmod(t,2);scene.frame_set(f,subframe=.5*h);bpy.context.view_layer.update()
def geo(ob):
    ev=ob.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh()
    try:
        m.calc_loop_triangles()
        p=np.array([tuple(ev.matrix_world@v.co) for v in m.vertices],dtype=np.float64)
        tri=np.array([tuple(t.vertices) for t in m.loop_triangles],dtype=np.int64)
        assert len(p) and len(tri) and np.isfinite(p).all()
        return p,tri
    finally:ev.to_mesh_clear()
def components(mesh):
    adj=[[] for _ in mesh.vertices]
    for e in mesh.edges:
        a,b=e.vertices;adj[a].append(b);adj[b].append(a)
    seen=set();groups=[]
    for i in range(len(adj)):
        if i in seen:continue
        seen.add(i);stack=[i];g=[]
        while stack:
            a=stack.pop();g.append(a)
            for b in adj[a]:
                if b not in seen:seen.add(b);stack.append(b)
        groups.append(np.array(sorted(g),dtype=np.int64))
    return groups
def bvh(p,t):return BVHTree.FromPolygons([Vector(v) for v in p],t.tolist(),all_triangles=True,epsilon=0)
def tree(p,t):
    return (p.min(0),p.max(0),bvh(p,t))
def count(a,b):
    if np.any(a[1]<b[0]) or np.any(b[1]<a[0]):return 0
    return len(a[2].overlap(b[2]))
def kind(i,j):
    return "base_to_row" if i==0 else "within_row" if (i<=16)==(j<=16) else "between_rows"
pairs=list(itertools.combinations(range(33),2))
shifts=(.00025,.0005,.00075,.001,.00125,.0015,.00175,.002)
objects={r:bpy.data.objects[r+".story_teeth_rigid"] for r in roles}
layouts={};cache={r:{} for r in roles}
update(2)
for r,ob in objects.items():
    p,t=geo(ob);groups=components(ob.data)
    assert [len(g) for g in groups]==[1852]+[63]*32
    labels=np.full(len(p),-1,dtype=int)
    for i,g in enumerate(groups):labels[g]=i
    assert np.all(labels[t]==labels[t[:,0]][:,None])
    local=[]
    for i,g in enumerate(groups):
        remap=np.full(len(p),-1,dtype=int);remap[g]=np.arange(len(g))
        tt=remap[t[labels[t[:,0]]==i]]
        assert len(tt)==(3536 if i==0 else 112)
        local.append((g,tt))
    old=gap["roles"][r]["islands"]
    assert all(np.linalg.norm(p[g].mean(0)-old[i]["centroid_first"])<1e-6 for i,g in enumerate(groups))
    # Match lower/upper by first-frame paired centroid height, not a guessed
    # filename or a collision whitelist. Preserve the large connected base.
    z=[float(p[g,2].mean()) for g in groups]
    assert all(z[i+16]>z[i] for i in range(1,17))
    materials={i:{} for i in range(33)}
    for poly in ob.data.polygons:
        ids={int(labels[v]) for v in poly.vertices};assert len(ids)==1
        i=ids.pop();name=ob.data.materials[poly.material_index].name if len(ob.data.materials) else "(none)"
        materials[i][name]=materials[i].get(name,0)+1
    old_assets=[]
    for candidate in bpy.data.objects:
        if candidate.type=="MESH" and candidate.name.startswith(r+".") and "teeth" in candidate.name.lower() and candidate!=ob:
            cg=components(candidate.data)
            old_assets.append({"object":candidate.name,"hidden_render":candidate.hide_render,
              "component_vertex_counts":[len(g) for g in cg],
              "same_index_components":len(cg)==len(groups) and all(np.array_equal(a,b) for a,b in zip(cg,groups)),
              "materials":[m.name for m in candidate.data.materials if m]})
    report["roles"][r]={"base_island":0,"lower_row":list(range(1,17)),"upper_row":list(range(17,33)),
       "identity_status":"provisional geometric rows; large base not assumed exempt",
       "centroid_height_differences":[z[i+16]-z[i] for i in range(1,17)],
       "island_material_polygon_counts":materials,"prior_asset_meshes":old_assets,
       "baseline":{"base_to_row":{"pair_samples":0,"triangle_pairs":0},"within_row":{"pair_samples":0,"triangle_pairs":0},"between_rows":{"pair_samples":0,"triangle_pairs":0}},
       "trials":[{"shift_down":v,"between_row_triangle_pairs":0,"between_row_overlap_samples":0,
                  "between_row_pair_increases":0,"base_pair_increases":0,"within_row_pair_increases":0,
                  "peak_between_row_triangle_pairs":0,"samples":0} for v in shifts]}
    layouts[r]=(t,local,np.concatenate(groups[1:17]))
save()
def inspect(r,p,t,expected):
    topo,local,lower=layouts[r];assert np.array_equal(t,topo)
    k=hashlib.sha256(p.tobytes()).hexdigest()
    if k in cache[r]:
        result=cache[r][k];assert result["base"]==expected
        return result
    trees=[tree(p[g],tt) for g,tt in local]
    base={}
    for i,j in pairs:
        n=count(trees[i],trees[j])
        if n:base[f"{i:02d}:{j:02d}"]=n
    assert base==expected,(r,"baseline overlap mismatch",base,expected)
    results=[]
    for shift in shifts:
        moved=[tree(p[g]+np.array([0.,0.,-shift]),tt) if 1<=i<=16 else trees[i] for i,(g,tt) in enumerate(local)]
        stats={"between_row_triangle_pairs":0,"between_row_pair_increases":0,"base_pair_increases":0,"within_row_pair_increases":0}
        for i,j in pairs:
            old=base.get(f"{i:02d}:{j:02d}",0)
            n=count(moved[i],moved[j]) if ((1<=i<=16) or (1<=j<=16)) else old
            category=kind(i,j)
            if category=="between_rows":
                stats["between_row_triangle_pairs"]+=n
                stats["between_row_pair_increases"]+=int(n>old)
            elif category=="base_to_row":stats["base_pair_increases"]+=int(n>old)
            else:stats["within_row_pair_increases"]+=int(n>old)
        results.append(stats)
    result={"base":base,"trials":results};cache[r][k]=result
    return result
# All 1439 samples, with exact evaluated-coordinate caching of geometry trials.
for tick in range(2,1441):
    update(tick);row=gap["samples"][tick-2];old=src["samples"][tick-2]
    assert row["frame"]==old["frame"]==tick/2 and scene.camera.name==row["camera"]==old["camera"]
    for r in roles:
        p,t=geo(objects[r]);expected=row["roles"][r]["overlaps"]
        result=inspect(r,p,t,expected);m=report["roles"][r]
        for pair,n in result["base"].items():
            i,j=map(int,pair.split(":"));a=m["baseline"][kind(i,j)]
            a["pair_samples"]+=1;a["triangle_pairs"]+=n
        for total,trial in zip(m["trials"],result["trials"]):
            for key,v in trial.items():total[key]+=v
            total["samples"]+=1
            total["between_row_overlap_samples"]+=int(trial["between_row_triangle_pairs"]>0)
            total["peak_between_row_triangle_pairs"]=max(total["peak_between_row_triangle_pairs"],trial["between_row_triangle_pairs"])
    if tick%240==0:save();print("TRIO_ROW_TRIAL_PROGRESS",tick/2,flush=True)
# Select only a geometry-safe improvement for full oral regression. No
# base/within-row/between-row pair is allowed to become worse, even though
# the original zero-overlap gate remains unpassed. No edit is applied.
selected={}
for r in roles:
    m=report["roles"][r];m["unique_evaluated_geometries"]=len(cache[r])
    assert all(x["samples"]==1439 for x in m["trials"])
    valid=[x for x in m["trials"] if not any(x[k] for k in ("between_row_pair_increases","base_pair_increases","within_row_pair_increases"))
           and x["between_row_triangle_pairs"]<m["baseline"]["between_rows"]["triangle_pairs"]]
    best=min(valid,key=lambda x:(x["between_row_triangle_pairs"],x["shift_down"])) if valid else None
    selected[r]=best["shift_down"] if best else None
    m["selected_for_oral_trial"]=selected[r]
    m["oral_trial"]={"samples":0,"violations":0,"peak":[0,0,0],"max_displacement":0.}
save()
if any(v is not None for v in selected.values()):
    for tick in range(2,1441):
        update(tick)
        for r in roles:
            shift=selected[r]
            if shift is None:continue
            p,t=geo(objects[r]);b,bt=geo(bpy.data.objects[r]);u,ut=geo(bpy.data.objects[r+".story_tongue"])
            bb,ub=tree(b,bt),tree(u,ut);tb=tree(p,t)
            base=[count(bb,tb),count(tb,ub),count(bb,ub)]
            assert base==src["samples"][tick-2]["oral_after"][r]
            q=p.copy();q[layouts[r][2],2]-=shift;qb=tree(q,t)
            c=[count(bb,qb),count(qb,ub),base[2]]
            metric=report["roles"][r]["oral_trial"];metric["samples"]+=1
            metric["violations"]+=int(any(a>min(v,l) for a,v,l in zip(c,base,limits[r])))
            metric["peak"]=[max(a,v) for a,v in zip(metric["peak"],c)]
            metric["max_displacement"]=max(metric["max_displacement"],float(np.linalg.norm(q-p,axis=1).max()))
        if tick%240==0:save();print("TRIO_ROW_ORAL_PROGRESS",tick/2,flush=True)
for r in roles:
    m=report["roles"][r];assert m["oral_trial"]["samples"]==(1439 if selected[r] is not None else 0)
    m["strict_improvement_feasible"]=selected[r] is not None and m["oral_trial"]["violations"]==0
assert digest(prior)==report["source_blend_sha256"]
assert digest(Path("story/timeline.json"))==report["source_timeline_sha256"]
assert digest(Path("story/dialogue.wav"))==report["source_audio_sha256"]
report.update({"diagnostic_pass":True,"samples":1439,"candidate_saved":False,
 "limitations":"Read-only provisional lower/upper row classification based on component topology and first-frame paired height. Fixed world -Z shifts of 0.00025 to 0.002 applied to lower-row arrays only, preserve intra-island rigidity; not anatomical jaw control, not a signed or continuous collision test. No whitelist and no zero-overlap waiver. A strict partial improvement is not full clearance. No edited blend or rendering."})
save()
print("TRIO_ROW_TRIAL_RESULT",json.dumps(report),flush=True)
