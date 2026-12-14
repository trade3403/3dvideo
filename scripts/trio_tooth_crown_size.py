"""Static crown-size feasibility and same-row contact severity.
Preserve topology, centroids and base. All original rigid and oral gates stay.
No source asset edit. Out-of-budget first-pose probes are not candidates.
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
gesture=json.loads(Path("gesture/report.json").read_text())
oral=json.loads(Path("oral/report.json").read_text())
assert gesture["diagnostic_pass"] and gesture["candidate_saved"] and gesture["motion_gate_pass"]
assert not gesture["ready_for_render"] and not gesture["human_inter_island_gate_pass"] and not gesture["oral_gate_waived"]
assert digest("gesture/trio-gesture-diagnostic.blend")==gesture["blend_sha256"]==digest(bpy.data.filepath)
assert oral["diagnostic_pass"] and oral["oral_regression_performed"] and not oral["geometry_gate_pass"]
assert all(not x["strict_raw_oral_pass"] for r in oral["roles"].values() for x in r["trials"])
assert digest(prior)==oral["source_blend_sha256"] and len(gesture["samples"])==len(oral["samples"])==1439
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
        "original_zero_overlap_gate_waived":False,"gesture_blend_sha256":gesture["blend_sha256"],"gesture_report_sha256":digest("gesture/report.json"),"oral_report_sha256":digest("oral/report.json"),"candidate_saved":False,"samples":[]}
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
assert digest("story/timeline.json")==gesture["timeline_sha256"]==oral["source_timeline_sha256"]
assert digest("story/dialogue.wav")==gesture["audio_sha256"]==oral["source_audio_sha256"]
scales=(.999,.998,.997,.996,.9955)
# Larger shrinkage only measures the magnitude of the asset issue on frame 1;
# it is never selected and does not modify the old rigidity reference.
probe_scales=(1.,.9955,.99,.98,.95,.90,.85,.80,.70)
objects={r:bpy.data.objects[r+".story_teeth_rigid"] for r in roles}
layouts={};cache={r:{} for r in roles}
update(2)
for r,o in objects.items():
    p,t=geo(o);groups=components(o.data)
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
    assert all(np.linalg.norm(p[g].mean(0)-gap["roles"][r]["islands"][i]["centroid_first"])<1e-6 for i,g in enumerate(groups))
    ed=np.array([tuple(e.vertices) for e in o.data.edges],dtype=int)
    ref=np.linalg.norm(p[ed[:,0]]-p[ed[:,1]],axis=1);valid=ref>1e-5
    assert valid.sum()==7396
    layouts[r]=(t,local,ed,ref,valid)
    report["roles"][r]={"first_pose_probes":[],"trials":[{"scale":x,"samples":0,"same_row_triangle_pairs":0,"cross_row_triangle_pairs":0,
        "base_triangle_pairs":0,"pair_increase_samples":0,"pair_increase_count":0,
        "same_row_zero_samples":0,"all_island_zero_samples":0,"max_edge_error":0.,"max_displacement":0.} for x in scales]}
def moved(r,p,scale):
    q=p.copy()
    for g,tt in layouts[r][1][1:]:
        center=p[g].mean(0)
        q[g]=center+(p[g]-center)*scale
    assert np.array_equal(q[layouts[r][1][0][0]],p[layouts[r][1][0][0]])
    return q
def counts(r,p):
    local=layouts[r][1];tr=[tree(p[g],tt) for g,tt in local]
    return {f"{i:02d}:{j:02d}":n for i,j in pairs if (n:=count(tr[i],tr[j]))}
def evaluate(r,p,scale,old):
    q=moved(r,p,scale);hits=counts(r,q)
    ed,ref,valid=layouts[r][2:]
    dist=np.linalg.norm(q[ed[:,0]]-q[ed[:,1]],axis=1)
    result={"same_row_triangle_pairs":0,"cross_row_triangle_pairs":0,"base_triangle_pairs":0,
        "pair_increase_count":0,"max_edge_error":float(np.abs(dist[valid]/ref[valid]-1).max()),
        "max_displacement":float(np.linalg.norm(q-p,axis=1).max())}
    for i,j in pairs:
        key=f"{i:02d}:{j:02d}";n=hits.get(key,0)
        category="base_triangle_pairs" if i==0 else "same_row_triangle_pairs" if (i<=16)==(j<=16) else "cross_row_triangle_pairs"
        result[category]+=n;result["pair_increase_count"]+=int(n>old.get(key,0))
    result.update(same_row_zero_samples=int(result["same_row_triangle_pairs"]==0),all_island_zero_samples=int(not hits),
                  pair_increase_samples=int(result["pair_increase_count"]>0))
    return result
for r,o in objects.items():
    p,t=geo(o);old=gap["samples"][0]["roles"][r]["overlaps"]
    assert counts(r,p)==old
    for scale in probe_scales:
        result=evaluate(r,p,scale,old)
        report["roles"][r]["first_pose_probes"].append({"scale":scale,"within_rigid_budget":result["max_edge_error"]<.005,**result})
save()
baseline={r:{"same_row_triangle_pairs":0,"cross_row_triangle_pairs":0,"base_triangle_pairs":0} for r in roles}
for tick in range(2,1441):
    update(tick);gr=gap["samples"][tick-2];sr=src["samples"][tick-2];gs=gesture["samples"][tick-2]
    assert gr["frame"]==sr["frame"]==gs["frame"]==tick/2 and scene.camera.name==gs["camera"]
    row={"frame":tick/2,"camera":scene.camera.name,"roles":{}}
    for r,o in objects.items():
        p,t=geo(o);assert np.array_equal(t,layouts[r][0])
        expected=gr["roles"][r]["overlaps"];key=hashlib.sha256(p.tobytes()).hexdigest()
        if key not in cache[r]:
            assert counts(r,p)==expected,(tick,r,"baseline island mismatch")
            cache[r][key]=(expected,[evaluate(r,p,x,expected) for x in scales])
        old,results=cache[r][key];assert old==expected
        for k,n in old.items():
            i,j=map(int,k.split(":"))
            category="base_triangle_pairs" if i==0 else "same_row_triangle_pairs" if (i<=16)==(j<=16) else "cross_row_triangle_pairs"
            baseline[r][category]+=n
        for total,res in zip(report["roles"][r]["trials"],results):
            total["samples"]+=1
            for k,v in res.items():
                if k.startswith("max_"):total[k]=max(total[k],v)
                else:total[k]+=v
        row["roles"][r]=results
    report["samples"].append(row)
    if tick%240==0:save();print("TRIO_CROWN_SIZE_PROGRESS",tick/2,flush=True)
selected={}
for r in roles:
    m=report["roles"][r];m["baseline_triangle_pairs"]=baseline[r];m["unique_evaluated_geometries"]=len(cache[r])
    assert all(x["samples"]==1439 for x in m["trials"])
    selected[r]=[i for i,x in enumerate(m["trials"]) if x["max_edge_error"]<.005 and x["pair_increase_samples"]==0 and x["same_row_triangle_pairs"]<baseline[r]["same_row_triangle_pairs"]]
    m["geometry_improvement_indices"]=selected[r]
    m["oral_trials"]={str(i):{"samples":0,"historical_limit_violations":0,"increase_samples":0,"peak":[0,0,0]} for i in selected[r]}
save()
# Re-evaluate oral BVH with actual gesture scene bodies, rather than assuming
# the static crown edit retains the original historical counts.
if any(selected.values()):
    for tick in range(2,1441):
        update(tick)
        for r in roles:
            if not selected[r]:continue
            p,t=geo(objects[r]);b,bt=geo(bpy.data.objects[r]);u,ut=geo(bpy.data.objects[r+".story_tongue"])
            bb,ub,tb=tree(b,bt),tree(u,ut),tree(p,t)
            old=[count(bb,tb),count(tb,ub),count(bb,ub)]
            assert old==src["samples"][tick-2]["oral_after"][r]==gesture["samples"][tick-2]["oral"][r]
            for i in selected[r]:
                qb=tree(moved(r,p,scales[i]),t)
                vals=[count(bb,qb),count(qb,ub),old[2]]
                m=report["roles"][r]["oral_trials"][str(i)]
                m["samples"]+=1;m["historical_limit_violations"]+=int(any(a>b for a,b in zip(vals,limits[r])))
                m["increase_samples"]+=int(any(a>b for a,b in zip(vals,old)))
                m["peak"]=[max(a,b) for a,b in zip(m["peak"],vals)]
        if tick%240==0:save()
for r in roles:
    m=report["roles"][r]
    assert all(x["samples"]==1439 for x in m["oral_trials"].values())
    m["strict_improvement_indices"]=[int(i) for i,x in m["oral_trials"].items() if not x["historical_limit_violations"] and not x["increase_samples"]]
    m["full_zero_island_indices"]=[i for i in m["strict_improvement_indices"] if m["trials"][i]["all_island_zero_samples"]==1439]
assert len(report["samples"])==1439
assert digest(prior)==report["source_blend_sha256"] and digest(bpy.data.filepath)==report["gesture_blend_sha256"]
assert digest("story/timeline.json")==report["source_timeline_sha256"] and digest("story/dialogue.wav")==report["source_audio_sha256"]
report.update({"diagnostic_pass":True,"sample_count":1439,"limitations":"Uniform static centroid scaling of each of the 32 crown islands only; base preserved. Full original edge tolerance and nonincrease island/actual oral counts required for partial improvement. First-pose larger scaling probes are outside original candidate budget and not accepted. No source model or rig change, no new blend, no geometry/visual approval, no signed depth, containment or continuous collision."})
save()
print("TRIO_CROWN_SIZE_RESULT",json.dumps({k:v for k,v in report.items() if k!="samples"}),flush=True)
