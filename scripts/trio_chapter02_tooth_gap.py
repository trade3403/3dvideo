"""Read-only inter-island tooth surface clearance audit for the trio.
No anatomy labels, no collision exemptions and no render authorization.
"""
import bpy, json, hashlib, itertools, math
import numpy as np
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree

out=Path("output"); out.mkdir(exist_ok=True)
prior=Path("previous/trio-spatial-diagnostic.blend")
source=json.loads(Path("previous/report.json").read_text())
timeline=json.loads(Path("story/timeline.json").read_text())
human=json.loads(Path("human/report.json").read_text())
audio=json.loads(Path("story/report.json").read_text())
def sha(p):
    with open(p,"rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
assert source["story_id"]==timeline["story_id"]==human["story_id"]==audio["story_id"]=="small_steps_trio_060_part2"
assert source["diagnostic_pass"] and source["candidate_saved"] and source["human_dialogue_integrated"]
assert source["historical_oral_gate_pass"] and not source["raw_oral_zero_pass"] and not source["inter_island_gate_measured"]
assert all(source[k] for k in ("cross_actor_gate_pass","robot_nonattachment_gate_pass","environment_gate_pass","camera_gate_pass"))
assert not any(source[k] for k in ("ready_for_render","visual_acceptance","human_inter_island_gate_pass","oral_gate_waived","original_rigidity_gate_pass","original_zero_overlap_gate_waived","new_asset_accepted","motion_naturalness_approved"))
assert len(source["samples"])==len(source["reload_checks"])==source["source_human_oral_hash_checks"]==1439
assert human["diagnostic_pass"] and human["oral_gate_pass"] and human["exact_reloaded_state_matches"]==len(human["samples"])==1439 and not human["raw_oral_zero_pass"]
assert timeline["frames"]==720 and timeline["fps"]==24 and len(timeline["cues"])==720
assert source["blend_sha256"]==sha(prior)==sha(Path(bpy.data.filepath))
assert source["source_human_report_sha256"]==sha(Path("human/report.json"))
assert source["source_human_blend_sha256"]==human["candidate_blend_sha256"]
assert source["source_audio_report_sha256"]==sha(Path("story/report.json"))
assert source["timeline_sha256"]==human["source_timeline_sha256"]==audio["timeline_sha256"]==sha(Path("story/timeline.json"))
assert source["audio_sha256"]==human["source_audio_sha256"]==audio["audio_sha256"]==sha(Path("story/dialogue.wav"))
roles=("Alex","Emma")
limits={"Alex":[0,389,0],"Emma":[57,387,0]}
assert human["historical_oral_peak_limits"]==limits
scene=bpy.context.scene
teeth={r:bpy.data.objects[r+".story_teeth_rigid"] for r in roles}
report={"diagnostic_pass":False,"ready_for_render":False,"story_id":timeline["story_id"],
        "source_blend_sha256":sha(prior),"source_timeline_sha256":source["timeline_sha256"],
        "source_audio_sha256":source["audio_sha256"],"historical_oral_peak_limits":limits,
        "source_spatial_report_sha256":sha(Path("previous/report.json")),
        "source_human_report_sha256":sha(Path("human/report.json")),
        "source_audio_report_sha256":sha(Path("story/report.json")),
        "samples":[],"roles":{},"human_only_diagnostic":False,"robot_integrated":True,
        "director_timeline_rewritten":False,"raw_oral_zero_pass":False,
        "inter_island_gate_measured":False,"original_rigidity_gate_pass":False,
        "original_zero_overlap_gate_waived":False,"new_asset_accepted":False,"motion_naturalness_approved":False,
        "visual_acceptance":False,"phoneme_sync_verified":False,"continuous_collision_verified":False}
def save(): (out/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
save()

def geometry(o):
    ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    m=ev.to_mesh()
    try:
        m.calc_loop_triangles()
        p=np.array([tuple(ev.matrix_world@v.co) for v in m.vertices],dtype=np.float64)
        tri=np.array([tuple(t.vertices) for t in m.loop_triangles],dtype=np.int64)
        assert len(p) and len(tri) and np.isfinite(p).all()
        return p,tri
    finally: ev.to_mesh_clear()
def tree(p,t):
    return BVHTree.FromPolygons([Vector(v) for v in p],t.tolist(),all_triangles=True,epsilon=0)
def components(mesh):
    adj=[[] for _ in mesh.vertices]
    for e in mesh.edges:
        a,b=e.vertices; adj[a].append(b); adj[b].append(a)
    seen=set(); groups=[]
    for i in range(len(adj)):
        if i in seen: continue
        seen.add(i); stack=[i]; group=[]
        while stack:
            a=stack.pop(); group.append(a)
            for b in adj[a]:
                if b not in seen: seen.add(b); stack.append(b)
        groups.append(np.array(sorted(group),dtype=np.int64))
    return groups
def update(tick):
    f,half=divmod(tick,2); scene.frame_set(f,subframe=.5*half); bpy.context.view_layer.update()
def aabb_distance(a,b):
    return float(np.linalg.norm(np.maximum(0,np.maximum(a[1]-b[2],b[1]-a[2]))))
def vertex_bound(a,b):
    best=math.inf
    for x,y in ((a,b),(b,a)):
        for p in x[0]:
            hit=y[3].find_nearest(Vector(p))
            assert hit[3] is not None
            best=min(best,float(hit[3]))
    return best
def surface_gap(a,b):
    # For disjoint triangle surfaces the minimum is vertex-face or
    # edge-edge. Endpoint and parallel-edge minima are covered by
    # vertex-face; explicitly solve interior/interior segment minima.
    best=vertex_bound(a,b)
    e1=a[0][a[4]]; e2=b[0][b[4]]
    q=e2[:,0]; v=e2[:,1]-q; cc=np.sum(v*v,axis=1)[None,:]
    for start in range(0,len(e1),64):
        seg=e1[start:start+64]; p=seg[:,0]; u=seg[:,1]-p
        w=p[:,None,:]-q[None,:,:]
        aa=np.sum(u*u,axis=1)[:,None]
        bb=u@v.T
        dd=np.einsum("ik,ijk->ij",u,w)
        ee=np.einsum("jk,ijk->ij",v,w)
        det=aa*cc-bb*bb
        ok=det>1e-12*aa*cc
        ss=np.divide(bb*ee-cc*dd,det,out=np.zeros_like(det),where=ok)
        tt=np.divide(aa*ee-bb*dd,det,out=np.zeros_like(det),where=ok)
        valid=ok&(ss>=0)&(ss<=1)&(tt>=0)&(tt<=1)
        if valid.any():
            delta=w+ss[:,:,None]*u[:,None,:]-tt[:,:,None]*v[None,:,:]
            best=min(best,float(np.linalg.norm(delta[valid],axis=1).min()))
    assert math.isfinite(best) and best>=0
    return best

update(2)
layouts={}; caches={r:{} for r in roles}; allpairs=list(itertools.combinations(range(33),2))
ref_lengths={}; edge_indices={}
for r,ob in teeth.items():
    p,t=geometry(ob); groups=components(ob.data); assert len(groups)==33
    labels=np.full(len(p),-1,dtype=np.int64); local=[]
    for i,g in enumerate(groups): labels[g]=i
    assert (labels>=0).all() and np.all(labels[t]==labels[t[:,0]][:,None])
    for i,g in enumerate(groups):
        remap=np.full(len(p),-1,dtype=np.int64); remap[g]=np.arange(len(g))
        tri=remap[t[labels[t[:,0]]==i]]
        assert len(tri) and (tri>=0).all()
        ed=np.unique(np.sort(np.concatenate([tri[:,[0,1]],tri[:,[1,2]],tri[:,[2,0]]]),axis=1),axis=0)
        local.append((g,tri,ed))
    layouts[r]=(t,local)
    edges=np.array([tuple(e.vertices) for e in ob.data.edges],dtype=np.int64)
    edge_indices[r]=edges; ref_lengths[r]=np.linalg.norm(p[edges[:,0]]-p[edges[:,1]],axis=1)
    report["roles"][r]={"islands":[{"id":i,"vertices":len(g),"triangles":len(tri),"centroid_first":p[g].mean(0).tolist()} for i,(g,tri,ed) in enumerate(local)],
        "pair_count":len(allpairs),"pair_samples":0,"overlap_samples":0,"peak_triangle_pairs":0,"overlapping_pairs":{},
        "min_nonoverlap_gap":None,"max_edge_error":0.}
save()

def island_audit(r,p,t):
    expected,local=layouts[r]; assert np.array_equal(t,expected)
    key=hashlib.sha256(p.tobytes()).hexdigest()
    if key in caches[r]: return caches[r][key]
    islands=[]
    for g,tri,ed in local:
        q=p[g]; islands.append((q,q.min(0),q.max(0),tree(q,tri),ed))
    hits={}; non=[]
    for i,j in allpairs:
        a,b=islands[i],islands[j]; lower=aabb_distance(a,b)
        n=len(a[3].overlap(b[3])) if lower<=1e-7 else 0
        if n: hits[f"{i:02d}:{j:02d}"]=n
        else: non.append((lower,i,j))
    # Exact nearest disjoint surface pair up to floating point tolerance.
    # AABB distance is a lower bound; do not discard near-tied candidates.
    nearest=None
    for lower,i,j in sorted(non):
        if nearest is not None and lower>nearest[0]+1e-6: break
        d=surface_gap(islands[i],islands[j])
        assert d+1e-6>=lower,(r,i,j,d,lower)
        if nearest is None or d<nearest[0]: nearest=(d,i,j)
    result={"overlaps":hits,"nearest_nonoverlap":nearest}
    caches[r][key]=result
    return result

for tick in range(2,1441):
    update(tick); expected=source["samples"][tick-2]; h=human["samples"][tick-2]; cue=timeline["cues"][tick//2-1]
    assert expected["frame"]==h["frame"]==tick/2 and scene.camera.name==expected["camera"]==cue["camera"]
    assert expected["state"]==cue["robot_state"] and [o.name for o in scene.objects if o.type=="MESH" and o.name.startswith("Robot.Mouth.") and not o.hide_render]==["Robot.Mouth."+cue["robot_state"]]
    row={"frame":tick/2,"camera":scene.camera.name,"roles":{}}
    for r in roles:
        p,t=geometry(teeth[r]); b,bt=geometry(bpy.data.objects[r]); u,ut=geometry(bpy.data.objects[r+".story_tongue"])
        tb,bb,ub=tree(p,t),tree(b,bt),tree(u,ut)
        counts=[len(bb.overlap(tb)),len(tb.overlap(ub)),len(bb.overlap(ub))]
        assert counts==expected["oral"][r]==h["oral_after"][r] and all(a<=l for a,l in zip(counts,limits[r])),(tick,r,counts)
        assert hashlib.sha256(p.tobytes()).hexdigest()==h["oral_mesh_hashes"][r]["teeth"] and hashlib.sha256(u.tobytes()).hexdigest()==h["oral_mesh_hashes"][r]["tongue"],(tick,r,"oral source geometry drift")
        e=edge_indices[r]; ref=ref_lengths[r]; v=ref>1e-5
        err=float(np.abs(np.linalg.norm(p[e[:,0]]-p[e[:,1]],axis=1)[v]/ref[v]-1).max())
        assert err<.005
        result=island_audit(r,p,t); m=report["roles"][r]; m["pair_samples"]+=len(allpairs)
        m["max_edge_error"]=max(m["max_edge_error"],err)
        hits=result["overlaps"]
        m["overlap_samples"]+=bool(hits)
        m["peak_triangle_pairs"]=max(m["peak_triangle_pairs"],sum(hits.values()))
        for pair,n in hits.items():
            stat=m["overlapping_pairs"].setdefault(pair,{"samples":0,"peak":0,"first_frame":tick/2,"last_frame":tick/2})
            stat["samples"]+=1; stat["peak"]=max(stat["peak"],n); stat["last_frame"]=tick/2
        near=result["nearest_nonoverlap"]
        if near is not None and (m["min_nonoverlap_gap"] is None or near[0]<m["min_nonoverlap_gap"]["distance"]):
            m["min_nonoverlap_gap"]={"distance":near[0],"pair":[near[1],near[2]],"frame":tick/2}
        row["roles"][r]={"oral":counts,"edge_error":err,**result}
    report["samples"].append(row)
    if tick%120==0: save(); print("TRIO_TOOTH_GAP_PROGRESS",tick/2,flush=True)
assert len(report["samples"])==1439
for r in roles:
    m=report["roles"][r]; assert m["pair_samples"]==1439*528
    m["unique_evaluated_tooth_geometries"]=len(caches[r])
assert sha(prior)==report["source_blend_sha256"]
assert sha(Path("previous/report.json"))==report["source_spatial_report_sha256"] and sha(Path("human/report.json"))==report["source_human_report_sha256"] and sha(Path("story/report.json"))==report["source_audio_report_sha256"]
report["oral_hash_checks"]=1439
report["raw_oral_totals"]={r:np.sum([x["roles"][r]["oral"] for x in report["samples"]],axis=0).tolist() for r in roles}
assert report["raw_oral_totals"]==human["oral_totals"]
report["raw_oral_zero_pass"]=all(not any(v) for v in report["raw_oral_totals"].values())
assert not report["raw_oral_zero_pass"]
report["inter_island_gate_measured"]=True
assert sha(Path("story/timeline.json"))==report["source_timeline_sha256"]
assert sha(Path("story/dialogue.wav"))==report["source_audio_sha256"]
report.update({"historical_oral_gate_pass":True,"inter_island_zero_surface_overlap":all(not report["roles"][r]["overlapping_pairs"] for r in roles),
    "diagnostic_pass":True,"limitations":"Chapter two integrated scene, all 33 connected islands per actor, no inferred upper/lower or gum labels. BVH triangle surface overlap and unsigned nearest disjoint triangle-surface distance (vertex-face plus interior edge-edge, numerical tolerance); not signed depth, containment, continuous collision or anatomical clearance. No collision exemption, no scene changes, no render permission. Review pair identities before any corrective edit."})
save()
print("TRIO_TOOTH_GAP_RESULT",json.dumps({k:v for k,v in report.items() if k!="samples"}),flush=True)
