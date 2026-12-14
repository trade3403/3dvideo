"""Read-only coupled tooth-row/base clearance feasibility.
Use the measured row separation, vary how the connected base follows it.
Reject any increased island-pair overlap, original edge error or oral count.
A base weight is a geometric hypothesis, not an anatomical label.
"""
import bpy,json,hashlib,itertools
import numpy as np
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
out=Path("output");out.mkdir(exist_ok=True)
def sha(p):
    with open(p,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
prior=Path("previous/story30-clearance-candidate.blend")
src=json.loads(Path("previous/report.json").read_text())
gap=json.loads(Path("gap/report.json").read_text())
trial=json.loads(Path("trial/report.json").read_text())
timeline=json.loads(Path("story/timeline.json").read_text())
assert src["story_id"]==gap["story_id"]==trial["story_id"]==timeline["story_id"]=="small_steps_trio_030"
assert src["diagnostic_pass"] and src["oral_gate_pass"] and src["cross_gate_pass"]
assert gap["diagnostic_pass"] and not gap["inter_island_zero_surface_overlap"]
assert trial["diagnostic_pass"] and not trial["candidate_saved"] and not trial["original_zero_overlap_gate_waived"]
assert not any(x["strict_improvement_feasible"] for x in trial["roles"].values())
assert sha(prior)==src["candidate_blend_sha256"]==gap["source_blend_sha256"]==trial["source_blend_sha256"]
assert sha(Path("gap/report.json"))==trial["gap_report_sha256"]
assert sha(Path("story/timeline.json"))==src["source_timeline_sha256"]==trial["source_timeline_sha256"]
assert sha(Path("story/dialogue.wav"))==src["source_audio_sha256"]==trial["source_audio_sha256"]
assert len(src["samples"])==len(gap["samples"])==trial["samples"]==1439
roles=("Alex","Emma");scene=bpy.context.scene
limits={"Alex":[0,389,0],"Emma":[57,387,0]}
assert src["historical_oral_peak_limits"]==limits
report={"diagnostic_pass":False,"ready_for_render":False,"candidate_saved":False,"original_zero_overlap_gate_waived":False,
        "story_id":timeline["story_id"],"source_blend_sha256":sha(prior),"gap_report_sha256":sha(Path("gap/report.json")),
        "row_trial_sha256":sha(Path("trial/report.json")),"source_timeline_sha256":sha(Path("story/timeline.json")),
        "source_audio_sha256":sha(Path("story/dialogue.wav")),"roles":{}}
def save():(out/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
save()
def update(tick):
    f,h=divmod(tick,2);scene.frame_set(f,subframe=.5*h);bpy.context.view_layer.update()
def geo(o):
    ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh()
    try:
        m.calc_loop_triangles()
        p=np.array([tuple(ev.matrix_world@v.co) for v in m.vertices],dtype=np.float64)
        t=np.array([tuple(x.vertices) for x in m.loop_triangles],dtype=np.int64)
        assert len(p) and len(t) and np.isfinite(p).all()
        return p,t
    finally:ev.to_mesh_clear()
def components(m):
    adj=[[] for _ in m.vertices]
    for e in m.edges:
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
def tree(p,t):
    return p.min(0),p.max(0),BVHTree.FromPolygons([Vector(v) for v in p],t.tolist(),all_triangles=True,epsilon=0)
def hits(a,b):
    if np.any(a[1]<b[0]) or np.any(b[1]<a[0]):return 0
    return len(a[2].overlap(b[2]))
pairs=list(itertools.combinations(range(33),2))
obs={r:bpy.data.objects[r+".story_teeth_rigid"] for r in roles}
layouts={};caches={r:{} for r in roles}
update(2)
for r,o in obs.items():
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
    low=np.concatenate(groups[1:17]);up=np.concatenate(groups[17:]);base=groups[0]
    # Nearest row surface distances on the first evaluated pose. Freeze
    # weights by vertex index across the entire timeline.
    lt=tree(p,t[(labels[t[:,0]]>=1)&(labels[t[:,0]]<=16)])
    ut=tree(p,t[labels[t[:,0]]>=17])
    dl=np.array([lt[2].find_nearest(Vector(v))[3] for v in p[base]])
    du=np.array([ut[2].find_nearest(Vector(v))[3] for v in p[base]])
    assert np.isfinite(dl).all() and np.isfinite(du).all() and np.all(dl+du>1e-9)
    weight=du/(dl+du)
    # Minimum cross-row-zero separation from the measured earlier sweep.
    feasible=[x["shift_down"] for x in trial["roles"][r]["trials"] if x["between_row_overlap_samples"]==0]
    sep=min(feasible);assert abs(sep-({"Alex":.001,"Emma":.00075}[r]))<1e-10
    # 5 rigid base couplings x 3 common translations of the separated rows,
    # plus 3 smooth nearest-row base follow variants. All displacements
    # are bounded by the measured separation; the old all-edge gate stays.
    configs=[]
    for center in (0.,.5,1.):
        for follow in (0.,.25,.5,.75,1.):
            configs.append({"center":center,"follow":follow,"method":"rigid_base"})
        configs.append({"center":center,"follow":None,"method":"weighted_base"})
    edges=np.array([tuple(e.vertices) for e in o.data.edges],dtype=int)
    ref=np.linalg.norm(p[edges[:,0]]-p[edges[:,1]],axis=1);valid=ref>1e-5
    assert valid.sum()==7396
    layouts[r]=(t,local,low,up,base,weight,edges,ref,valid,sep,configs)
    report["roles"][r]={"separation":sep,"base_weight_range":[float(weight.min()),float(weight.max())],
       "base_weight_sha256":hashlib.sha256(weight.tobytes()).hexdigest(),"trials":[
        {**c,"samples":0,"cross_row_triangle_pairs":0,"cross_row_overlap_samples":0,
         "pair_increase_samples":0,"base_pair_increases":0,"same_row_pair_increases":0,
         "cross_row_pair_increases":0,"max_edge_error":0.,"max_base_edge_error":0.,
         "max_displacement":0.} for c in configs]}
save()
def moved(r,p,c):
    t,local,low,up,base,w,e,ref,valid,sep,configs=layouts[r]
    q=p.copy();center=c["center"]
    q[low,2]+=sep*(center-1);q[up,2]+=sep*center
    q[base,2]+=sep*(center-(w if c["method"]=="weighted_base" else c["follow"]))
    return q
def inspect(r,p,t,expected):
    topo,local,low,up,base,w,e,ref,valid,sep,configs=layouts[r]
    assert np.array_equal(t,topo)
    key=hashlib.sha256(p.tobytes()).hexdigest()
    if key in caches[r]:
        cached=caches[r][key];assert cached[0]==expected
        return cached[1]
    old_trees=[tree(p[g],tt) for g,tt in local]
    before={}
    for i,j in pairs:
        n=hits(old_trees[i],old_trees[j])
        if n:before[f"{i:02d}:{j:02d}"]=n
    assert before==expected,(r,"source mismatch")
    base_edges=np.isin(e[:,0],base)&valid
    result=[]
    for c in configs:
        q=moved(r,p,c)
        dist=np.linalg.norm(q[e[:,0]]-q[e[:,1]],axis=1)
        err=float(np.abs(dist[valid]/ref[valid]-1).max())
        be=float(np.abs(dist[base_edges]/ref[base_edges]-1).max())
        nt=[tree(q[g],tt) for g,tt in local]
        stats={"cross_row_triangle_pairs":0,"base_pair_increases":0,"same_row_pair_increases":0,"cross_row_pair_increases":0}
        for i,j in pairs:
            n=hits(nt[i],nt[j]);old=before.get(f"{i:02d}:{j:02d}",0)
            if i==0:stats["base_pair_increases"]+=int(n>old)
            elif (i<=16)==(j<=16):stats["same_row_pair_increases"]+=int(n>old)
            else:
                stats["cross_row_triangle_pairs"]+=n
                stats["cross_row_pair_increases"]+=int(n>old)
        stats.update(max_edge_error=err,max_base_edge_error=be,max_displacement=float(np.linalg.norm(q-p,axis=1).max()))
        result.append(stats)
    caches[r][key]=(before,result)
    return result
for tick in range(2,1441):
    update(tick);row=gap["samples"][tick-2];old=src["samples"][tick-2]
    assert row["frame"]==old["frame"]==tick/2 and scene.camera.name==row["camera"]==old["camera"]
    for r in roles:
        p,t=geo(obs[r]);results=inspect(r,p,t,row["roles"][r]["overlaps"])
        for total,x in zip(report["roles"][r]["trials"],results):
            total["samples"]+=1
            total["cross_row_overlap_samples"]+=int(x["cross_row_triangle_pairs"]>0)
            total["pair_increase_samples"]+=int(any(x[k] for k in ("base_pair_increases","same_row_pair_increases","cross_row_pair_increases")))
            for k,v in x.items():
                if k.startswith("max_"):total[k]=max(total[k],v)
                else:total[k]+=v
    if tick%240==0:save();print("TRIO_BASE_COUPLING_PROGRESS",tick/2,flush=True)
# Only fully geometry-safe cross-row-zero candidates reach oral validation.
# Test all qualified candidates; do not confuse no candidate with no overlap.
selected={}
for r in roles:
    m=report["roles"][r];m["unique_evaluated_geometries"]=len(caches[r])
    assert all(x["samples"]==1439 and x["max_displacement"]<=m["separation"]+1e-10 for x in m["trials"])
    selected[r]=[i for i,x in enumerate(m["trials"]) if x["cross_row_overlap_samples"]==0 and x["pair_increase_samples"]==0 and x["max_edge_error"]<.005]
    m["geometry_qualified_indices"]=selected[r];m["oral_trials"]={str(i):{"samples":0,"violations":0,"peak":[0,0,0]} for i in selected[r]}
save()
if any(selected.values()):
    for tick in range(2,1441):
        update(tick)
        for r in roles:
            if not selected[r]:continue
            p,t=geo(obs[r]);b,bt=geo(bpy.data.objects[r]);u,ut=geo(bpy.data.objects[r+".story_tongue"])
            bb,ub=tree(b,bt),tree(u,ut);tb=tree(p,t)
            old=[hits(bb,tb),hits(tb,ub),hits(bb,ub)]
            assert old==src["samples"][tick-2]["oral_after"][r]
            for i in selected[r]:
                q=moved(r,p,layouts[r][-1][i]);qb=tree(q,t)
                counts=[hits(bb,qb),hits(qb,ub),old[2]]
                m=report["roles"][r]["oral_trials"][str(i)];m["samples"]+=1
                m["violations"]+=int(any(a>min(v,l) for a,v,l in zip(counts,old,limits[r])))
                m["peak"]=[max(a,b) for a,b in zip(m["peak"],counts)]
        if tick%240==0:save()
for r in roles:
    m=report["roles"][r];assert all(x["samples"]==1439 for x in m["oral_trials"].values())
    m["strict_cross_row_clearance_indices"]=[int(i) for i,x in m["oral_trials"].items() if x["violations"]==0]
assert sha(prior)==report["source_blend_sha256"] and sha(Path("story/timeline.json"))==report["source_timeline_sha256"] and sha(Path("story/dialogue.wav"))==report["source_audio_sha256"]
report.update({"diagnostic_pass":True,"samples":1439,"limitations":"Read-only fixed world-Z trial at measured cross-row separation. Rigid base follows lower row fraction, or fixed nearest-row weights deform connected base; all original edge/pair/oral gates retained. No topology edit, no signed depth, no continuous collision, no asset-author anatomy claim. Cross-row clearance does not imply zero overlap for all islands. No candidate saved or render authorization."})
save()
print("TRIO_BASE_COUPLING_RESULT",json.dumps(report),flush=True)
